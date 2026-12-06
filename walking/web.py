"""Streamlit presentation for the existing scenic walking engine."""

from ui.pixel_theme import style_map
from walking.cloud_data import dataset_directory

from pathlib import Path

import streamlit as st
import json


LOCAL = Path(__file__).resolve().parent / "local"
PLACES = ("공릉역 (노원구)", "돌곶이역 (성북구)", "서울과학기술대학교 (노원구)")


@st.cache_resource(max_entries=1)
def scenery_layers(path, revision):
    from walking.map_layers import read_features
    return read_features(path)


@st.cache_resource(max_entries=1)
def district_boundary(path, revision):
    from shapely import union_all
    from shapely.geometry import shape
    return union_all([shape(f["geometry"]) for f in json.loads(path.read_text(encoding="utf-8"))["features"]])


def show_point_preview(canvas, selected):
    import folium
    preview = folium.Map()
    for point, label in zip(selected, ("출발", "도착")):
        folium.Marker(point, tooltip=label).add_to(preview)
    preview.fit_bounds(selected, max_zoom=16)
    canvas.iframe(style_map(preview).get_root().render(), height=680)


def pick_points(graph, canvas, *, preview=True):
    import folium
    from streamlit_folium import st_folium
    from walking.map_layers import inside
    from walking.route import snap
    path = dataset_directory(LOCAL) / "districts.geojson"
    if not path.exists():
        show_preparation()
        return
    boundary = district_boundary(path, path.stat().st_mtime_ns)
    selected = st.session_state.setdefault("chosen_points", [])
    version = st.session_state.setdefault("picker_version", 0)
    left, right = st.columns(2)
    undo = left.button("마지막 지점 다시 선택", disabled=not selected)
    clear = right.button("선택 초기화", disabled=not selected)
    if undo or clear:
        if undo:
            selected.pop()
        else:
            selected.clear()
        st.session_state["picker_version"] += 1
        st.rerun()
    st.caption(("지도에서 출발지를 클릭하세요.", "지도에서 도착지를 클릭하세요.", "두 지점을 선택했습니다.")[len(selected)])
    if len(selected) == 2:
        if preview:
            show_point_preview(canvas, selected)
        return tuple(selected)
    view = folium.Map(location=selected[-1] if selected else (37.633,127.045), zoom_start=13)
    folium.GeoJson(boundary.__geo_interface__, interactive=False, style_function=lambda _: {
        "color":"#238455","weight":2,"fillOpacity":0.04}).add_to(view)
    for label, point in zip(("출발", "도착"), selected):
        folium.Marker(point, tooltip=label).add_to(view)
    from branca.element import Element
    view.get_root().header.add_child(Element("<style>#map_div{height:100dvh!important}</style>"))
    with canvas.container():
        click = st_folium(style_map(view), height=350, use_container_width=True, key=f"walking_picker_{version}",
                          returned_objects=["last_clicked"]).get("last_clicked")
    if click and len(selected) < 2:
        point = (click["lat"], click["lng"])
        try:
            if not inside(point, boundary):
                raise ValueError("지원하는 5개 구 안의 지점을 선택해 주세요.")
            snap(graph, point)
            if point in selected:
                raise ValueError("서로 다른 지점을 선택해 주세요.")
        except ValueError as exc:
            st.warning(str(exc))
        else:
            selected.append(point)
            st.session_state["picker_version"] += 1
            st.rerun()
    if len(selected) == 2:
        return tuple(selected)


@st.cache_resource(max_entries=1, show_spinner=False)
def cached_network(directory, revisions):
    from walking.scenic import load_scenic_network

    # File revisions participate in the cache key so rebuilt data is reloaded.
    return load_scenic_network(directory)


def load_network():
    directory = dataset_directory(LOCAL, install=True)
    files = (directory / "walking.graphml", directory / "scenery_edges.json")
    stats = [path.stat() for path in files]
    revisions = tuple((stat.st_mtime_ns, stat.st_size) for stat in stats)
    return cached_network(directory, revisions), revisions


def show_preparation():
    st.warning("보행 데이터를 준비하지 못했습니다. 잠시 후 다시 확인해 주세요. 로컬 설치는 아래 명령을 사용할 수 있습니다.")
    st.code(
        "python -m pip install -r walking/requirements.txt\n"
        "python -m walking.download\n"
        "python -m walking.scenery_data",
        language="powershell",
    )
    if st.button("보행 데이터 다시 확인"):
        st.rerun()


def show_route(title, route, baseline):
    with st.container(border=True, key="card_" + ("fast" if title=="최단경로" else "scenic")):
        st.subheader(title)
        st.metric("예상 이동시간", f"{route.minutes:.2f}분")
        st.metric("추가 이동시간", f"{route.minutes - baseline.minutes:.2f}분")
        st.metric("거리", f"{route.distance_m / 1000:.2f} km")
        st.metric("경관 대리 점수", f"{route.score:.2f} / 100")
        st.markdown("**경관 지물 주변을 걷는 거리**")
        park, green, water = route.nearby_m
        for label, meters in zip(("공원", "녹지", "하천·수역"), (park, green, water)):
            fraction = meters / route.distance_m if route.distance_m else 0
            st.write(f"{label} {meters:,.0f}m ({fraction:.1%})")


def show_walking(canvas):
    from ui.rail_map import station_map
    st.caption("서울 동북부 보행망 · 노원구, 도봉구, 강북구, 성북구, 중랑구")
    try:
        from walking.route import DOLGOJI, GONGNEUNG, LIMITS, MAX_SNAP_M, SEOULTECH
        from walking.scenic import compare_walks
        from walking.scenery_data import PROXY_LABEL

        with st.spinner("보행망을 준비하는 중입니다."):
            (graph, annotations), revisions = load_network()
    except (ImportError, OSError, ValueError, KeyError, TypeError):
        show_preparation()
        canvas.iframe(station_map(), height=680)
        return

    points = dict(zip(PLACES, (GONGNEUNG, DOLGOJI, SEOULTECH)))
    manual = st.radio("위치 지정", ("대표 지점", "지도 클릭"), horizontal=True) == "지도 클릭"
    if manual:
        chosen = pick_points(graph, canvas, preview=False)
        if not chosen:
            from ui.map_layout import search_requested
            search_requested("walking_search",None,False)
            return
        points = {f"{label} {lat:.6f}, {lon:.6f}": (lat, lon) for label, (lat, lon) in zip(("출발", "도착"), chosen)}
    from ui.map_layout import search_requested
    names = list(points)
    start = st.selectbox("출발지", names, index=0 if manual else None, placeholder="출발지를 선택하세요", key="map_start" if manual else "walk_departure", disabled=manual)
    end = st.selectbox("목적지", names, index=1 if manual else None, placeholder="목적지를 선택하세요", key="map_end" if manual else "walk_arrival", disabled=manual)
    extra_minutes = st.number_input("허용 추가 이동시간(분)", min_value=0, value=5, step=1, key="walk_allowance")
    condition = st.selectbox("보행 조건", ("기본 보행", "계단 회피", "어려운 등산로 회피", "일반 보행로 우선 (계단·어려운 등산로 제외)"))
    ready = search_requested("walking_search", (manual,start,end,extra_minutes,condition), bool(start and end and start != end))
    if not ready:
        if manual:
            show_point_preview(canvas, chosen)
        else:
            canvas.iframe(station_map(), height=680)
        return
    if start == end:
        st.warning("출발지와 도착지를 서로 다르게 선택해 주세요.")
        return

    request = (revisions, points[start], points[end], extra_minutes, condition)
    saved = st.session_state.get("walking_comparison")
    if saved is None or saved[0] != request:
        try:
            with st.spinner("도보 경로를 비교하는 중입니다."):
                result = compare_walks(graph, annotations, points[start], points[end], extra_minutes,
                                       easy=condition.startswith("일반"), avoid_steps=condition=="계단 회피",
                                       avoid_difficult=condition=="어려운 등산로 회피")
        except ValueError as error:
            st.error(str(error))
            if manual:
                show_point_preview(canvas, chosen)
            else:
                canvas.iframe(station_map(), height=680)
            return
        st.session_state["walking_comparison"] = (request, result)
    else:
        result = saved[1]

    shortest, alternative = result.shortest, result.alternative
    st.caption(f"추천 시간 상한 · {shortest.minutes + extra_minutes:.2f}분 (최단경로 + {extra_minutes}분)")
    st.caption(f"{PROXY_LABEL}입니다. 실제 조망 품질은 측정하지 않습니다.")
    show_route("최단경로", shortest, shortest)
    if alternative:
        show_route("풍경 우선 경로", alternative, shortest)
    else:
        with st.container(border=True):
            st.subheader("풍경 우선 경로")
            st.info(f"추가 {extra_minutes}분 이내에 경관 점수가 더 높은 대체 경로를 찾지 못했습니다.")

    st.subheader("보행 경로 지도")
    from walking.result_map import result_map
    from ui.station_picker import render_station_picker, route_controls
    feature_path = dataset_directory(LOCAL) / "scenery_features.geojson"
    dataset = scenery_layers(feature_path, feature_path.stat().st_mtime_ns) if feature_path.exists() and annotations else None
    choices = ("최단경로", "풍경 우선 경로") if alternative and alternative.coordinates != shortest.coordinates else ("최단경로",)
    controls = route_controls("walking", choices, request)
    layers = ["공원·정원","숲·녹지","하천·수역","경관 상징","경관 기여 구간"]
    visible = st.multiselect("지도 경관 레이어", layers, default=layers)
    if alternative:
        st.write(f"추가 {alternative.minutes-shortest.minutes:.2f}분에 경관 점수가 "
                 f"{alternative.score-shortest.score:.2f}점 높아집니다.")
    map_key = str(hash((request, tuple(visible))))
    cached_map = st.session_state.get("walking_result_map")
    if cached_map is None or cached_map[0] != map_key:
        view = result_map(result, annotations, dataset, controlled=True, visible=visible)
        cached_map = map_key, style_map(view).get_root().render()
        st.session_state["walking_result_map"] = cached_map
    render_station_picker(canvas, cached_map[1], True, namespace="walking",
                          map_key=map_key, motion_key=str(hash(request)), controls=controls)
    with st.expander("보행시간과 경관 점수의 기준"):
        st.write(LIMITS)
        st.write(
            f"입력 지점에서 보행망까지 출발 {result.snap_m[0]:.1f}m, 도착 {result.snap_m[1]:.1f}m입니다. "
            f"이 거리는 계산에서 제외하며 가장 가까운 보행 노드가 {MAX_SNAP_M}m를 넘으면 경로를 계산하지 않습니다."
        )
        st.write("공원·녹지·수역 인접 거리는 서로 겹칠 수 있습니다. 추천은 탐색한 후보 안에서 비교합니다.")
