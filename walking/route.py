"""Calculate the shortest walking route on the cached five-district graph."""

import argparse
from collections import Counter
from dataclasses import dataclass
from html import escape
from math import isfinite
from pathlib import Path

import folium
import networkx as nx
import osmnx as ox


LOCAL = Path(__file__).resolve().parent / "local"
SPEED_KMH = 4.5
MAX_SNAP_M = 100
LIMITS = (f"보행속도 {SPEED_KMH:g} km/h 기준. 정차·경사·노면·계단에 따른 지연은 제외합니다. "
          "OSM 태그가 누락될 수 있으며 현장 접근성, 안전, 출입 시간은 확인이 필요합니다.")

# WGS84 reference points, snapped to actual walkable OSM nodes.
SEOULTECH = (37.63167, 127.07861)
GONGNEUNG = (37.625528, 127.072972)
DOLGOJI = (37.61056, 127.05639)
EXAMPLES = {
    "campus": ("서울과학기술대학교 → 공릉역", SEOULTECH, GONGNEUNG),
    "cross-district": ("공릉역(노원구) → 돌곶이역(성북구)", GONGNEUNG, DOLGOJI),
}


@dataclass(frozen=True)
class WalkingRoute:
    nodes: tuple[int, ...]
    coordinates: tuple[tuple[float, float], ...]
    distance_m: float
    minutes: float
    snap_m: tuple[float, float]
    highway_types: dict[str, int]
    trail_difficulty: tuple[str, ...]


def snap(graph, point):
    lat, lon = point
    if not (isfinite(lat) and isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("WGS84 위도·경도를 확인해 주세요.")
    # Compare candidates by great-circle distance without adding an input-to-node edge.
    nodes = ox.convert.graph_to_gdfs(graph, edges=False, node_geometry=False)
    distances = ox.distance.great_circle(lat, lon, nodes["y"], nodes["x"])
    closest = distances.idxmin()
    meters = float(distances.loc[closest])
    if meters > MAX_SNAP_M:
        raise ValueError(f"입력 지점 {MAX_SNAP_M}m 안에 보행 노드가 없습니다 (최근접 {meters:.0f}m).")
    return int(closest), meters


def shortest_walk(graph, start, end):
    if not graph or graph.graph.get("simplified"):
        raise ValueError("원본 OSM 꼭짓점을 보존한 보행 그래프가 필요합니다.")
    start_node, start_offset = snap(graph, start)
    end_node, end_offset = snap(graph, end)
    try:
        path = nx.shortest_path(graph, start_node, end_node, weight="length", method="dijkstra")
    except nx.NetworkXNoPath as error:
        if nx.has_path(graph.to_undirected(as_view=True), start_node, end_node):
            reason = "방향 제약 안에서는 연결되지 않습니다."
        else:
            reason = "서로 다른 연결 요소입니다. 경계 절단·접근 제한·OSM 연결 누락 가능성이 있습니다."
        raise ValueError(f"보행 경로를 찾지 못했습니다. {reason}") from error

    edges = [min(graph[u][v].values(), key=lambda edge: edge["length"])
             for u, v in zip(path, path[1:])]
    distance_m = sum(edge["length"] for edge in edges)
    return WalkingRoute(
        nodes=tuple(path),
        coordinates=tuple((graph.nodes[n]["y"], graph.nodes[n]["x"]) for n in path),
        distance_m=distance_m,
        minutes=distance_m / (SPEED_KMH * 1000 / 60),
        snap_m=(start_offset, end_offset),
        highway_types=dict(Counter(edge.get("highway", "미분류") for edge in edges)),
        trail_difficulty=tuple(sorted({edge["sac_scale"] for edge in edges if edge.get("sac_scale")})),
    )


def save_map(route, title, output):
    attribution = (
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>'
    )
    map_view = folium.Map(location=route.coordinates[0], tiles=None, zoom_start=15)
    folium.TileLayer("OpenStreetMap", attr=attribution, name="OpenStreetMap").add_to(map_view)
    if len(route.coordinates) > 1:
        folium.PolyLine(route.coordinates, color="#005ec4", weight=6, opacity=0.85,
                        tooltip=escape(title)).add_to(map_view)
        map_view.fit_bounds(route.coordinates, padding=(30, 30), max_zoom=17)
    for label, point in (("출발", route.coordinates[0]), ("도착", route.coordinates[-1])):
        folium.Marker(point, tooltip=label).add_to(map_view)
    map_view.get_root().html.add_child(folium.Element(
        '<section style="position:absolute;top:12px;left:52px;z-index:1000;max-width:75%;'
        'background:white;color:#182235;padding:10px 14px;border-radius:6px">'
        f'<strong>{escape(title)}</strong><br>{route.distance_m / 1000:.2f} km · '
        f'약 {route.minutes:.1f}분<br><small>{LIMITS}</small></section>'
    ))
    output.parent.mkdir(parents=True, exist_ok=True)
    map_view.save(str(output))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--graph", type=Path, default=LOCAL / "walking.graphml")
    parser.add_argument("--example", choices=EXAMPLES)
    parser.add_argument("--start", type=float, nargs=2, metavar=("LAT", "LON"))
    parser.add_argument("--end", type=float, nargs=2, metavar=("LAT", "LON"))
    parser.add_argument("--map", type=Path, help="경로를 표시할 HTML 파일")
    args = parser.parse_args()
    if args.example and (args.start or args.end):
        parser.error("--example 또는 --start와 --end 중 하나를 사용하세요.")
    if args.example:
        title, start, end = EXAMPLES[args.example]
    elif args.start and args.end:
        title, start, end = "최단 도보 경로", args.start, args.end
    else:
        parser.error("--example 또는 --start와 --end가 필요합니다.")
    if args.map and args.map.suffix.lower() != ".html":
        parser.error("--map은 .html 파일로 지정하세요.")
    try:
        if not args.graph.is_file():
            raise FileNotFoundError("그래프 파일이 없습니다. 먼저 python -m walking.download를 실행하세요.")
        route = shortest_walk(ox.io.load_graphml(args.graph), start, end)
        print(f"{title} · {route.distance_m:,.0f} m · 약 {route.minutes:.1f}분")
        print(f"보행 노드 {len(route.nodes)}개 · 출발/도착 스냅 거리 "
              f"{route.snap_m[0]:.1f}m / {route.snap_m[1]:.1f}m (경로 거리에서 제외)")
        print("OSM 보행로 유형", route.highway_types)
        print("등산 난이도 태그", ", ".join(route.trail_difficulty) or "경로 내 기록 없음")
        print(LIMITS)
        if args.map:
            save_map(route, title, args.map)
            print(f"지도 저장 · {args.map.resolve()}")
    except (OSError, ValueError, nx.NetworkXException) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
