"""Run with: python -m streamlit run streamlit_app.py"""

import streamlit as st

from inefficient_map_step2 import format_time, load_graph
from inefficient_map_step3 import RIVER_BONUS, SURFACE_POINTS, edge_key, load_scenery
from inefficient_map_step4 import Route, recommend_routes


def show_route(title: str, route: Route, baseline: Route, scenery):
    with st.container(border=True):
        st.subheader(title)
        travel, extra = st.columns(2)
        travel.metric("표준 역간 소요시간", format_time(route.seconds))
        extra.metric("추가 이동시간", format_time(route.seconds - baseline.seconds))
        distance, score = st.columns(2)
        distance.metric("거리", f"{route.distance_km:.1f} km")
        score.metric("임시 풍경 점수", f"{route.score}점")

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


def show_subway():
    st.caption("서울 지하철 2호선 본선 · 내선과 외선 비교")

    try:
        graph = load_graph()
        scenery = load_scenery(graph)
    except (OSError, ValueError, TypeError, AttributeError):
        st.error("노선 데이터를 읽지 못했습니다. data 폴더의 운행시간·풍경 CSV를 확인해 주세요.")
        return

    service = st.radio("노선 범위", ("2호선 순환선", "1·4·6·7호선 시범 구간"), horizontal=True)
    if service.startswith("1"):
        from multimodal import show_rail
        show_rail()
        return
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
    stations = list(graph)
    departure, arrival, allowance = st.columns(3)
    start = departure.selectbox("출발역", stations, index=stations.index("강남"), key="departure")
    end = arrival.selectbox("도착역", stations, index=stations.index("이대"), key="arrival")
    extra_minutes = allowance.number_input(
        "허용 추가 이동시간(분)", min_value=0, value=1, step=1, key="allowance"
    )
    if start == end:
        st.warning("출발역과 도착역을 서로 다르게 선택해 주세요.")
        return

    try:
        shortest, alternative = recommend_routes(graph, scenery, start, end, extra_minutes, bonus=bonus)
    except ValueError as error:
        st.error(str(error))
        return

    st.caption(
        f"추천 시간 상한 · {format_time(shortest.seconds + extra_minutes * 60)} "
        f"(최단경로 + {extra_minutes}분)"
    )
    st.caption(
        f"표준 역간 소요시간은 대기·지연을 제외합니다. 임시 풍경 점수는 "
        f"지상철 +{SURFACE_POINTS}점, 한강 횡단 추가 +{RIVER_BONUS}점입니다."
    )
    if bonus:
        mapped = []
        for label, route in (("최단", shortest), ("풍경", alternative)):
            if route:
                mapped.extend(events(route.stations))
                details = [f"{a}→{b} {t:%H:%M} (+{n})" for a,b,t,n in events(route.stations)]
                st.write(("🌇" if preference == "노을" else "✨") + f" {label} · " + (" / ".join(details) or "시간대 보너스 없음"))
        if mapped:
            from rail_light import marker_map
            st.iframe(marker_map(mapped, preference), height=330)
    fastest_column, scenic_column = st.columns(2)
    with fastest_column:
        show_route("최단경로", shortest, shortest, scenery)
    with scenic_column:
        if alternative is None:
            with st.container(border=True):
                st.subheader("풍경 우선 경로")
                st.info(f"추가 {extra_minutes}분 이내에 풍경 점수가 더 높은 대체 경로가 없습니다.")
        else:
            show_route("풍경 우선 경로", alternative, shortest, scenery)


def main():
    st.set_page_config(page_title="비효율 지도", page_icon="🚇", layout="wide")
    st.title("비효율 지도")
    st.markdown("조금 늦어도, 창밖이 좋은 길로.")
    mode = st.radio("이동 모드", ("🚇 지하철", "🚶 보행", "🚇+🚶 복합 이동"), horizontal=True, key="travel_mode")
    if mode == "🚇 지하철":
        show_subway()
    elif mode == "🚇+🚶 복합 이동":
        try:
            from multimodal import show
        except ImportError:
            from walking.web import show_preparation
            show_preparation()
            return
        show()
    else:
        from walking.web import show_walking

        show_walking()


if __name__ == "__main__":
    main()
