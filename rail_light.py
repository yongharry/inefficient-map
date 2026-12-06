"""Seoul outdoor rail exposure at the estimated midpoint of each segment."""

from ui.pixel_theme import style_map
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from astral import Observer
from astral.sun import sunrise, sunset
from inefficient_map_step3 import edge_key

SEOUL = ZoneInfo("Asia/Seoul")
OBSERVER = Observer(37.5665, 126.9780)


def exposure(graph, scenery, stations, departure, mode):
    moment = departure.astimezone(SEOUL)
    matches = []
    for a, b in zip(stations, stations[1:]):
        seconds = next(s for n, s, _ in graph[a] if n == b)
        middle = moment + timedelta(seconds=seconds / 2)
        moment += timedelta(seconds=seconds)
        section = scenery[edge_key(a, b)]
        if section["ground_status"] != "surface":
            continue
        setting = sunset(OBSERVER, middle.date(), SEOUL)
        if mode == "노을":
            qualifies = abs((middle-setting).total_seconds()) <= 1800
        elif mode == "야경":
            qualifies = middle >= setting or middle < sunrise(OBSERVER, middle.date(), SEOUL)
        else:
            raise ValueError("지원하지 않는 시간대입니다.")
        if qualifies:
            matches.append((a,b,middle,2 if section["han_river_crossing"] else 1))
    return matches

def marker_map(events, mode):
    import csv
    from pathlib import Path
    import folium
    with (Path(__file__).parent/"data/light_stations.csv").open(encoding="utf-8") as f:
        points = {}
        for row in csv.DictReader(f):
            points.setdefault(row["station"],(float(row["lat"]),float(row["lon"])))
    view = folium.Map(location=(37.54,127), zoom_start=11)
    bounds = []
    for a,b,middle,_ in dict.fromkeys(events):
        point = points.get(a) or points.get(b)
        if point:
            bounds.append(point)
            folium.Marker(point, icon=folium.DivIcon(html="🌇" if mode=="노을" else "✨"),
                tooltip=f"{a} → {b} · {middle:%H:%M} · 역 위치에 표시한 구간 상징").add_to(view)
    if bounds:
        view.fit_bounds(bounds,max_zoom=14)
    return style_map(view).get_root().render()
