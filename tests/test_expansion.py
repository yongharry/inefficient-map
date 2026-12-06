import unittest
from datetime import datetime
from rail_light import exposure, SEOUL
from inefficient_map_step2 import load_graph
from inefficient_map_step3 import load_scenery
from multimodal import rail_trip

class Expansion(unittest.TestCase):
    def test_transfer(self):
        path,minutes,meters,wait,transfer=rail_trip("4:상계","1:청량리")
        self.assertIn("4:동대문",path)
        self.assertEqual(wait, 6)
        self.assertAlmostEqual(transfer * 60, 162)
        self.assertEqual(len(path),len(set(path)))

    def test_nowon(self):
        self.assertEqual(rail_trip("7:공릉","4:상계")[0][-3:],("7:노원","4:노원","4:상계"))

    def test_crossing(self):
        graph=load_graph()
        scenery=load_scenery(graph)
        for mode,hour,expected in (("야경",22,2),("노을",12,0),("노을",17,2),("야경",12,0)):
            hits=exposure(graph,scenery,["당산","합정"],datetime(2026,12,5,hour,tzinfo=SEOUL),mode)
            self.assertEqual(sum(row[3] for row in hits),expected)
