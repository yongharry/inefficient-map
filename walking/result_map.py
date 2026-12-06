"""Render walking results using verified route coordinates and scenery colors."""
import folium

from ui.route_comparison import RouteComparison, geometry_key
from ui.station_picker import StationEvents
from walking.map_layers import add_layers
from walking.scenery_data import segment_id


def scenery_color(fractions):
    park, green, water = fractions
    vegetation = max(park, green)
    if max(vegetation, water) < 0.5:
        return "#808781"
    return "#358B9B" if water >= vegetation else "#396C49"


def result_map(result, annotations, dataset, *, controlled=False, visible=None):
    shortest, alternative = result.shortest, result.alternative
    routes = [("최단경로", shortest)]
    if alternative and alternative.coordinates != shortest.coordinates:
        routes.append(("풍경 우선 경로", alternative))
    view = folium.Map(tiles="OpenStreetMap")
    comparison = RouteComparison(view, walking=True, embedded=not controlled)
    hosts = {}
    bounds = []
    for label, route in routes:
        coords = route.coordinates
        bounds.extend(coords)
        summary = f"{route.minutes:.2f}분 · 추가 {route.minutes-shortest.minutes:.2f}분 · 경관 {route.score:.2f}/100"
        bundle = comparison.add_route(label, summary)
        for i, (u, v) in enumerate(zip(route.nodes, route.nodes[1:])):
            fractions = annotations.get(segment_id(u, v), (0, 0, 0))
            points = coords[i:i+2]
            ink = comparison.add_line(view, bundle, points, color=scenery_color(fractions),
                                      weight=7, class_name="walk-solid")
            comparison.add_leg(view, bundle, points, [ink])
        if dataset is not None:
            for key, layer in add_layers(view, result, annotations, dataset, only_route=route).items():
                if key not in hosts:
                    hosts[key] = folium.FeatureGroup(
                        name=layer.layer_name, show=visible is None or layer.layer_name in visible).add_to(view)
                bundle["details"].append((hosts[key].get_name(), layer.get_name()))
                if key == "segments":
                    bundle["evidence"] = {geometry_key(segment.locations): segment.get_name()
                                          for segment in layer._children.values()}
    for label, point in (("출발", shortest.coordinates[0]), ("도착", shortest.coordinates[-1])):
        folium.Marker(point, tooltip=label).add_to(view)
    view.fit_bounds(bounds, padding=(20,20), max_zoom=17)
    folium.LayerControl().add_to(view)
    if controlled:
        StationEvents().add_to(view)
    comparison.add_to(view)
    return view
