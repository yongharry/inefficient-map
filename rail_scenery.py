"""Compare evidence-backed rail scenery within the total journey time budget."""
import csv
from functools import lru_cache
from itertools import groupby
from pathlib import Path
import networkx as nx
from inefficient_map_step2 import load_graph
from inefficient_map_step3 import edge_key, load_scenery, section_score
from rail_network import network, WAIT


@lru_cache(maxsize=1)
def metadata():
    data = {frozenset("2:"+s for s in pair): row for pair,row in load_scenery(load_graph()).items()}
    with (Path(__file__).parent/"data/rail_scenery.csv").open(encoding="utf8") as source:
        for row in csv.DictReader(source):
            a,b = row["a"],row["b"]
            key = edge_key(a,b)
            if key in data or not network().has_edge(a,b):
                raise ValueError(f"풍경 구간 연결 오류 {a} → {b}")
            row["han_river_crossing"] = row["han_river_crossing"]=="true"
            data[key] = row
    return data


def assess(path, temporal=None):
    seconds, points, unknown = WAIT, 0, 0
    for a,b in zip(path,path[1:]):
        edge = network()[a][b]
        if not edge["walk"]:
            row = metadata().get(edge_key(a,b))
            if not row or row["ground_status"] in ("unclassified","transition"):
                unknown += 1
            else:
                points += section_score(row)
                if temporal and a.startswith("2:"):
                    points += temporal(a[2:],b[2:],seconds-WAIT)
        seconds += edge["cost"]
    return seconds,points,unknown


def no_revisits(path):
    lines = [k for k,_ in groupby(n.split(":")[0] for n in path)]
    stations = [k for k,_ in groupby(n.split(":")[1] for n in path)]
    return len(lines)==len(set(lines)) and len(stations)==len(set(stations))


def alternative(path,budget,temporal=None):
    baseline = assess(path,temporal)
    limit = baseline[0] + 60 * budget
    rail = network()
    max_cost = limit - WAIT
    from_start = nx.single_source_dijkstra_path_length(rail, path[0], cutoff=max_cost, weight="cost")
    to_end = nx.single_source_dijkstra_path_length(rail.reverse(copy=False), path[-1],
                                                   cutoff=max_cost, weight="cost")
    # Keep only edges that can occur on a route under the time limit.
    corridor = rail.edge_subgraph([
        (a, b) for a, b, edge in rail.edges(data=True)
        if a in from_start and b in to_end and from_start[a] + edge["cost"] + to_end[b] <= max_cost
    ]).copy()
    best = None
    if len(path) < 2:
        return baseline, best
    for candidate in _candidates(corridor, path[0], path[-1], to_end, max_cost):
        seconds,points,unknown = assess(candidate,temporal)
        if seconds > limit:
            continue
        if points>baseline[1] and (best is None or (-points, seconds, candidate) < (-best[1][1], best[1][0], best[0])):
            best = (candidate,(seconds,points,unknown))
    return baseline,best


def _candidates(corridor, start, end, to_end, max_cost):
    """Yield every route within max_cost that passes no_revisits.

    The old version took the first 128 simple paths in cost order and filtered
    them afterwards. Paths that revisit a line or station often fill most of
    those 128 slots, so a valid scenic route within the budget could be cut
    off. Here the revisit rule and the time bound prune the search directly,
    so only routes that can still qualify are explored.
    """
    if start not in corridor or end not in corridor:
        return
    line, station = start.split(":", 1)
    stack = [(start, 0, (start,), line, station, frozenset({line}), frozenset({station}))]
    while stack:
        node, cost, route, line, station, lines, stations = stack.pop()
        if node == end:
            yield list(route)
            continue
        for nxt, edge in corridor[node].items():
            spent = cost + edge["cost"]
            if spent + to_end.get(nxt, float("inf")) > max_cost:
                continue
            nline, nstation = nxt.split(":", 1)
            if nline != line and nline in lines:
                continue
            if nstation != station and nstation in stations:
                continue
            stack.append((nxt, spent, route + (nxt,), nline, nstation,
                          lines | {nline}, stations | {nstation}))
