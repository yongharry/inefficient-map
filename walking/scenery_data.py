"""Annotate the existing walking graph using the cached Seoul OSM extract."""

import argparse
from collections import Counter
from hashlib import file_digest
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import osmium
import osmnx as ox
from pyproj import Transformer
import shapely
from shapely.geometry import mapping, shape

from walking.download import EXTRACT_URL, LOCAL, write_json


BUFFERS_M = {"park": 20, "green": 15, "water": 35}
WEIGHTS = {"park": 0.8, "green": 0.6, "water": 1.0}
PROJECT = Transformer.from_crs(4326, 5179, always_xy=True)
UNPROJECT = Transformer.from_crs(5179, 4326, always_xy=True)
PROXY_LABEL = "녹지·수변 접근성 기반 경관 대리 점수"


def fingerprint(path):
    with path.open("rb") as source:
        return file_digest(source, "sha256").hexdigest()


def category(tags, *, area):
    if tags.get("access") in {"no", "private"}:
        return None
    if area:
        if tags.get("leisure") in {"park", "garden", "nature_reserve"}:
            return "park"
        if tags.get("landuse") in {"forest", "grass", "village_green", "recreation_ground"} or tags.get("natural") in {"wood", "grassland", "scrub"}:
            return "green"
        if tags.get("waterway") == "riverbank" or (
            tags.get("natural") == "water" and tags.get("water") in {"river", "canal", "stream", "lake", "pond", "reservoir"}
        ):
            return "water"
    elif (tags.get("waterway") in {"river", "stream", "canal"}
          and tags.get("tunnel") in {None, "no"} and tags.get("covered") != "yes"):
        return "water"
    return None


def extract_features(pbf, filtered, study_area):
    # Assemble only relevant relations/ways to avoid indexing all Seoul areas in memory.
    with osmium.BackReferenceWriter(filtered, pbf, relation_depth=1) as writer:
        for item in osmium.FileProcessor(pbf, osmium.osm.WAY | osmium.osm.RELATION):
            if category(item.tags, area=True) or (
                isinstance(item, osmium.osm.Way) and category(item.tags, area=False)
            ):
                writer.add(item)
    geometries = []
    factory = osmium.geom.WKBFactory()
    for item in (osmium.FileProcessor(filtered).with_areas()
                 .with_filter(osmium.filter.EntityFilter(osmium.osm.WAY | osmium.osm.AREA))):
        is_area = isinstance(item, osmium.osm.Area)
        kind = category(item.tags, area=is_area)
        if not kind:
            continue
        try:
            if is_area:
                raw = factory.create_multipolygon(item)
                osm_id = f"{'way' if item.from_way() else 'relation'}/{item.orig_id()}"
            else:
                raw = factory.create_linestring(item)
                osm_id = f"way/{item.id}"
        except (osmium.InvalidLocationError, RuntimeError):
            # Incomplete extract geometry has no valid spatial evidence.
            continue
        geometry = shapely.transform(shapely.from_wkb(bytes.fromhex(raw)), PROJECT.transform, interleaved=False)
        geometry = shapely.intersection(shapely.make_valid(geometry), study_area)
        if not geometry.is_empty and (geometry.area > 0 if is_area else geometry.length > 0):
            geometries.append((kind, osm_id, item.tags.get("name", ""), geometry))
    return geometries


def coverage(lines, geometries, radius):
    """Return exact per-line coverage fractions within the union of one category."""
    if not geometries:
        return np.zeros(len(lines))
    parts = shapely.get_parts(shapely.union_all(shapely.buffer(geometries, radius)))
    line_indices, part_indices = shapely.STRtree(parts).query(lines, predicate="intersects")
    overlap = shapely.length(shapely.intersection(lines[line_indices], parts[part_indices]))
    meters = np.bincount(line_indices, weights=overlap, minlength=len(lines))
    lengths = shapely.length(lines)
    return np.clip(np.divide(meters, lengths, out=np.zeros_like(lengths), where=lengths > 0), 0, 1)


def segment_id(u, v):
    # Parallel raw segments have the same endpoints and therefore the same geometry.
    return f"{min(u, v)}:{max(u, v)}"


def annotate(graph, features):
    segments = {(min(u, v), max(u, v)) for u, v in graph.edges()}
    coords = {n: PROJECT.transform(d["x"], d["y"]) for n, d in graph.nodes(data=True)}
    lines = shapely.linestrings([(coords[u], coords[v]) for u, v in segments])
    values = [coverage(lines, [geom for kind, _, _, geom in features if kind == name], radius)
              for name, radius in BUFFERS_M.items()]
    return {segment_id(u, v): fractions for (u, v), row in zip(segments, zip(*values))
            if any(fractions := [round(float(value), 5) for value in row])}


def build(directory):
    pbf = directory / "Seoul.osm.pbf"
    graph_path = directory / "walking.graphml"
    districts = json.loads((directory / "districts.geojson").read_text(encoding="utf-8"))
    boundary = shapely.union_all([shape(feature["geometry"]) for feature in districts["features"]])
    study_area = shapely.transform(boundary, PROJECT.transform, interleaved=False).buffer(max(BUFFERS_M.values()))
    with TemporaryDirectory(dir=directory) as scratch:
        features = extract_features(pbf, Path(scratch) / "scenery.osm.pbf", study_area)
    counts = Counter(kind for kind, _, _, _ in features)
    if set(counts) != BUFFERS_M.keys():
        raise ValueError(f"공원·녹지·하천 자료가 모두 필요합니다. 추출 결과 {dict(counts)}")
    print(f"OSM 경관 지물 · {dict(counts)}", flush=True)
    annotations = annotate(ox.io.load_graphml(graph_path), features)
    if not annotations:
        raise ValueError("경관 지물에 인접한 보행 구간을 찾지 못했습니다.")
    output = {
        "source": EXTRACT_URL, "license": "ODbL 1.0", "graph_sha256": fingerprint(graph_path),
        "pbf_sha256": fingerprint(pbf), "buffers_m": BUFFERS_M, "feature_counts": dict(counts),
        "annotated_segments": len(annotations), "coverage": annotations,
    }
    write_json(directory / "scenery_features.geojson", {"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {"category": kind, "osm_id": ident, "name": name},
         "geometry": mapping(shapely.transform(geom, UNPROJECT.transform, interleaved=False))}
        for kind, ident, name, geom in features
    ]})
    write_json(directory / "scenery_edges.json", output)
    print(f"경관 속성 연결 · {len(annotations):,}개 보행 구간", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=LOCAL)
    args = parser.parse_args()
    try:
        build(args.directory)
    except (OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"경관 데이터 구축 실패 · {error}\n먼저 walking.download로 서울 PBF와 그래프를 준비하세요.\n")


if __name__ == "__main__":
    main()
