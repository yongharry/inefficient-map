"""Leaflet route layers shared by the walking and railway result maps."""
from pathlib import Path

import folium
from branca.element import MacroElement, Template

_TEMPLATE = Template((Path(__file__).resolve().parents[1] / "walking" / "route_controls.html").read_text(encoding="utf8"))


def geometry_key(coords):
    points = tuple(tuple(point) for point in coords)
    return repr(min(points, points[::-1]))


class RouteComparison(MacroElement):
    _template = _TEMPLATE

    def __init__(self, view, *, walking=False, embedded=False):
        super().__init__()
        self.routes = []
        self.walking = walking
        self.embedded = embedded
        self.view = view

    def add_route(self, label, summary):
        index = len(self.routes)
        folium.map.CustomPane(f"routeInk{index}", z_index=451).add_to(self.view)
        folium.map.CustomPane(f"routeHit{index}", z_index=454, pointer_events=True).add_to(self.view)
        route = {"label": label, "summary": summary, "legs": [], "markers": [], "details": [], "evidence": {}}
        self.routes.append(route)
        return route

    def add_line(self, view, route, coords, **options):
        index = self.routes.index(route)
        layer = folium.PolyLine(coords, opacity=0, **options)
        # Folium's vector options omit Leaflet's pane and interactive fields.
        layer.options.update(pane=f"routeInk{index}", interactive=False)
        layer.add_to(view)
        return layer.get_name()

    def add_leg(self, view, route, coords, layers):
        if len(coords) < 2:
            return
        index = self.routes.index(route)
        hit = folium.PolyLine(coords, opacity=0, weight=20, bubbling_mouse_events=False,
                              class_name=f"route-hit route-hit-{index}")
        hit.options["pane"] = f"routeHit{index}"
        hit.add_to(view)
        route["legs"].append((layers, hit.get_name(), geometry_key(coords)))
