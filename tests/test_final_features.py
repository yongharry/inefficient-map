"""Tests for pilot transfers, selectable walking conditions and scenery layers."""
import unittest
from unittest.mock import patch

try:
    import folium
    import networkx as nx
    from shapely.geometry import box
    import multimodal
    from walking.map_layers import inside, add_layers
    from walking.scenic import Comparison, ScenicRoute, easy_walking_view
except ModuleNotFoundError:
    multimodal = None


@unittest.skipUnless(multimodal, "Install walking/requirements.txt")
class FinalFeatures(unittest.TestCase):
    def test_transfer(self):
        stations, minutes, meters, wait, change = multimodal.rail_trip("7:공릉", "6:돌곶이")
        self.assertEqual(stations[1:3], ("7:태릉입구", "6:태릉입구"))
        self.assertEqual((minutes, meters, wait), (3.5, 2600, 6))
        self.assertAlmostEqual(change * 60, 38)

    def test_direct_train(self):
        stations, minutes, meters, wait, change = multimodal.rail_trip("7:공릉", "7:상봉")
        self.assertEqual((len(stations), meters, wait, change), (5, 3600, 3, 0))

    def test_walking_conditions(self):
        graph = nx.MultiDiGraph()
        graph.add_edge(1, 2, highway="steps")
        graph.add_edge(2, 3, sac_scale="mountain_hiking")
        self.assertTrue(easy_walking_view(graph, False, True).has_edge(1, 2))
        self.assertFalse(easy_walking_view(graph, True, False).has_edge(1, 2))
        self.assertFalse(easy_walking_view(graph, False, True).has_edge(2, 3))

    def test_boundary_uses_longitude_first(self):
        district = box(127, 37, 128, 38)
        self.assertTrue(inside((37.5, 127.5), district))
        self.assertFalse(inside((37.5, 126.5), district))

    def test_mixed_budget(self):
        def walk(a, b, meters, score):
            return ScenicRoute((a,b), ((37,127),(37.1,127.1)), meters, score, (0,0,0))
        direct = Comparison(walk(1,2,1500,40), None, (0,0), 0,0)
        access = Comparison(walk(1,3,75,0), None, (0,0), 0,0)
        egress = Comparison(walk(4,2,75,0), None, (0,0), 0,0)
        for budget, expected in ((0, False), (10, True)):
            with patch.object(multimodal, "compare_walks", side_effect=[direct,access,egress]):
                fastest, alternative = multimodal.compare(None,None,"공릉역 주변","돌곶이역 주변",budget)
                self.assertTrue(fastest.stations)
                self.assertEqual(alternative is not None, expected)
                if alternative:
                    self.assertLessEqual(alternative.minutes, fastest.minutes + budget)
                    self.assertGreater(alternative.score, fastest.score)
