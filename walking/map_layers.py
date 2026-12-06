"""Display real OSM scenery near a route and explain its score."""
import json
from html import escape

import folium
import shapely
from shapely.geometry import LineString, Point, shape

from walking.scenery_data import BUFFERS_M, PROJECT, WEIGHTS, segment_id


def read_features(path):
    features = json.loads(path.read_text(encoding="utf-8"))["features"]
    geometries = [shapely.transform(shape(f["geometry"]), PROJECT.transform, interleaved=False)
                  for f in features]
    return features, shapely.STRtree(geometries)


def inside(point, boundary):
    return boundary.covers(Point(point[1], point[0]))


def add_layers(view, result, annotations, dataset, *, only_route=None):
    features, index = dataset
    layers = {kind: folium.FeatureGroup(name=name, control=only_route is None, show=only_route is None).add_to(view) for kind, name in
              (("park", "공원·정원"), ("green", "숲·녹지"), ("water", "하천·수역"),
               ("icons", "경관 상징"), ("segments", "경관 기여 구간"))}
    drawn = set()
    for route in ((only_route,) if only_route is not None else (result.shortest, result.alternative)):
        if not route or len(route.nodes) < 2:
            continue
        last_icon = {}
        for i, (a, b) in enumerate(zip(route.nodes, route.nodes[1:])):
            fractions = annotations.get(segment_id(a, b))
            if not fractions:
                continue
            coords = route.coordinates[i:i + 2]
            line = LineString([PROJECT.transform(lon, lat) for lat, lon in coords])
            if line.length == 0:
                continue
            evidence = []
            for j in index.query(line, predicate="dwithin", distance=max(BUFFERS_M.values())):
                feature = features[j]
                props = feature["properties"]
                kind = props["category"]
                if line.distance(index.geometries[j]) > BUFFERS_M[kind]:
                    continue
                name = escape(props["name"] or props["osm_id"])
                evidence.append(name)
                if j in drawn:
                    continue
                drawn.add(j)
                color = {"park": "#83bb63", "green": "#478757", "water": "#409fc8"}[kind]
                folium.GeoJson(feature["geometry"], style_function=lambda _, c=color: {
                    "color": c, "fillColor": c, "fillOpacity": 0.22, "weight": 2},
                    tooltip=name).add_to(layers[kind])
            ratios = " · ".join(f"{label} {v:.0%}" for label, v in zip(("공원","녹지","수변"), fractions) if v)
            popup = f"OSM 보행 구간 {a} → {b}<br>{ratios}<br>{', '.join(evidence)}<br>인접성 대리 지표 · 조망 미확인"
            folium.PolyLine(coords, color="#00675b", dash_array="3 6", opacity=0 if only_route is not None else 1, weight=12 if only_route is not None else 4,
                            popup=popup).add_to(layers["segments"])
            icon = "🌊" if fractions[2] else "🌳"
            center = line.interpolate(0.5, normalized=True)
            if icon not in last_icon or center.distance(last_icon[icon]) >= 250:
                folium.Marker(coords[0], icon=folium.DivIcon(html=icon),
                              tooltip=f"{ratios} · 보행 구간 인접성 상징").add_to(layers["icons"])
                last_icon[icon] = center
    return layers
