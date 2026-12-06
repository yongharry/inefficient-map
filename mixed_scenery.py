"""Bounded comparison of direct walking and entrance-to-entrance rail journeys."""
from dataclasses import dataclass
from functools import lru_cache
from itertools import islice, product
from math import isfinite

import networkx as nx

from inefficient_map_step3 import edge_key, section_score
from rail_network import network, WAIT
from rail_scenery import metadata, no_revisits
from walking.route import snap
from walking.scenic import profile, candidate_paths, METERS_PER_MINUTE


@dataclass
class RailLeg:
    stations: tuple
    ride: float
    wait: float
    transfer: float
    distance: float
    exposure: float
    unknown: int
    reasons: tuple

    @property
    def minutes(self):
        return self.ride + self.wait + self.transfer


def rail_leg(path):
    ride = transfer = meters = exposure = 0
    wait = WAIT
    unknown = 0
    reasons = []
    for a,b in zip(path,path[1:]):
        edge = network()[a][b]
        if edge["walk"]:
            transfer += edge["walk"]
            wait += WAIT
            continue
        seconds = edge["seconds"]
        ride += seconds
        meters += edge["meters"]
        row = metadata().get(edge_key(a,b))
        if not row or row["ground_status"] in ("transition","unclassified"):
            unknown += 1
            continue
        points = section_score(row)
        if points:
            exposure += seconds/60 * (points/10)
            reasons.append(f"{a} → {b} · {row['description']} (+{points}점)")
    return RailLeg(tuple(path),ride/60,wait/60,transfer/60,meters,exposure,unknown,tuple(reasons))


@dataclass
class Trip:
    walks: tuple
    rail: RailLeg | None = None

    @property
    def minutes(self):
        return sum(w.minutes for w in self.walks) + (self.rail.minutes if self.rail else 0)

    @property
    def score(self):
        exposure = sum(w.minutes*w.score/100 for w in self.walks)
        if self.rail:
            exposure += self.rail.exposure
        return 100*exposure/self.minutes if self.minutes else 0


def compare_points(graph, annotations, start, end, budget, entrances):
    if not isfinite(budget) or budget < 0:
        raise ValueError("추가시간은 0 이상의 유한한 값이어야 합니다.")
    first, off_a = snap(graph,start)
    last, off_b = snap(graph,end)
    if first == last:
        raise ValueError("두 지점이 같은 보행 노드에 연결됩니다.")
    nodes = {s:snap(graph,p)[0] for s,(_,p) in entrances.items()}

    @lru_cache(None)
    def shortest(u,v):
        try:
            path = nx.shortest_path(graph,u,v,weight="length")
        except nx.NetworkXNoPath:
            return None
        return profile(path,graph,annotations)

    direct = shortest(first,last)
    seeds = []
    if direct:
        seeds.append(Trip((direct,)))
    for a,u in nodes.items():
        access = shortest(first,u)
        if not access:
            continue
        for b,v in nodes.items():
            if a==b:
                continue
            egress = shortest(v,last)
            if not egress:
                continue
            rail = rail_leg(nx.shortest_path(network(),a,b,weight="cost"))
            seeds.append(Trip((access,egress),rail))
    if not seeds:
        raise ValueError("선택한 두 지점을 연결하는 지원 경로가 없습니다.")
    fastest = min(seeds,key=lambda t:(t.minutes,-t.score))
    limit = fastest.minutes+budget
    best = fastest
    incomplete = False

    @lru_cache(None)
    def walking_options(u,v,extra):
        base = shortest(u,v)
        options = {base.nodes:base}
        if u!=v:
            max_m = base.distance_m + extra*METERS_PER_MINUTE
            for path in candidate_paths(graph,annotations,u,v,max_m+1e-7):
                if path not in options:
                    route = profile(path,graph,annotations)
                    if route.distance_m<=max_m and route.score>base.score:
                        options[path] = route
        return tuple(options.values())

    def consider(trip):
        nonlocal best,incomplete
        if trip.minutes>limit:
            return
        incomplete |= bool(trip.rail and trip.rail.unknown)
        if trip.score>fastest.score+1e-8 and (trip.score,-trip.minutes)>(best.score,-best.minutes):
            best = trip

    for seed in seeds:
        if seed.minutes>limit:
            continue
        # Walking search is approximate; cap each individual scenic detour at 15 min.
        slack = min(15,limit-seed.minutes)
        choices = [walking_options(w.nodes[0],w.nodes[-1],slack) for w in seed.walks]
        if not seed.rail:
            for w in choices[0]:
                consider(Trip((w,)))
            continue
        a,b = seed.rail.stations[0],seed.rail.stations[-1]
        min_walk = sum(w.minutes for w in seed.walks)
        for path in islice(nx.shortest_simple_paths(network(),a,b,weight="cost"),128):
            rail = rail_leg(path)
            if min_walk+rail.minutes>limit+1e-9:
                break
            if not no_revisits(path):
                continue
            for access,egress in product(*choices):
                if not set(access.nodes).isdisjoint(egress.nodes):
                    continue
                consider(Trip((access,egress),rail))
    return fastest,best if best is not fastest else None,(off_a,off_b),incomplete

