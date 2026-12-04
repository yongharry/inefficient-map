"""Build and cache a walking graph from one Seoul OpenStreetMap extract."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen
from uuid import uuid4

import networkx as nx
import osmium
import osmnx as ox
import shapely
from shapely.geometry import mapping


LOCAL = Path(__file__).resolve().parent / "local"
EXTRACT_URL = "https://download.bbbike.org/osm/bbbike/Seoul/Seoul.osm.pbf"
DISTRICTS = ("노원구", "도봉구", "강북구", "성북구", "중랑구")
WAY_TAGS = ("foot", "surface", "incline", "smoothness", "sac_scale", "trail_visibility",
            "wheelchair", "access:conditional", "foot:conditional")


def fetch_extract(path):
    """Download once, replacing the cache only after a complete response."""
    temporary = path.with_name(f"{path.name}.{uuid4().hex}.part")
    try:
        request = Request(EXTRACT_URL, headers={"User-Agent": "InefficientMap walking research/1.0"})
        with urlopen(request, timeout=45) as response, temporary.open("wb") as target:
            expected = int(response.headers.get("Content-Length", 0))
            modified = response.headers.get("Last-Modified", "")
            size = 0
            while chunk := response.read(1024 * 1024):
                size += len(chunk)
                if size > 150 * 1024 * 1024:
                    raise ValueError("서울 추출본 다운로드가 150 MiB 한도를 초과했습니다.")
                target.write(chunk)
        if not size or (expected and size != expected):
            raise ValueError(f"불완전한 다운로드 ({size} / {expected} 바이트)")
        temporary.replace(path)
        print(f"추출본 저장 · {size:,} 바이트 · Last-Modified {modified}", flush=True)
        return modified
    finally:
        temporary.unlink(missing_ok=True)


def read_districts(path, boundary_extract):
    """Read complete named administrative relations from the same snapshot."""
    with osmium.BackReferenceWriter(boundary_extract, path, relation_depth=1) as writer:
        for relation in osmium.FileProcessor(path, osmium.osm.RELATION):
            name = relation.tags.get("name:ko") or relation.tags.get("name")
            if name in DISTRICTS and relation.tags.get("boundary") == "administrative":
                writer.add_relation(relation)
    areas = (osmium.FileProcessor(boundary_extract).with_areas()
             .with_filter(osmium.filter.EntityFilter(osmium.osm.AREA)))
    factory = osmium.geom.WKBFactory()
    result = {}
    for area in areas:
        name = area.tags.get("name:ko") or area.tags.get("name")
        if name not in DISTRICTS or area.from_way() or area.tags.get("boundary") != "administrative":
            continue
        geometry = shapely.from_wkb(bytes.fromhex(factory.create_multipolygon(area)))
        if name in result or geometry.is_empty or not geometry.is_valid:
            raise ValueError(f"{name} 행정경계를 하나의 유효한 OSM 관계로 확인할 수 없습니다.")
        result[name] = (area.orig_id(), geometry)
    if missing := set(DISTRICTS) - result.keys():
        raise ValueError("PBF에 완전한 행정경계가 없습니다. " + ", ".join(sorted(missing)))
    return result


def extract_highways(path, output, bounds):
    """Prefilter the city extract before allocating the NetworkX graph."""
    west, south, east, north = bounds
    nearby = set()
    for node in osmium.FileProcessor(path, osmium.osm.NODE):
        if west <= node.lon <= east and south <= node.lat <= north:
            nearby.add(node.id)
    ways = (osmium.FileProcessor(path, osmium.osm.WAY)
            .with_filter(osmium.filter.KeyFilter("highway")))
    with osmium.BackReferenceWriter(output, path) as writer:
        for way in ways:
            if any(node.ref in nearby for node in way.nodes):
                writer.add_way(way)


def restrict_graph(graph, boundary):
    """Keep only mapped segments contained in the union, including its boundary."""
    # OSMnx supplies raw consecutive OSM vertices because simplify=False.
    edges = list(graph.edges(keys=True))
    lines = shapely.linestrings([
        [(graph.nodes[node]["x"], graph.nodes[node]["y"]) for node in (u, v)]
        for u, v, _ in edges
    ])
    shapely.prepare(boundary)
    inside = shapely.covers(boundary, lines)
    graph.remove_edges_from(edge for edge, keep in zip(edges, inside) if not keep)
    graph.remove_nodes_from(list(nx.isolates(graph)))


def permits_walking(tags):
    foot = tags.get("foot")
    explicitly_allowed = foot in {"yes", "designated", "permissive"}
    if foot in {"no", "private"}:
        return False
    if (tags.get("access") in {"no", "private"}
            or tags.get("highway") in {"trunk", "trunk_link", "busway"}):
        return explicitly_allowed
    return True


def build_graph(path, boundary):
    old_tags = ox.settings.useful_tags_way
    try:
        ox.settings.useful_tags_way = list(dict.fromkeys([*old_tags, *WAY_TAGS]))
        graph = ox.graph.graph_from_pbf(path, network_type="walk", simplify=False, retain_all=True)
    finally:
        ox.settings.useful_tags_way = old_tags
    graph.remove_edges_from([
        (u, v, key) for u, v, key, tags in graph.edges(keys=True, data=True)
        if not permits_walking(tags)
    ])
    restrict_graph(graph, boundary)
    if not graph.number_of_edges():
        raise ValueError("합친 행정경계 안에서 보행 구간을 찾지 못했습니다.")
    return graph


def audit_graph(graph, districts):
    components = sorted(nx.weakly_connected_components(graph), key=len, reverse=True)
    nodes = list(graph)
    points = shapely.points([(graph.nodes[n]["x"], graph.nodes[n]["y"]) for n in nodes])
    membership = {}
    for name in DISTRICTS:
        geometry = districts[name][1]
        shapely.prepare(geometry)
        for node, inside in zip(nodes, shapely.covers(geometry, points)):
            if inside:
                membership.setdefault(node, name)

    district_pairs = Counter()
    seen = set()
    trail_tags = Counter()
    for u, v, tags in graph.edges(data=True):
        segment = (min(u, v), max(u, v), tags["osmid"])
        if segment in seen:
            continue
        seen.add(segment)
        left, right = membership.get(u), membership.get(v)
        if left and right and left != right:
            district_pairs[" ↔ ".join(sorted((left, right)))] += 1
        trail_tags[tags.get("highway", "unknown")] += 1
        for key in ("sac_scale", "trail_visibility", "incline", "surface", "wheelchair"):
            if tags.get(key):
                trail_tags[f"tag:{key}"] += 1

    largest_districts = Counter(membership.get(n, "경계 미분류") for n in components[0])
    return {
        "nodes": len(graph),
        "directed_edges": graph.number_of_edges(),
        "unique_osm_segments": len(seen),
        "weak_components": len(components),
        "largest_component_nodes": len(components[0]),
        "largest_component_nodes_by_district": dict(largest_districts),
        "cross_district_osm_segments": dict(sorted(district_pairs.items())),
        "segment_tags": dict(trail_tags),
    }


def write_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=LOCAL)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--pbf", type=Path, help="이미 확보한 서울 지역 OSM PBF")
    source.add_argument("--refresh", action="store_true", help="새 추출본 다운로드 및 그래프 다시 생성")
    parser.add_argument("--rebuild", action="store_true", help="저장된 추출본에서 다시 가공")
    args = parser.parse_args()
    directory = args.directory
    graph_path = directory / "walking.graphml"
    audit_path = directory / "audit.json"
    if (graph_path.is_file() and audit_path.is_file() and not
            (args.pbf or args.refresh or args.rebuild)):
        print(f"기존 그래프 재사용 · {graph_path}")
        return
    try:
        directory.mkdir(parents=True, exist_ok=True)
        pbf = args.pbf or directory / "Seoul.osm.pbf"
        version_path = directory / "extract.json"
        if args.pbf:
            source_info = {"file": str(pbf)}
        elif args.refresh or not pbf.is_file():
            modified = fetch_extract(pbf)
            source_info = {"url": EXTRACT_URL, "last_modified": modified}
            write_json(version_path, source_info)
        else:
            source_info = (json.loads(version_path.read_text(encoding="utf-8"))
                           if version_path.is_file() else {"file": str(pbf)})
        with TemporaryDirectory(dir=directory) as scratch:
            scratch = Path(scratch)
            print("OSM 행정경계 관계 5개 확인 중", flush=True)
            districts = read_districts(pbf, scratch / "boundaries.osm.pbf")
            boundary = shapely.union_all([geometry for _, geometry in districts.values()])
            print("대상 구역 주변 OSM 도로 선별 중", flush=True)
            roads = scratch / "highways.osm.pbf"
            extract_highways(pbf, roads, boundary.bounds)
            print("보행 가능 구간 및 연결성 분석 중", flush=True)
            graph = build_graph(roads, boundary)
        audit = audit_graph(graph, districts)
        audit.update(source=source_info, pbf_bytes=pbf.stat().st_size,
                     built_at=datetime.now(timezone.utc).isoformat(),
                     district_relations={name: relation for name, (relation, _) in districts.items()})
        boundaries = {"type": "FeatureCollection", "features": [
            {"type": "Feature", "properties": {"name": name, "osmid": relation},
             "geometry": mapping(geometry)}
            for name, (relation, geometry) in districts.items()
        ]}
        pending = directory / f"{uuid4().hex}.graphml"
        try:
            ox.io.save_graphml(graph, pending)
            write_json(directory / "districts.geojson", boundaries)
            write_json(audit_path, audit)
            pending.replace(graph_path)
        finally:
            pending.unlink(missing_ok=True)
        print(json.dumps(audit, ensure_ascii=False, indent=2))
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"보행망 구축 실패 · {error}\n"
                    "연결을 확인하거나 --pbf로 이미 받은 서울 지역 추출본을 사용하세요.\n")


if __name__ == "__main__":
    main()
