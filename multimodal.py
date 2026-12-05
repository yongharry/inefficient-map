"""Northeast pilot corridors. Official segment times, OSM entrance approach walks."""
from dataclasses import dataclass
from itertools import product

import networkx as nx

from walking.route import DOLGOJI, GONGNEUNG, SEOULTECH
from walking.scenic import compare_walks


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

ENTRANCES = {
    "4:상계": (3401474873,(37.6609499,127.0735358)),
    "4:쌍문": (3401474881,(37.6479597,127.0344861)),
    "7:공릉": (3401383828, (37.6258208, 127.0730807)),
    "7:먹골": (3401382920, (37.6115365, 127.0778837)),
    "6:돌곶이": (3401296550, (37.6107657, 127.0565044)),
    "7:상봉": (3401358048, (37.5961085, 127.0851703)),
}
PLACES = {
    "서울과학기술대학교": (SEOULTECH, "7:공릉"), "공릉역 주변": (GONGNEUNG, "7:공릉"),
    "먹골역 주변": ((37.6114417, 127.0776518), "7:먹골"),
    "돌곶이역 주변": (DOLGOJI, "6:돌곶이"), "상봉역 주변": ((37.5960832, 127.0855918), "7:상봉"),
}
PLACES.update({"상계역 주변": ((37.6607649,127.073439),"4:상계"), "쌍문역 주변": ((37.6484028,127.0345788),"4:쌍문")})


@dataclass
class Journey:
    walks: tuple
    stations: tuple = ()
    rail_min: float = 0
    rail_m: float = 0
    wait: float = 0
    transfer: float = 0

    @property
    def minutes(self):
        return sum(w.minutes for w in self.walks) + self.rail_min + self.wait + self.transfer

    @property
    def score(self):
        return sum(w.score*w.minutes for w in self.walks) / self.minutes if self.minutes else 0


def rail_trip(start, end):
    rail = nx.Graph()
    for a, b, seconds, meters in SEGMENTS:
        rail.add_edge(a, b, seconds=seconds, meters=meters, cost=seconds)
    for a,b in (("7:태릉입구","6:태릉입구"), ("4:노원","7:노원"), ("4:동대문","1:동대문")):
        rail.add_edge(a,b,seconds=0,meters=0,cost=420)
    path = nx.shortest_path(rail, start, end, weight="cost")
    legs = [rail[a][b] for a, b in zip(path, path[1:])]
    transfers = sum(a[0] != b[0] for a, b in zip(path, path[1:]))
    return tuple(path), sum(e["seconds"] for e in legs)/60, sum(e["meters"] for e in legs), 3*(1+transfers), 4*transfers


def compare(graph, annotations, origin, destination, budget):
    if origin == destination or budget < 0:
        raise ValueError("서로 다른 지점과 0 이상의 추가시간을 선택하세요.")
    start, boarding = PLACES[origin]
    end, alighting = PLACES[destination]
    candidates = []
    def options(a, b):
        result = compare_walks(graph, annotations, a, b, budget)
        return [w for w in (result.shortest, result.alternative) if w is not None]
    direct = options(start, end)
    candidates.extend(Journey((walk,)) for walk in direct)
    if boarding != alighting:
        try:
            first = options(start, ENTRANCES[boarding][1])
            last = options(ENTRANCES[alighting][1], end)
        except ValueError:
            first, last = [], []
        rail = rail_trip(boarding, alighting)
        for a, b in product(first, last):
            trip = Journey((a, b), *rail)
            if trip.minutes < direct[0].minutes and not set(a.nodes).intersection(b.nodes):
                candidates.append(trip)
    best = min(candidates, key=lambda c: (c.minutes, -c.score))
    eligible = [c for c in candidates if c.minutes <= best.minutes+budget and c.score > best.score+1e-8]
    return best, max(eligible, key=lambda c: (c.score, -c.minutes), default=None)


def show():
    import folium
    import streamlit as st
    from walking.web import load_network, show_preparation
    st.caption("동북부 시범 구간 · 4호선 상계·쌍문 접근 / 7호선 노원~상봉 / 6호선 돌곶이~태릉입구")
    try:
        (graph, annotations), _ = load_network()
    except (OSError, ValueError, ImportError):
        show_preparation()
        return
    a, b, c = st.columns(3)
    origin = a.selectbox("출발지", list(PLACES), index=1, key="mixed_origin")
    dest = b.selectbox("목적지", list(PLACES), index=3, key="mixed_end")
    budget = c.number_input("전체 허용 추가시간(분)", min_value=0, value=5)
    try:
        fastest, scenic = compare(graph, annotations, origin, dest, budget)
    except ValueError as exc:
        st.warning(str(exc))
        return
    coords = []
    view = folium.Map(location=PLACES[origin][0], zoom_start=14)
    for column, route, title, color in zip(st.columns(2), (fastest, scenic), ("최단시간", "풍경 우선"), ("#2253ac", "#19834e")):
        column.subheader(title)
        if not route:
            column.info("허용시간 안에서 점수가 개선된 후보가 없습니다.")
            continue
        column.metric("전체 예상시간", f"{route.minutes:.2f}분")
        column.write(f"추가 {route.minutes-fastest.minutes:.2f}분 · 거리 {(route.rail_m+sum(w.distance_m for w in route.walks))/1000:.2f}km · 경관 {route.score:.2f}점")
        column.write(" → ".join(route.stations) or "도보 전용")
        column.caption(f"도보 {sum(w.minutes for w in route.walks):.2f}분 · 열차 {route.rail_min:.2f}분 · 대기 {route.wait}분 · 환승 이동 {route.transfer}분")
        for walk in route.walks:
            coords.extend(walk.coordinates)
            if len(walk.coordinates)>1:
                folium.PolyLine(walk.coordinates, color=color, tooltip=title).add_to(view)
    view.fit_bounds(coords, max_zoom=17)
    st.caption("지도에는 OSM 도보 구간을 표시합니다. 승차 대기 3분/회, 환승 이동 4분을 가정하며 역내 출입시간은 미포함입니다. 관측된 보행 경관 점수를 전체 이동시간으로 가중 평균합니다.")
    st.iframe(view.get_root().render(), height=410)


def show_rail():
    import streamlit as st
    st.caption("일반열차 · 1호선 서울역~청량리 / 4호선 상계~동대문 / 7호선 노원~상봉 / 6호선 돌곶이~태릉입구")
    stations = sorted({station for a,b,_,_ in SEGMENTS for station in (a,b)})
    a = st.selectbox("출발역",stations,index=stations.index("4:상계"))
    b = st.selectbox("도착역",stations,index=stations.index("1:청량리"))
    if a == b:
        st.info("서로 다른 역을 선택하세요.")
        return
    path, minutes, meters, wait, transfer = rail_trip(a,b)
    st.write(" → ".join(path))
    st.metric("예상 총시간",f"{minutes+wait+transfer:.2f}분")
    st.write(f"표준 운행 {minutes:.2f}분 · {meters/1000:.1f}km · 대기 가정 {wait}분 · 환승 이동 가정 {transfer}분")
    st.caption("연결 구간의 표준시간만 적용합니다. 급행·경원선 북부·시간대별 배차와 이 구간의 경관 점수는 미지원입니다.")
