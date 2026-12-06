"""Northeast pilot corridors. Official segment times, OSM entrance approach walks."""

from ui.pixel_theme import style_map
from dataclasses import dataclass
from itertools import product

import networkx as nx

from walking.route import DOLGOJI, GONGNEUNG, SEOULTECH
from walking.scenic import compare_walks


from rail_network import rail_trip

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
            if not set(a.nodes).intersection(b.nodes):
                candidates.append(trip)
    best = min(candidates, key=lambda c: (c.minutes, -c.score))
    eligible = [c for c in candidates if c.minutes <= best.minutes+budget and c.score > best.score+1e-8]
    return best, max(eligible, key=lambda c: (c.score, -c.minutes), default=None)



def show_map_trip(canvas):
    import streamlit as st
    from ui.rail_map import station_map
    from ui.station_picker import render_station_picker, route_controls
    from walking.web import load_network, pick_points, show_point_preview, show_preparation
    try:
        (graph,annotations), revision = load_network()
    except (ImportError,OSError,ValueError):
        show_preparation()
        canvas.iframe(station_map(), height=680)
        return
    st.caption("5개 구 안에서 두 지점을 선택하세요. 상계·쌍문·공릉·먹골·돌곶이·상봉의 확인된 출입구를 이용합니다.")
    points = pick_points(graph, canvas, preview=False)
    from ui.map_layout import search_requested
    budget = st.number_input("허용 추가시간(분)",min_value=0,value=5,key="map_rail_budget")
    if not search_requested("rail_map_search",(points,budget),bool(points)):
        if points:
            show_point_preview(canvas, points)
        return
    try:
        key = (revision,points,budget)
        cached = st.session_state.get("rail_map_result")
        if cached is None or cached[0]!=key:
            from mixed_scenery import compare_points
            cached = key,compare_points(graph,annotations,*points,budget,ENTRANCES)
            st.session_state["rail_map_result"] = cached
        fastest, scenic, offsets, incomplete = cached[1]
    except ValueError as exc:
        st.warning(str(exc))
        show_point_preview(canvas, points)
        return
    for title,trip in (("최단경로",fastest),("풍경 우선 경로",scenic)):
        with st.container(border=True):
            st.subheader(title)
            if trip is None:
                st.info("허용시간 안에서 확인된 경관이 개선된 경로를 찾지 못했습니다." if incomplete else "허용시간 안에서 경관이 개선된 경로가 없습니다.")
                if incomplete:
                    st.caption("후보에 미조사 철도 구간이 있어 실제 풍경 우열은 평가할 수 없습니다.")
                continue
            st.write(f"예상 {trip.minutes:.2f}분 · 추가 {trip.minutes-fastest.minutes:.2f}분 · 확인된 노출 {trip.score:.2f}/100")
            nearby = [sum(w.nearby_m[i] for w in trip.walks) for i in range(3)]
            st.write(f"도보 {sum(w.distance_m for w in trip.walks):.0f}m · 공원 {nearby[0]:.0f}m / 녹지 {nearby[1]:.0f}m / 수변 {nearby[2]:.0f}m")
            if trip.rail:
                r = trip.rail
                st.write(" → ".join(r.stations))
                st.write(f"열차 {r.ride:.2f}분 · 대기 {r.wait:.2f}분 · 환승 보행 {r.transfer:.2f}분 · 미조사 {r.unknown}구간")
                for reason in r.reasons:
                    st.write(reason)
            else:
                st.write("도보 전용")
    st.caption("확인된 노출 점수는 각 도보 구간 점수/100, 각 열차 구간 점수/10에 해당 이동시간을 곱해 합산한 뒤 전체 시간으로 나눈 백분율입니다. 미조사 구간의 노출은 집계하지 않습니다. 후보 안에서 비교합니다.")
    st.caption(f"출발·도착 스냅 {offsets[0]:.1f}m / {offsets[1]:.1f}m와 역내 출입시간 제외")
    def map_route(trip):
        stations = trip.rail.stations if trip.rail else ()
        entrances = [ENTRANCES[s][1] for s in (stations[0], stations[-1])] if stations else ()
        walks = [walk.coordinates for walk in trip.walks]
        summary = f"{trip.minutes:.2f}분 · 추가 {trip.minutes-fastest.minutes:.2f}분 · 경관 {trip.score:.2f}/100"
        return stations, walks, entrances, (), summary

    routes = [map_route(fastest)]
    if scenic:
        candidate = map_route(scenic)
        if candidate[:2] != routes[0][:2]:
            routes.append(candidate)
    labels = ("최단경로", "풍경 우선 경로") if len(routes) == 2 else ("최단경로",)
    controls = route_controls("mixed", labels, key)
    map_key = str(hash(key))
    cached_map = st.session_state.get("mixed_result_map")
    if not cached_map or cached_map[0] != map_key:
        cached_map = map_key, station_map(comparison_routes=routes)
        st.session_state["mixed_result_map"] = cached_map
    render_station_picker(canvas, cached_map[1], True, namespace="mixed", map_key=map_key, controls=controls)
