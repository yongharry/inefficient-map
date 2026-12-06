import unittest
from itertools import pairwise
from inefficient_map_step2 import load_graph
from inefficient_map_step3 import load_scenery, score_path
from rail_network import network, rail_trip
from rail_scenery import alternative, assess, no_revisits, metadata, edge_key
from ui.rail_map import station_map

class RailScenery(unittest.TestCase):
    def test_gangnam_to_ewha_trip_breakdown(self):
        path, ride, _, wait, walk = rail_trip("2:강남", "2:이대")
        self.assertEqual((ride, wait), (22.5, 9))
        self.assertAlmostEqual(walk * 60, 187)
        transfers = [(a, b, network()[a][b]["walk"]) for a, b in pairwise(path)
                     if network()[a][b]["walk"]]
        self.assertEqual(transfers, [
            ("2:교대", "3:교대", 63),
            ("3:을지로3가", "2:을지로3가", 124),
        ])
        base, (scenic, stats) = alternative(path, 1)
        self.assertEqual(base, (2077, 0, 16))
        self.assertEqual(stats, (2100, 16, 15))
        self.assertTrue(all(station.startswith("2:") for station in scenic))
        self.assertEqual(sum(network()[a][b]["seconds"] for a, b in pairwise(scenic)), 1920)
        legacy_score, *_ = score_path([node[2:] for node in scenic], load_scenery(load_graph()))
        self.assertEqual(legacy_score, stats[1])

    def test_crossings(self):
        for a,b in (("1:용산","1:노량진"),("4:이촌","4:동작"),("7:자양","7:청담")):
            self.assertEqual(assess([a,b])[1:],(10,0))
            self.assertEqual(assess([b,a])[1:],(10,0))
            self.assertIn("river-crossing",station_map([a,b]))

    def test_unknown_and_surveyed(self):
        self.assertEqual(assess(["6:석계","6:돌곶이"])[1:],(0,0))
        self.assertEqual(assess(["7:면목","7:사가정"])[1:],(0,1))
        self.assertEqual(assess(["7:건대입구","7:자양"])[1:],(2,0))

    def test_budget_and_transfer(self):
        path=rail_trip("7:건대입구","1:종각")[0]
        base,other=alternative(path,60)
        self.assertIsNotNone(other)
        route,stats=other
        self.assertEqual((route[0],route[-1]),(path[0],path[-1]))
        self.assertTrue(no_revisits(route))
        self.assertGreater(stats[1],base[1])
        self.assertLessEqual(stats[0],base[0]+3600)
