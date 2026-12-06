"""Supported railway corridors. All graph costs are seconds."""
import networkx as nx
from functools import lru_cache
from inefficient_map_step2 import load_graph

# Seoul Metro 240810, rows 213–215 and 226–230. Node IDs are line-specific.
SEGMENTS = [
    ("6:돌곶이", "6:석계", 80, 1000), ("6:석계", "6:태릉입구", 70, 800),
    ("7:공릉", "7:태릉입구", 60, 800), ("7:태릉입구", "7:먹골", 70, 900),
    ("7:먹골", "7:중화", 80, 900), ("7:중화", "7:상봉", 110, 1000),
]
# Each input row describes the link from the preceding station on its own line.
import csv
from pathlib import Path
with (Path(__file__).parent / "data/rail_pilot.csv").open(encoding="utf-8") as source:
    previous = {}
    for row in csv.DictReader(source):
        line = row["line"]
        station = line + ":" + row["station"]
        if line in previous:
            SEGMENTS.append((previous[line], station, int(row["seconds_from_previous"]), int(row["meters_from_previous"])))
        previous[line] = station



with (Path(__file__).parent / "data/rail_extension.csv").open(encoding="utf-8") as source:
    for row in csv.DictReader(source):
        SEGMENTS.append((row["start"],row["end"],int(row["seconds"]),int(row["meters"])))

WAIT = 180
# City Hall OA-13290 (101 m / 84 s), applied symmetrically.
# Other transfer walks retain the pilot's four-minute assumption.
TRANSFERS = (("1:시청","2:시청",84), ("4:동대문","1:동대문",240),
             ("4:노원","7:노원",240), ("2:건대입구","7:건대입구",240),
             ("1:서울역","4:서울역",240), ("2:동대문역사문화공원","4:동대문역사문화공원",240), ("7:태릉입구","6:태릉입구",240))

def rows(filename):
    with (Path(__file__).parent / "data" / filename).open(encoding="utf8") as source:
        yield from csv.DictReader(source)


@lru_cache(maxsize=1)
def network():
    rail = nx.DiGraph()

    def ride(a, b, seconds, meters, one_way=False):
        data = dict(seconds=seconds, meters=meters, walk=0, cost=seconds)
        rail.add_edge(a, b, **data)
        if not one_way:
            rail.add_edge(b, a, **data)

    for a, b, seconds, meters in SEGMENTS:
        ride(a, b, seconds, meters)
    for station, neighbors in load_graph().items():
        for other, seconds, km in neighbors:
            ride("2:"+station, "2:"+other, seconds, km*1000)
    for row in rows("rail_metro_240810.csv"):
        ride(row["start"], row["end"], int(row["seconds"]), int(row["meters"]),
             row["one_way"] == "1")

    for row in rows("rail_nine_local.csv"):
        ride(row["start"], row["end"], int(row["seconds"]), int(row["meters"]), one_way=True)

    # Seed both directions from each published pair; explicit reverse rows take precedence.
    official = {}
    for row in rows("rail_transfers_20250331.csv"):
        a, b = row["start"], row["end"]
        if a in rail and b in rail:
            official[a, b] = int(row["seconds"])
    for (a, b), walk in tuple(official.items()):
        official.setdefault((b, a), walk)
    for a, b, walk in TRANSFERS:
        official.setdefault((a, b), walk)
        official.setdefault((b, a), walk)
    for (a, b), walk in official.items():
        rail.add_edge(a, b, seconds=0, meters=0, walk=walk, cost=walk+WAIT)
    return nx.freeze(rail)


def rail_trip(start,end):
    rail = network()
    path = nx.shortest_path(rail,start,end,weight="cost")
    legs = [rail[a][b] for a,b in zip(path,path[1:])]
    return (tuple(path), sum(e["seconds"] for e in legs)/60,
            sum(e["meters"] for e in legs), WAIT*(1+sum(bool(e["walk"]) for e in legs))/60,
            sum(e["walk"] for e in legs)/60)
