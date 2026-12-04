"""Tests for spatial coverage and the bounded scenic search."""

import unittest

try:
    import networkx as nx
    import osmium
    import osmnx
    import folium
    import shapely
except ModuleNotFoundError as error:
    if error.name not in {"networkx", "osmium", "osmnx", "folium", "shapely"}:
        raise
    AVAILABLE = False
else:
    from walking.scenery_data import category, coverage, segment_id
    from walking.scenic import compare_walks, profile

    AVAILABLE = True


@unittest.skipUnless(AVAILABLE, "Install walking/requirements.txt first.")
class TestScenicWalking(unittest.TestCase):
    def setUp(self):
        self.graph = nx.MultiDiGraph(crs="EPSG:4326")
        for n, (x, y) in enumerate([(127, 37.6), (127.001, 37.6), (127.002, 37.6),
                                   (127.001, 37.601)], 1):
            self.graph.add_node(n, x=x, y=y)
        for a, b, length in [(1, 2, 100), (2, 3, 100), (1, 4, 130), (4, 3, 130), (4, 2, 50)]:
            self.graph.add_edge(a, b, length=length)
            self.graph.add_edge(b, a, length=length)
        self.annotations = {segment_id(1, 4): [1, 0, 1], segment_id(4, 3): [0, 0, 1]}
        self.start, self.end = (37.6, 127), (37.6, 127.002)

    def test_repeated_area_geometry_is_not_counted_twice(self):
        lines = shapely.linestrings([[(0, 0), (10, 0)], [(0, 10), (10, 10)]])
        box = shapely.box(0, -1, 5, 1)
        self.assertEqual(coverage(lines, [box, box], 0).tolist(), [0.5, 0.0])
        self.assertEqual(coverage(lines, [shapely.box(0, 30, 5, 35)], 0).tolist(), [0, 0])

    def test_underground_river_and_private_park_excluded(self):
        self.assertIsNone(category({"waterway": "stream", "tunnel": "culvert"}, area=False))
        self.assertIsNone(category({"leisure": "park", "access": "private"}, area=True))
        self.assertEqual(category({"waterway": "river"}, area=False), "water")

    def test_exact_budget_accepts_simple_higher_score_route(self):
        result = compare_walks(self.graph, self.annotations, self.start, self.end, 0.8)
        self.assertEqual(result.shortest.nodes, (1, 2, 3))
        self.assertEqual(result.alternative.nodes, (1, 4, 3))
        self.assertEqual(result.alternative.distance_m, 260)
        self.assertGreater(result.alternative.score, result.shortest.score)
        self.assertLessEqual(result.candidates, 12)

    def test_alternative_outside_budget_or_equal_score_is_absent(self):
        for extra in (0, 0.79):
            self.assertIsNone(compare_walks(self.graph, self.annotations, self.start, self.end, extra).alternative)
        self.assertIsNone(compare_walks(self.graph, {}, self.start, self.end, 5).alternative)

    def test_equal_density_does_not_reward_longer_route(self):
        uniform = {segment_id(a, b): [0, 0, 1] for a, b in self.graph.edges()}
        shortest = profile((1, 2, 3), self.graph, uniform)
        detour = profile((1, 4, 3), self.graph, uniform)
        self.assertAlmostEqual(shortest.score, detour.score)
        self.assertIsNone(compare_walks(self.graph, uniform, self.start, self.end, 5).alternative)

    def test_easy_option_and_snap_limit(self):
        self.graph[1][4][0]["highway"] = "steps"
        self.graph[4][3][0]["sac_scale"] = "mountain_hiking"
        self.assertIsNone(compare_walks(self.graph, self.annotations, self.start, self.end, 5, easy=True).alternative)
        with self.assertRaisesRegex(ValueError, "최근접"):
            compare_walks(self.graph, self.annotations, (37.7, 127), self.end, 5)
        with self.assertRaisesRegex(ValueError, "허용 추가시간"):
            compare_walks(self.graph, self.annotations, self.start, self.end, float("inf"))
