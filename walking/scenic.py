"""Compare the shortest walk and a greener walk within an extra-time budget."""

import argparse
from dataclasses import dataclass
from html import escape
import json
from math import isfinite
from pathlib import Path
from time import perf_counter

import folium
import networkx as nx
import osmnx as ox

from walking.route import EXAMPLES, LIMITS, LOCAL, SPEED_KMH, shortest_walk
from walking.scenery_data import BUFFERS_M, PROXY_LABEL, WEIGHTS, fingerprint, segment_id


METERS_PER_MINUTE = SPEED_KMH * 1000 / 60
DISCOUNTS = (0.18, 0.35, 0.55, 0.72, 0.86, 0.95)
# Directions applied equally to both the baseline and the alternative.
EASY_TRAIL_TAGS = {None, "", "hiking"}


@dataclass(frozen=True)
class ScenicRoute:
    nodes: tuple
    coordinates: tuple
    distance_m: float
    score: float
    nearby_m: tuple

    @property
    def minutes(self):
        return self.distance_m / METERS_PER_MINUTE


@dataclass(frozen=True)
class Comparison:
    shortest: ScenicRoute
    alternative: ScenicRoute | None
    snap_m: tuple
    candidates: int
    seconds: float


def easy_walking_view(graph, avoid_steps=True, avoid_difficult=True):
    def allowed(u, v, key):
        tags = graph[u][v][key]
        return ((not avoid_steps or tags.get("highway") != "steps")
                and (not avoid_difficult or tags.get("sac_scale") in EASY_TRAIL_TAGS))

    view = nx.subgraph_view(graph, filter_edge=allowed)
    # Snap only to nodes that still have at least one allowed incident edge.
    return view.subgraph({node for node, degree in view.degree() if degree})


def profile(path, graph, annotations):
    distance = 0.0
    nearby = [0.0] * len(WEIGHTS)
    for u, v in zip(path, path[1:]):
        length = min(edge["length"] for edge in graph[u][v].values())
        distance += length
        for index, fraction in enumerate(annotations.get(segment_id(u, v), ())):
            nearby[index] += length * fraction
    score = (100 * sum(meters * weight for meters, weight in zip(nearby, WEIGHTS.values()))
             / (distance * sum(WEIGHTS.values()))) if distance else 0.0
    coordinates = tuple((graph.nodes[n]["y"], graph.nodes[n]["x"]) for n in path)
    return ScenicRoute(tuple(path), coordinates, distance, score, tuple(nearby))


def candidate_paths(graph, annotations, start, end, max_m):
    # Nodes omitted here cannot belong to any route within this distance budget.
    to_end = nx.single_source_dijkstra_path_length(graph.reverse(copy=False), end, cutoff=max_m, weight="length")
    from_start = nx.single_source_dijkstra_path_length(graph, start, cutoff=max_m, weight="length")
    corridor = {n for n, prefix in from_start.items() if prefix + to_end.get(n, float("inf")) <= max_m}
    if start not in corridor or end not in corridor:
        return
    view = graph.subgraph(corridor)
    cached = {}

    def edge_values(u, v, parallel):
        pair = (u, v)
        if pair not in cached:
            cached[pair] = (min(edge["length"] for edge in parallel.values()),
                            annotations.get(segment_id(u, v), (0, 0, 0)))
        return cached[pair]

    # A finite number of weighted Dijkstra searches, including category-specific searches.
    preferences = [(discount, tuple(WEIGHTS.values())) for discount in DISCOUNTS]
    preferences.extend((discount, weights) for weights in ((1, 0, 0), (0, 1, 0), (0, 0, 1))
                       for discount in (0.45, 0.8))
    for discount, weights in preferences:
        weight_sum = sum(weights)

        def cost(u, v, parallel):
            meters, fractions = edge_values(u, v, parallel)
            affinity = sum(value * weight for value, weight in zip(fractions, weights)) / weight_sum
            return meters * (1 - discount * affinity)

        path = nx.dijkstra_path(view, start, end, weight=cost)
        if len(path) == len(set(path)):
            yield tuple(path)


def compare_walks(graph, annotations, start, end, extra_minutes, *, easy=False,
                  avoid_steps=False, avoid_difficult=False):
    if not isfinite(extra_minutes) or extra_minutes < 0:
        raise ValueError("허용 추가시간은 0 이상의 유한한 분 단위 숫자여야 합니다.")
    started = perf_counter()
    if easy or avoid_steps or avoid_difficult:
        graph = easy_walking_view(graph, easy or avoid_steps, easy or avoid_difficult)
    baseline = shortest_walk(graph, start, end)
    shortest = profile(baseline.nodes, graph, annotations)
    max_m = shortest.distance_m + extra_minutes * METERS_PER_MINUTE
    options = {shortest.nodes}
    best = shortest
    if len(shortest.nodes) > 1:
        for path in candidate_paths(graph, annotations, shortest.nodes[0], shortest.nodes[-1], max_m + 1e-7):
            if path in options:
                continue
            options.add(path)
            candidate = profile(path, graph, annotations)
            if candidate.distance_m > max_m + 1e-7 or candidate.score <= shortest.score + 1e-8:
                continue
            if (candidate.score, -candidate.distance_m) > (best.score, -best.distance_m):
                best = candidate
    return Comparison(shortest, best if best is not shortest else None, baseline.snap_m,
                      len(options) - 1, perf_counter() - started)


def summary(route):
    return f"{route.distance_m:,.0f} m · {route.minutes:.2f}분 · {route.score:.2f}/100점"


def comparison_map(result, title, *, layer_control=True):
    shortest, other = result.shortest, result.alternative
    view = folium.Map(location=shortest.coordinates[0], zoom_start=15, tiles="OpenStreetMap")
    bounds = list(shortest.coordinates)
    for route, label, color, width in (
        (shortest, "최단경로", "#2253ac", 9), (other, "풍경 우선", "#19834e", 5)
    ):
        if route and len(route.coordinates) > 1:
            bounds.extend(route.coordinates)
            group = folium.FeatureGroup(name=label).add_to(view)
            folium.PolyLine(route.coordinates, color=color, weight=width, opacity=0.9,
                            tooltip=f"{label} · {summary(route)}").add_to(group)
    if len(shortest.coordinates) > 1:
        view.fit_bounds(bounds, padding=(45, 55), max_zoom=17)
    for label, point in zip(("출발", "도착"), (shortest.coordinates[0], shortest.coordinates[-1])):
        folium.Marker(point, tooltip=label).add_to(view)
    if layer_control:
        folium.LayerControl().add_to(view)
    scenic = (f"{summary(other)} · +{other.minutes - shortest.minutes:.2f}분"
              if other else "허용시간 안에서 점수가 더 높은 대체 경로를 찾지 못했습니다.")
    view.get_root().html.add_child(folium.Element(
        '<section style="position:absolute;bottom:32px;left:14px;z-index:1000;max-width:80%;'
        'background:white;color:#172032;padding:12px;border-radius:6px">'
        f'<strong>{escape(title)}</strong><br><span style="color:#2253ac">최단경로</span> {summary(shortest)}'
        f'<br><span style="color:#19834e">풍경 우선</span> {scenic}'
        f'<br><small>{PROXY_LABEL} · 출발·도착점에서 보행망까지의 거리는 제외됩니다.</small></section>'
    ))
    return view


def save_comparison(result, title, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    view = comparison_map(result, title)
    view.save(str(output))


def load_scenic_network(directory):
    cache = json.loads((directory / "scenery_edges.json").read_text(encoding="utf-8"))
    graph_path = directory / "walking.graphml"
    if cache["graph_sha256"] != fingerprint(graph_path) or cache["buffers_m"] != BUFFERS_M:
        raise ValueError("그래프 또는 경관 기준이 바뀌었습니다. walking.scenery_data를 다시 실행하세요.")
    return ox.io.load_graphml(graph_path), cache["coverage"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=LOCAL)
    parser.add_argument("--example", choices=EXAMPLES)
    parser.add_argument("--start", type=float, nargs=2, metavar=("LAT", "LON"))
    parser.add_argument("--end", type=float, nargs=2, metavar=("LAT", "LON"))
    parser.add_argument("--extra", type=float, nargs="+", default=[5], help="허용 추가시간(분)")
    parser.add_argument("--easy", action="store_true", help="계단 및 hiking 초과 난이도 태그 제외")
    parser.add_argument("--map", type=Path, help="비교 HTML 경로 (마지막 허용시간의 결과)")
    args = parser.parse_args()
    if args.example and not (args.start or args.end):
        title, start, end = EXAMPLES[args.example]
    elif args.start and args.end and not args.example:
        title, start, end = "도보 경로 비교", args.start, args.end
    else:
        parser.error("--example 또는 --start와 --end가 필요합니다.")
    if args.map and args.map.suffix.lower() != ".html":
        parser.error("--map은 .html 파일로 지정하세요.")
    try:
        graph, annotations = load_scenic_network(args.directory)
        print(title, "·", PROXY_LABEL)
        print("유한한 후보 경로를 비교하는 근사 탐색입니다. 전역 최적해는 보장하지 않습니다.")
        print(LIMITS)
        for extra in args.extra:
            result = compare_walks(graph, annotations, start, end, extra, easy=args.easy)
            shortest, other = result.shortest, result.alternative
            print(f"\n허용 +{extra:g}분 · 최단 {summary(shortest)} · 탐색 {result.seconds:.3f}초 · 별도 후보 {result.candidates}개")
            print(f"출발·도착 스냅 {result.snap_m[0]:.1f}m / {result.snap_m[1]:.1f}m (이동거리·시간에서 제외)")
            if other:
                print(f"풍경 우선 {summary(other)} · +{other.minutes - shortest.minutes:.2f}분 · +{other.score - shortest.score:.2f}점")
                print("공원 / 녹지 / 수변 인접 거리(m):", " / ".join(f"{m:.0f}" for m in other.nearby_m))
            else:
                print("허용시간 안에서 점수가 더 높은 대체 경로를 찾지 못했습니다.")
        if args.map:
            save_comparison(result, title, args.map)
            print(f"지도 저장 · {args.map.resolve()}")
    except (OSError, ValueError, nx.NetworkXException) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
