"""Walking unit tests and optional checks against the downloaded OSM snapshot."""

import json
import unittest

try:
    import folium
    import networkx as nx
    import osmium
    import osmnx as ox
    from shapely.geometry import box
except ModuleNotFoundError as error:
    if error.name not in {"folium", "networkx", "osmium", "osmnx", "shapely"}:
        raise
    WALKING_AVAILABLE = False
else:
    from walking.download import DISTRICTS, LOCAL, permits_walking, restrict_graph
    from walking.route import EXAMPLES, shortest_walk

    WALKING_AVAILABLE = True


@unittest.skipUnless(WALKING_AVAILABLE, "Install walking/requirements.txt first.")
class TestWalking(unittest.TestCase):
    def setUp(self):
        # Deliberate synthetic fixture for algorithm tests only.
        self.graph = nx.MultiDiGraph(crs="EPSG:4326")
        for node, x in enumerate((127.0, 127.001, 127.002), 1):
            self.graph.add_node(node, x=x, y=37.6)
        self.graph.add_edge(1, 2, length=90, highway="footway")
        self.graph.add_edge(1, 2, length=110, highway="residential")
        self.graph.add_edge(2, 3, length=60, highway="path", sac_scale="hiking")
        self.graph.add_edge(1, 3, length=200, highway="residential")

    def test_distance_time_and_parallel_edges(self):
        route = shortest_walk(self.graph, (37.6, 127.0), (37.6, 127.002))
        self.assertEqual(route.nodes, (1, 2, 3))
        self.assertEqual(route.coordinates[1], (37.6, 127.001))
        self.assertEqual((route.distance_m, route.minutes), (150, 2))
        self.assertEqual(route.highway_types, {"footway": 1, "path": 1})
        self.assertEqual(route.trail_difficulty, ("hiking",))

    def test_no_path_does_not_add_connections(self):
        with self.assertRaisesRegex(ValueError, "방향 제약"):
            shortest_walk(self.graph, (37.6, 127.002), (37.6, 127.0))
        self.graph.remove_edges_from([(2, 3), (1, 3)])
        with self.assertRaisesRegex(ValueError, "서로 다른 연결 요소"):
            shortest_walk(self.graph, (37.6, 127.002), (37.6, 127.0))

    def test_snap_rejects_distant_coordinate(self):
        with self.assertRaisesRegex(ValueError, "최근접"):
            shortest_walk(self.graph, (37.7, 127.0), (37.6, 127.0))

    def test_combined_boundary_preserves_internal_crossing(self):
        left = box(126.999, 37.59, 127.0005, 37.61)
        right = box(127.0005, 37.59, 127.0015, 37.61)
        restrict_graph(self.graph, left.union(right))
        self.assertTrue(self.graph.has_edge(1, 2))
        self.assertNotIn(3, self.graph)

    def test_explicit_access_restrictions(self):
        self.assertFalse(permits_walking({"foot": "no"}))
        self.assertFalse(permits_walking({"access": "private"}))
        self.assertTrue(permits_walking({"access": "no", "foot": "yes"}))
        self.assertFalse(permits_walking({"highway": "trunk"}))
        self.assertTrue(permits_walking({"highway": "trunk", "foot": "designated"}))


@unittest.skipUnless(WALKING_AVAILABLE, "Install walking/requirements.txt first.")
class TestDownloadedWalkingNetwork(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = LOCAL / "walking.graphml"
        if not path.is_file():
            raise unittest.SkipTest("Run walking.download to test real OSM routes.")
        cls.graph = ox.io.load_graphml(path)
        cls.audit = json.loads((LOCAL / "audit.json").read_text(encoding="utf-8"))

    def test_all_five_districts_share_the_largest_component(self):
        self.assertEqual(set(self.audit["district_relations"]), set(DISTRICTS))
        for district in DISTRICTS:
            self.assertGreater(self.audit["largest_component_nodes_by_district"][district], 0)
        self.assertGreater(self.audit["cross_district_osm_segments"]["노원구 ↔ 성북구"], 0)
        self.assertEqual(len(self.graph), self.audit["nodes"])

    def test_representative_routes_use_real_edges(self):
        for example in EXAMPLES:
            with self.subTest(example=example):
                _, start, end = EXAMPLES[example]
                route = shortest_walk(self.graph, start, end)
                self.assertGreater(route.distance_m, 500)
                self.assertLess(route.distance_m, 7000)
                self.assertGreater(route.minutes, 0)
                self.assertTrue(all(self.graph.has_edge(u, v) for u, v in zip(route.nodes, route.nodes[1:])))
