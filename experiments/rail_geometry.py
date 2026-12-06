"""Build local rail display data: python -m experiments.rail_geometry."""
import json
from pathlib import Path
import networkx as nx
import osmium
from rail_network import network

ROOT = Path(__file__).resolve().parents[1]
PBF = "walking/local/Seoul.osm.pbf"
RELATIONS = {2404374:"2",2718884:"4",4727111:"6",8691809:"1",10727493:"7"}


def objects(kind, ids):
    return osmium.FileProcessor(PBF, kind).with_filter(osmium.filter.IdFilter(ids))


def main():
    routes = {}
    for relation in objects(osmium.osm.RELATION, list(RELATIONS)):
        assert relation.tags.get("ref") == RELATIONS[relation.id]
        routes[relation.id] = ([m.ref for m in relation.members if m.type=="n" and m.role=="stop"],
                               [m.ref for m in relation.members if m.type=="w" and not m.role])
    way_ids = {w for _,ways in routes.values() for w in ways}
    tracks = {w.id:[n.ref for n in w.nodes] for w in objects(osmium.osm.WAY,list(way_ids))
              if w.tags.get("railway") in ("rail","subway","light_rail")}
    ids = {n for nodes in tracks.values() for n in nodes}
    ids.update(n for stops,_ in routes.values() for n in stops)
    coords, names = {}, {}
    for n in objects(osmium.osm.NODE,list(ids)):
        coords[n.id] = [n.location.lat,n.location.lon]
        names[n.id] = n.tags.get("name","").split("(")[0].strip()
    supported = network()
    result = {"stations":{}, "edges":{}, "relations":RELATIONS}
    for rid,(stops,ways) in routes.items():
        line = RELATIONS[rid]+":"
        graph = nx.Graph()
        for w in ways:
            nodes = tracks.get(w,[])
            graph.add_edges_from(zip(nodes,nodes[1:]))
        for n in stops:
            key = line+names.get(n,"")
            if key in supported:
                result["stations"][key] = coords[n]
        for a,b in zip(stops,stops[1:]):
            u,v = line+names.get(a,""),line+names.get(b,"")
            if not supported.has_edge(u,v) or a not in graph or b not in graph or not nx.has_path(graph,a,b):
                continue
            path = nx.shortest_path(graph,a,b)
            if set(path[1:-1]).intersection(stops):
                continue
            result["edges"][u+"|"+v] = [coords[n] for n in path]
    (ROOT/"data/rail_geometry.json").write_text(json.dumps(result,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    print("stations",len(result["stations"]),"edges",len(result["edges"]))
    print("missing stations",set(supported)-result["stations"].keys())
    print("missing rides",[(a,b) for a,b in supported.edges if a[0]==b[0] and a+"|"+b not in result["edges"] and b+"|"+a not in result["edges"]])

if __name__ == "__main__":
    main()

