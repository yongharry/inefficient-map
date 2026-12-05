"""Measure pilot routes from the existing local OSM cache."""
import csv
from pathlib import Path
from time import perf_counter
import folium
from multimodal import compare
from walking.route import EXAMPLES, LOCAL
from walking.scenic import load_scenic_network, compare_walks, comparison_map
from walking.map_layers import add_layers, read_features

def main():
    graph, annotations = load_scenic_network(LOCAL)
    folder = Path(__file__).resolve().parent
    with (folder / "routes.csv").open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.writer(file)
        writer.writerow(("mode","origin","destination","budget_min","fastest_min","fastest_score","alternative_min","alternative_score","search_seconds","rail_path"))
        for title, start, end in EXAMPLES.values():
            result = compare_walks(graph,annotations,start,end,5)
            a,b = result.shortest,result.alternative
            writer.writerow(("walk",*title.split(" → "),5,a.minutes,a.score,b.minutes if b else "",b.score if b else "",result.seconds,""))
        for origin, dest in (("공릉역 주변","먹골역 주변"),("공릉역 주변","돌곶이역 주변"),("서울과학기술대학교","공릉역 주변")):
            started = perf_counter()
            a,b = compare(graph,annotations,origin,dest,5)
            writer.writerow(("mixed",origin,dest,5,a.minutes,a.score,b.minutes if b else "",b.score if b else "",perf_counter()-started," → ".join(a.stations)))
    with (folder/"render.csv").open("w",newline="",encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(("layers","seconds","html_bytes"))
        dataset = read_features(LOCAL/"scenery_features.geojson")
        for layers in (False,True):
            started = perf_counter()
            view = comparison_map(result,title,layer_control=False)
            if layers:
                add_layers(view,result,annotations,dataset)
            folium.LayerControl().add_to(view)
            html = view.get_root().render()
            writer.writerow((layers,perf_counter()-started,len(html.encode())))
            if layers:
                (folder.parent/"docs"/"walking-demo.html").write_text(html, encoding="utf-8")
if __name__ == "__main__":
    main()
