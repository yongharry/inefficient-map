"""Selectable supported railway stations and Streamlit state synchronization."""
from collections import defaultdict
from functools import lru_cache
from html import escape
from pathlib import Path
from uuid import uuid4

import folium
from branca.element import MacroElement, Template
from folium.plugins import MarkerCluster
import networkx as nx
import streamlit as st
from streamlit.components.v1 import declare_component

from rail_network import network
from ui.rail_map import COLORS, geometry

_component = declare_component("station_selector", path=str(Path(__file__).with_name("station_component")))


@lru_cache(maxsize=1)
def station_groups():
    rail = network()
    verified = geometry()["stations"]
    graph = nx.Graph()
    graph.add_nodes_from(sorted(rail.nodes & verified.keys()))
    graph.add_edges_from(
        (a, b) for a, b, edge in rail.edges(data=True)
        if edge["walk"] and a in graph and b in graph
    )
    return tuple(sorted(tuple(sorted(group)) for group in nx.connected_components(graph)))


class StationEvents(MacroElement):
    _template = Template("""
        {% macro script(this, kwargs) %}
        (() => {
            const map = {{ this._parent.get_name() }};
            const publishView = () => {
                const center = map.getCenter();
                map.getContainer().dataset.stationMapZoom = map.getZoom();
                parent.postMessage({type: "rail-map-view",
                    viewport: {center: [center.lat, center.lng], zoom: map.getZoom()}}, "*");
            };
            window.addEventListener("message", ({source, data}) => {
                if (source !== parent || data?.type !== "rail-map-restore") return;
                if (data.viewport) map.setView(data.viewport.center, data.viewport.zoom, {animate: false});
                map.on("moveend", publishView);
                publishView();
            });
            map.getContainer().addEventListener("click", (event) => {
                const button = event.target.closest("button[data-rail-station]");
                if (!button) return;
                publishView();
                parent.postMessage({type: "rail-station-selection", selection: {
                    role: button.dataset.role,
                    station: button.dataset.railStation,
                    event: `${Date.now()}-${Math.random()}`
                }}, "*");
                map.closePopup();
            });
            parent.postMessage({type: "rail-map-ready"}, "*");
        })();
        {% endmacro %}
    """)


def station_markers(view, selected, route):
    cluster = None
    if not route:
        cluster = MarkerCluster(options={
            "maxClusterRadius": 30, "disableClusteringAtZoom": 15,
            "showCoverageOnHover": False, "zoomToBoundsOnClick": True,
        }).add_to(view)
    points = geometry()["stations"]
    roles = defaultdict(list)
    for role, station in selected.items():
        roles[station].append(role)

    for group in station_groups():
        active = [node for node in group if node in roles]
        if route and not active:
            continue
        name = " / ".join(dict.fromkeys(node[2:] for node in group))
        transfer = len(group) > 1
        popup = [f"<strong>{escape(name)}</strong>"]
        for node in group:
            buttons = " ".join(
                f'<button type="button" data-role="{role}" data-rail-station="{escape(node)}">{text}</button>'
                for role, text in (("departure", "출발지로 지정"), ("arrival", "목적지로 지정"))
            )
            popup.append(f'<div class="station-line"><span style="border-color:{COLORS[node[0]]}">{node[0]}호선</span>{buttons}</div>')
        positions = defaultdict(list)
        for node in active or group[:1]:
            positions[tuple(points[node])].append(node)
        for point, nodes in positions.items():
            visible_roles = {role for node in nodes for role in roles.get(node, ())}
            label = " · ".join(title for role, title in (("departure", "출발"), ("arrival", "도착"))
                               if role in visible_roles)
            color = COLORS[nodes[0][0]]
            if visible_roles == {"departure", "arrival"}:
                color = "linear-gradient(90deg, #396C49 50%, #BD5E29 50%)"
            elif visible_roles:
                color = "#396C49" if "departure" in visible_roles else "#BD5E29"
            symbol = label or ("환" if transfer else nodes[0][0])
            width = 64 if label else 28
            icon = folium.DivIcon(
                html=f'<span class="station-pin" style="background:{color}">{symbol}</span>',
                class_name="station-picker-marker",
                icon_size=(width, 28), icon_anchor=(width // 2, 14),
            )
            folium.Marker(point, icon=icon, title=f"{label} {name}".strip(),
                          tooltip=f"{name} · {' / '.join(n[0]+'호선' for n in group)}",
                          popup=folium.Popup("".join(popup), max_width=320),
                          z_index_offset=1000 if active else 0).add_to(view if active else cluster)

    view.get_root().header.add_child(folium.Element("""
        <style>
        .station-pin {display:grid;place-items:center;height:100%;min-width:28px;box-sizing:border-box;
          color:white;border:2px solid #26382D;box-shadow:2px 2px #26382D;
          font: bold 12px Galmuri11,"Malgun Gothic",monospace;background:#396C49}
        .station-line {display:flex;align-items:center;gap:4px;margin-top:6px;white-space:nowrap}
        .station-line span {font-weight:bold;min-width:36px;border-left:4px solid;padding-left:4px}
        .station-line button {font:inherit;min-height:36px;padding:4px;background:#FFFDF5;color:#26382D;
          border:2px solid #26382D;cursor:pointer}
        </style>"""))
    StationEvents().add_to(view)


def accept_station_selection(state, selection):
    if not isinstance(selection, dict):
        return False
    role, node, event = (selection.get(key) for key in ("role", "station", "event"))
    if (role not in ("departure", "arrival") or not isinstance(node, str)
            or node not in network() or node not in geometry()["stations"]
            or not isinstance(event, str) or state.get("station_event") == event):
        return False
    state["station_event"] = event
    state["station_selection"] = (role, node)
    return True


def route_controls(namespace, labels, request):
    key = namespace + "_route_choice"
    request_key = namespace + "_route_choice_request"
    pending = st.session_state.pop(namespace + "_route_pending", None)
    if st.session_state.get(request_key) != request:
        st.session_state[request_key] = request
        st.session_state[key] = labels[-1]
    elif pending is not None and pending < len(labels):
        st.session_state[key] = labels[pending]
    index = labels.index(st.radio("지도 표시 경로", labels, horizontal=True, key=key)) if len(labels) > 1 else 0
    animate = st.toggle("경로 애니메이션", value=True, key=namespace + "_motion")
    counter = namespace + "_replay_count"

    def replay():
        st.session_state[counter] = st.session_state.get(counter, 0) + 1

    st.button("다시 보기", disabled=not animate, key=namespace + "_replay", on_click=replay)
    return {"selected": index, "animate": animate, "replay": st.session_state.get(counter, 0), "count": len(labels)}


def render_station_picker(canvas, html, showing_route, *, namespace="rail", map_key=None,
                          motion_key=None, controls=None):
    viewport = namespace + "_viewport_key"
    if viewport not in st.session_state:
        st.session_state[viewport] = "map-view-" + uuid4().hex
    widget_key = f"{namespace}_picker_{st.session_state.get('picker_version', 0)}"

    def handle_selection():
        value = st.session_state.get(widget_key)
        if namespace == "rail" and accept_station_selection(st.session_state, value):
            return
        if not controls or not isinstance(value, dict) or value.get("map_key") != map_key:
            return
        index = value.get("route")
        if type(index) is int and 0 <= index < controls["count"]:
            st.session_state[namespace + "_route_pending"] = index

    with canvas.container():
        _component(html=html, showing_route=showing_route, viewport_key=st.session_state[viewport],
                   map_key=map_key, motion_key=motion_key or map_key, controls=controls,
                   key=widget_key, on_change=handle_selection)
