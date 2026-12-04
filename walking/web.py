"""Streamlit presentation for the existing scenic walking engine."""

from pathlib import Path

import streamlit as st


LOCAL = Path(__file__).resolve().parent / "local"
PLACES = ("공릉역 (노원구)", "돌곶이역 (성북구)", "서울과학기술대학교 (노원구)")


@st.cache_resource(max_entries=1, show_spinner=False)
def cached_network(directory, revisions):
    from walking.scenic import load_scenic_network

    # File revisions participate in the cache key so rebuilt data is reloaded.
    return load_scenic_network(directory)


def load_network():
    files = (LOCAL / "walking.graphml", LOCAL / "scenery_edges.json")
    stats = [path.stat() for path in files]
    revisions = tuple((stat.st_mtime_ns, stat.st_size) for stat in stats)
    return cached_network(LOCAL, revisions), revisions


def show_preparation():
    st.warning("보행 데이터를 읽을 수 없습니다. 저장소 루트에서 아래 명령을 순서대로 실행해 주세요.")
    st.code(
        "python -m pip install -r walking/requirements.txt\n"
        "python -m walking.download\n"
        "python -m walking.scenery_data",
        language="powershell",
    )
    if st.button("보행 데이터 다시 확인"):
        st.rerun()


def show_route(title, route, baseline):
    with st.container(border=True):
        st.subheader(title)
        travel, extra = st.columns(2)
        travel.metric("예상 이동시간", f"{route.minutes:.2f}분")
        extra.metric("추가 이동시간", f"{route.minutes - baseline.minutes:.2f}분")
        distance, score = st.columns(2)
        distance.metric("거리", f"{route.distance_m / 1000:.2f} km")
        score.metric("경관 대리 점수", f"{route.score:.2f} / 100")
        st.markdown("**경관 지물 주변을 걷는 거리**")
        park, green, water = route.nearby_m
        st.write(f"공원 {park:,.0f}m · 녹지 {green:,.0f}m · 하천·수역 {water:,.0f}m")


def show_walking():
    st.caption("서울 동북부 보행망 · 노원구, 도봉구, 강북구, 성북구, 중랑구")
    try:
        from walking.route import DOLGOJI, GONGNEUNG, LIMITS, MAX_SNAP_M, SEOULTECH
        from walking.scenic import compare_walks, comparison_map
        from walking.scenery_data import PROXY_LABEL

        with st.spinner("보행망을 준비하는 중입니다."):
            (graph, annotations), revisions = load_network()
    except (ImportError, OSError, ValueError, KeyError, TypeError):
        show_preparation()
        return

    points = dict(zip(PLACES, (GONGNEUNG, DOLGOJI, SEOULTECH)))
    with st.form("walking_search"):
        departure, arrival, allowance = st.columns(3)
        start = departure.selectbox("출발지", PLACES, key="walk_departure")
        end = arrival.selectbox("도착지", PLACES, index=1, key="walk_arrival")
        extra_minutes = allowance.number_input(
            "허용 추가 이동시간(분)", min_value=0, value=5, step=1, key="walk_allowance"
        )
        st.form_submit_button("경로 비교", type="primary")
    if start == end:
        st.warning("출발지와 도착지를 서로 다르게 선택해 주세요.")
        return

    request = (revisions, start, end, extra_minutes)
    saved = st.session_state.get("walking_comparison")
    if saved is None or saved[0] != request:
        try:
            with st.spinner("도보 경로를 비교하는 중입니다."):
                result = compare_walks(graph, annotations, points[start], points[end], extra_minutes)
        except ValueError as error:
            st.error(str(error))
            return
        st.session_state["walking_comparison"] = (request, result)
    else:
        result = saved[1]

    shortest, alternative = result.shortest, result.alternative
    st.caption(f"추천 시간 상한 · {shortest.minutes + extra_minutes:.2f}분 (최단경로 + {extra_minutes}분)")
    st.caption(f"{PROXY_LABEL}입니다. 실제 조망 품질은 측정하지 않습니다.")
    fastest_column, scenic_column = st.columns(2)
    with fastest_column:
        show_route("최단경로", shortest, shortest)
    with scenic_column:
        if alternative:
            show_route("풍경 우선 경로", alternative, shortest)
        else:
            with st.container(border=True):
                st.subheader("풍경 우선 경로")
                st.info(f"추가 {extra_minutes}분 이내에 경관 점수가 더 높은 대체 경로를 찾지 못했습니다.")

    st.subheader("보행 경로 지도")
    st.caption("파란색 · 최단경로　|　초록색 · 풍경 우선 경로" if alternative else "파란색 · 최단경로")
    map_html = comparison_map(result, f"{start} → {end}").get_root().render()
    st.iframe(map_html, height=520)
    with st.expander("보행시간과 경관 점수의 기준"):
        st.write(LIMITS)
        st.write(
            f"입력 지점에서 보행망까지 출발 {result.snap_m[0]:.1f}m, 도착 {result.snap_m[1]:.1f}m입니다. "
            f"이 거리는 계산에서 제외하며 가장 가까운 보행 노드가 {MAX_SNAP_M}m를 넘으면 경로를 계산하지 않습니다."
        )
        st.write("공원·녹지·수역 인접 거리는 서로 겹칠 수 있습니다. 추천은 탐색한 후보 안에서 비교합니다.")
