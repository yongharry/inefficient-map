"""Run with: python -m streamlit run streamlit_app.py"""

import streamlit as st

from inefficient_map_step2 import format_time, load_graph
from inefficient_map_step3 import RIVER_BONUS, SURFACE_POINTS, edge_key, load_scenery
from inefficient_map_step4 import Route, recommend_routes


def show_route(title: str, route: Route, baseline: Route, scenery):
    from rail_network import WAIT
    from rail_scenery import assess

    _, _, unknown = assess(tuple("2:" + station for station in route.stations))
    with st.container(border=True, key="card_" + ("fast" if title=="최단경로" else "scenic")):
        st.subheader(title)
        st.metric("전체 예상시간", format_time(route.seconds + WAIT))
        st.caption(f"열차 {format_time(route.seconds)} · 대기 {format_time(WAIT)}")
        st.metric("추가 이동시간", format_time(route.seconds - baseline.seconds))
        st.metric("거리", f"{route.distance_km:.1f} km")
        score = "평가 자료 없음" if unknown == len(route.stations) - 1 else f"{route.score}점"
        st.metric("확인된 경관 점수", score)
        st.caption(f"미평가 {unknown}구간")

        st.markdown("**풍경 구간**")
        crossings = sum(scenery[edge_key(a, b)]["han_river_crossing"] for a, b, *_ in route.highlights)
        st.caption(f"지상 {len(route.highlights)}구간 · 🌉 한강 횡단 {crossings}회")
        if not route.highlights:
            st.write("확인된 풍경 구간이 없습니다.")
        for start, end, points, description in route.highlights:
            section = scenery[edge_key(start, end)]
            feature = "한강 횡단" if section["han_river_crossing"] else "지상철"
            st.markdown(f"**{start} → {end}** · {feature} · +{points}점  \n{description}")

        with st.expander(f"정차역 순서 · {len(route.stations)}개 역"):
            st.markdown("\n".join(f"{index}. {station}" for index, station in enumerate(route.stations, 1)))


def show_subway(canvas):
    from rail_network import network, rail_trip
    method = st.radio("출발·도착 입력", ("역에서 선택","지도에서 선택"), horizontal=True)
    if method == "지도에서 선택":
        try:
            from multimodal import show_map_trip
        except ImportError:
            from ui.rail_map import station_map
            from walking.web import show_preparation
            show_preparation()
            canvas.iframe(station_map(), height=680)
            return
        show_map_trip(canvas)
        return

    from ui.rail_map import picker_map
    from ui.station_picker import render_station_picker, route_controls

    pending = st.session_state.pop("station_selection", None)
    if pending:
        role, node = pending
        line, station = node.split(":", 1)
        st.session_state[role + "_line"] = line
        st.session_state[role] = station

    try:
        graph = load_graph()
        scenery = load_scenery(graph)
    except (OSError, ValueError, TypeError, AttributeError):
        st.error("노선 데이터를 읽지 못했습니다. data 폴더의 운행시간·풍경 CSV를 확인해 주세요.")
        return

    left,right = st.columns(2)
    lines = ("2", "1", "3", "4", "5", "6", "7", "8", "9")
    st.caption("역 목록 또는 지도 마커에서 출발역과 도착역을 지정하세요.")
    st.caption("1–8호선 공식 자료 수록 구간 · 9호선 개화–중앙보훈병원 일반열차")
    line_a = left.selectbox("출발 노선", lines, key="departure_line")
    line_b = right.selectbox("도착 노선", lines, key="arrival_line")
    preference = st.radio("경관 선호", ("기본", "노을", "야경"), horizontal=True)
    bonus = None
    if preference != "기본":
        from datetime import datetime, time
        from rail_light import SEOUL, OBSERVER, sunset, exposure
        day = st.date_input("서울 출발 날짜", datetime.now(SEOUL).date())
        clock = st.time_input("열차 출발 시각", time(17 if preference == "노을" else 20))
        departure_time = datetime.combine(day, clock, SEOUL)
        st.caption(f"서울 일몰 {sunset(OBSERVER, day, SEOUL):%H:%M} · 구간 중간 통과 기준 · 날씨·조망 방향·조명 미확인")
        def events(stations):
            return exposure(graph, scenery, stations, departure_time, preference)
        def bonus(stations):
            return sum(item[3] for item in events(stations))
    def options(line):
        return [n[2:] for n in network() if n.startswith(line+":")]
    starts, ends = options(line_a), options(line_b)
    departure, arrival, allowance = st.columns(3)
    start = departure.selectbox("출발역", starts, index=None, placeholder="출발지를 선택하세요", key="departure")
    end = arrival.selectbox("도착역", ends, index=None, placeholder="목적지를 선택하세요", key="arrival")
    selected = tuple((role, f"{line}:{station}") for role, line, station in
                     (("departure", line_a, start), ("arrival", line_b, end)) if station)

    def show_map(stations=(), matches=(), alternate=(), alternate_matches=(), summaries=()):
        stations = tuple(stations)
        alternate = tuple(alternate)
        labels = ("최단경로", "풍경 우선 경로") if alternate and alternate != stations else ("최단경로",)
        controls = route_controls("rail", labels, st.session_state["rail_search"]) if stations else None
        html = picker_map(selected, stations, tuple(matches), preference,
                          alternate, tuple(alternate_matches), summaries)
        render_station_picker(canvas, html, bool(stations), map_key=str(hash(html)), controls=controls)

    extra_minutes = allowance.number_input(
        "허용 추가 이동시간(분)", min_value=0, value=1, step=1, key="allowance"
    )
    from ui.map_layout import search_requested
    ready = search_requested("rail_search",(line_a,start,line_b,end,extra_minutes,preference,departure_time if bonus else None),bool(start and end and (line_a,start)!=(line_b,end)))
    if start and start == end and line_a == line_b:
        st.warning("출발역과 도착역을 서로 다르게 선택해 주세요.")
        show_map()
        return

    if not ready:
        show_map()
        return
    path, ride, meters, wait, walk = rail_trip(line_a+":"+start,line_b+":"+end)
    from rail_scenery import alternative as find_alternative

    def on_main_loop(stations):
        return all(node.startswith("2:") and node[2:] in graph for node in stations)

    temporal = None
    if bonus:
        from datetime import timedelta

        def temporal(a, b, elapsed):
            hits = exposure(graph, scenery, [a,b], departure_time+timedelta(seconds=elapsed), preference)
            return sum(item[3] for item in hits)

    base, other = find_alternative(path, extra_minutes, temporal)
    if not on_main_loop(path) or (other and not on_main_loop(other[0])):
        def scenery_summary(stations, points, unknown):
            ride_count = sum(not network()[a][b]["walk"] for a, b in zip(stations, stations[1:]))
            score = "평가 자료 없음" if not ride_count or unknown == ride_count else f"{points}점"
            return f"확인된 경관 {score} · 미평가 {unknown}구간"

        if bonus:
            st.caption("시간대 보너스는 기존 2호선 순환선 구간에 적용됩니다.")
        st.write(" → ".join(path))
        st.write(f"전체 예상 {base[0]/60:.2f}분 ({format_time(base[0])}) · 열차 {ride:.2f}분 · "
                 f"{meters/1000:.2f}km · 대기 {wait:.2f}분 · 환승 보행 {walk:.2f}분")
        st.write(scenery_summary(path, base[1], base[2]))
        if other:
            candidate,(seconds,points,unknown) = other
            st.subheader("풍경 우선 경로")
            st.write(" → ".join(candidate))
            st.write(f"전체 예상 {seconds/60:.2f}분 ({format_time(seconds)}) · 추가 {(seconds-base[0])/60:.2f}분 · "
                     + scenery_summary(candidate, points, unknown))
        else:
            st.info("시간 한도 안에서 확인된 경관 점수가 개선되는 후보를 찾지 못했습니다.")
        st.caption("미조사 구간은 평가에서 제외합니다. 승차 대기 3분/회 가정. 1호선 서울역~노량진은 서울연구원 표 2-3 차내시간 기준.")
        summaries = (f"{format_time(base[0])} · " + scenery_summary(path, base[1], base[2]),)
        if other:
            summaries += (f"{format_time(seconds)} · 추가 {format_time(seconds-base[0])} · "
                          + scenery_summary(candidate, points, unknown),)
        show_map(path, alternate=candidate if other else (), summaries=summaries)
        return
    try:
        shortest, alternative = recommend_routes(graph, scenery, start, end, extra_minutes, bonus=bonus)
    except ValueError as error:
        st.error(str(error))
        show_map()
        return

    from rail_network import WAIT
    st.caption(
        f"추천 시간 상한 · {format_time(shortest.seconds + WAIT + extra_minutes * 60)} "
        f"(최단경로 + {extra_minutes}분)"
    )
    st.caption(
        f"전체 예상시간에 최초 승차 대기 {format_time(WAIT)}를 적용합니다. 임시 풍경 점수는 "
        f"지상철 +{SURFACE_POINTS}점, 한강 횡단 추가 +{RIVER_BONUS}점입니다."
    )
    if bonus:
        mapped = []
        for label, route in (("최단", shortest), ("풍경", alternative)):
            if route:
                mapped.extend(events(route.stations))
                details = [f"{a}→{b} {t:%H:%M} (+{n})" for a,b,t,n in events(route.stations)]
                st.write(("🌇" if preference == "노을" else "✨") + f" {label} · " + (" / ".join(details) or "시간대 보너스 없음"))
    summaries = tuple(f"{format_time(route.seconds + WAIT)} · "
                      f"추가 {format_time(route.seconds - shortest.seconds)} · {route.score}점"
                      for route in (shortest, alternative) if route)
    show_map(("2:" + name for name in shortest.stations),
             events(shortest.stations) if bonus else (),
             ("2:" + name for name in alternative.stations) if alternative else (),
             events(alternative.stations) if bonus and alternative else (), summaries)
    show_route("최단경로", shortest, shortest, scenery)
    if alternative is None:
        with st.container(border=True):
            st.subheader("풍경 우선 경로")
            st.info(f"추가 {extra_minutes}분 이내에 풍경 점수가 더 높은 대체 경로가 없습니다.")
    else:
        show_route("풍경 우선 경로", alternative, shortest, scenery)


def main():
    st.set_page_config(page_title="비효율 지도", page_icon="🚇", layout="wide")
    from ui.pixel_theme import apply_theme
    apply_theme()
    canvas = st.empty()
    with st.sidebar:
        st.title("비효율 지도")
        mode = st.radio("이동 모드", ("🚇 지하철", "🚶 보행"), horizontal=True, key="travel_mode")
        from ui.map_layout import reset_inputs
        st.button("입력 초기화",on_click=reset_inputs,key="reset_inputs")
        if mode == "🚇 지하철":
            show_subway(canvas)
        else:
            from walking.web import show_walking
            show_walking(canvas)



if __name__ == "__main__":
    main()
