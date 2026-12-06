"""Visualize ordered railway legs and real walking approaches."""
import json
from functools import lru_cache
from pathlib import Path
import folium
from ui.route_comparison import RouteComparison
from ui.pixel_theme import style_map
from rail_network import network
from rail_scenery import metadata,section_score,edge_key

COLORS = {"1":"#0052A4","2":"#008844","4":"#008CC0","6":"#AA642D","7":"#747F00",
          "3":"#EF7C1C","5":"#996CAC","8":"#E6186C","9":"#BDB092"}


@lru_cache(maxsize=1)
def geometry():
    directory = Path(__file__).resolve().parents[1] / "data"
    data = json.loads((directory / "rail_geometry.json").read_text(encoding="utf8"))
    data["stations"].update(json.loads(
        (directory / "rail_station_extension.json").read_text(encoding="utf8")
    ))
    return data


def ride_shape(a,b,data):
    if a[0]!=b[0] or not network().has_edge(a,b):
        return [], False
    edges = data["edges"]
    if a+"|"+b in edges:
        return edges[a+"|"+b], True
    if b+"|"+a in edges:
        return edges[b+"|"+a][::-1], True
    stops = data["stations"]
    return ([stops[a],stops[b]] if a in stops and b in stops else []), False


@lru_cache(maxsize=16)
def picker_map(selected=(), stations=(), events=(), preference="", other=(), other_events=(), summaries=()):
    routes = ((stations, (), (), events, summaries[0] if summaries else ""),) if stations else ()
    if other and other != stations:
        routes += ((other, (), (), other_events, summaries[1]),)
    return station_map(stations, preference=preference, picker=selected, comparison_routes=routes)


def station_map(stations=(), *, walks=(), entrances=(), events=(), preference="", picker=None,
                comparison_routes=()):
    center = (37.55, 126.99) if picker is not None else (37.628, 127.045)
    view = folium.Map(location=center, zoom_start=11)
    if not stations and not walks and picker is None and not comparison_routes:
        return style_map(view).get_root().render()
    data = geometry()
    stops = data["stations"]
    bounds = []
    missing = set()
    comparison = RouteComparison(view) if comparison_routes else None

    def draw_path(stations, walks, entrances, events, route=None):
        def line(coords, color, label, kind, weight, dash=None):
            bounds.extend(coords)
            if len(coords) < 2:
                return None
            options = dict(color=color, weight=weight, dash_array=dash, class_name=kind)
            if route is not None:
                return comparison.add_line(view, route, coords, **options)
            folium.PolyLine(coords, tooltip=label, **options).add_to(view)
            return None

        def finish_leg(coords, *layers):
            if route is not None:
                comparison.add_leg(view, route, coords, [layer for layer in layers if layer])

        def add_marker(marker):
            marker.add_to(view)
            if route is not None:
                route["markers"].append(marker.get_name())

        def marker(point, label, color):
            bounds.append(point)
            add_marker(folium.Marker(point, tooltip=label, popup=label, icon=folium.Icon(color=color)))

        for i, a in enumerate(stations):
            point = stops.get(a)
            if point is None:
                missing.add(a)
                continue
            b = stations[i+1] if i+1 < len(stations) else None
            info = f"{a[0]}호선 {a[2:]}"
            transfer = False
            if b and network().has_edge(a,b):
                edge = network()[a][b]
                transfer = a[0] != b[0]
                if transfer:
                    info += f" → {b[0]}호선 환승 · 보행 {edge['walk']}초"
                    if b in stops:
                        coords = [point, stops[b]]
                        outline = line(coords, "#fffdf5", info, "rail-outline", 9, "3 7") if route is not None else None
                        track = line(coords, "#635968", info, "rail-link", 5 if route is not None else 4, "3 7")
                        finish_leg(coords, outline, track)
                else:
                    coords, real = ride_shape(a, b, data)
                    info += f" → {b[2:]} · {edge['seconds']}초 · {edge['meters']/1000:.1f}km"
                    river = None
                    row = metadata().get(edge_key(a,b))
                    if row and section_score(row):
                        info += f" · {row['description']} · 지상 +2점"
                        if row["han_river_crossing"]:
                            info += " · 한강 횡단 +8점"
                            river = line(coords, "#D18B51", info, "river-crossing", 13, None if real else "4 7")
                    dash = None if real else "4 7"
                    outline = line(coords, "#fffdf5", info, "rail-outline", 10 if route is not None else 9, dash) if real or route is not None else None
                    track = line(coords, COLORS[a[0]], info, "rail-track" if real else "rail-link", 6 if route is not None else 5, dash)
                    finish_leg(coords, river, outline, track)
            if route is not None:
                bounds.append(point)
                if transfer:
                    icon = folium.DivIcon(
                        html='<div style="box-sizing:border-box;width:16px;height:16px;background:#FFFDF5;'
                             'border:2px solid #26382D;font:bold 9px/12px sans-serif;text-align:center">환</div>',
                        class_name="rail-transfer-marker", icon_size=(16,16), icon_anchor=(8,8),
                    )
                    add_marker(folium.Marker(point, icon=icon, tooltip=info, popup=info))
                elif picker is None and (i == 0 or not b):
                    marker(point, info, "green" if i == 0 else "orange")
            elif i == 0 or not b or transfer:
                role, color = ("승차","green") if i == 0 else ("하차","red") if not b else ("환승","orange")
                marker(point, f"{role} · {info}", color)
            else:
                bounds.append(point)
                folium.CircleMarker(point, radius=4, color=COLORS[a[0]], fill=True, fill_color="white",
                                    fill_opacity=1, tooltip=a, popup=info).add_to(view)
        train_leg_count = len(route["legs"]) if route is not None else 0
        access_leg_count = 0
        for i, coords in enumerate(walks):
            if not stations:
                finish_leg(coords, line(coords, "#26382D", "도보 전용", "walk-access", 4))
                marker(coords[0], "도보 출발", "green")
                marker(coords[-1], "도보 도착", "orange" if route is not None else "red")
                continue
            station = stations[0 if i == 0 else -1]
            label = "승차 전 도보" if i == 0 else "하차 후 도보"
            track = line(coords, "#26382D", label, "walk-access", 4)
            if i == 0:
                finish_leg(coords, track)
            marker(coords[0 if i == 0 else -1], "도보 출발" if i == 0 else "도보 도착", "blue")
            if station in stops:
                link = [coords[-1 if i == 0 else 0], entrances[i], stops[station]]
                if i:
                    link.reverse()
                finish_leg(link, line(link, "#635968", "출입구·승강장 개략 연결", "rail-link", 4, "3 7"))
            if i:
                finish_leg(coords, track)
            elif route is not None:
                access_leg_count = len(route["legs"]) - train_leg_count
        if route is not None and stations and walks:
            # The access and entrance links were appended after the train legs.
            legs = route["legs"]
            route["legs"] = (legs[train_leg_count:train_leg_count + access_leg_count]
                             + legs[:train_leg_count] + legs[train_leg_count + access_leg_count:])
        for a,b,middle,_ in events:
            if "2:"+a in stops:
                add_marker(folium.Marker(stops["2:"+a], tooltip=f"{a} → {b} {middle:%H:%M}",
                           icon=folium.DivIcon(html="🌇" if preference=="노을" else "✨")))

    if comparison:
        for index, (route_stations, route_walks, route_entrances, route_events, summary) in enumerate(comparison_routes):
            route = comparison.add_route(("최단경로", "풍경 우선 경로")[index], summary)
            draw_path(route_stations, route_walks, route_entrances, route_events, route)
    else:
        draw_path(stations, walks, entrances, events)

    legend = "노선색 실선 · OSM 철도　진회색 실선 · 도보<br>점선 · 개략 연결 (실제 선로·통로와 다를 수 있음)"
    if missing:
        legend += "<br>좌표 미확인 · " + ", ".join(sorted(missing))
    view.get_root().html.add_child(folium.Element('<aside style="position:absolute;bottom:26px;left:10px;z-index:800;padding:8px;background:#fffdf5;border:2px solid #26382d;font-size:13px">'+legend+'</aside>'))
    if bounds:
        view.fit_bounds(bounds,padding=(45,45),max_zoom=16)
    if picker is not None:
        from ui.station_picker import station_markers
        station_markers(view, dict(picker), stations)
    elif comparison:
        from ui.station_picker import StationEvents
        StationEvents().add_to(view)
    if comparison:
        comparison.add_to(view)
    return style_map(view).get_root().render()
