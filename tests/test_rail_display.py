import unittest
from rail_network import network
from ui.rail_map import geometry, ride_shape, station_map

class RailDisplay(unittest.TestCase):
    def test_all_rides_and_reverse(self):
        data = geometry()
        for a,b in network().edges:
            if a[0]!=b[0]:
                continue
            coords,real = ride_shape(a,b,data)
            self.assertEqual(real, a+"|"+b in data["edges"] or b+"|"+a in data["edges"])
            self.assertEqual((coords[0],coords[-1]),(data["stations"][a],data["stations"][b]))
            if network().has_edge(b,a):
                self.assertEqual(ride_shape(b,a,data)[0],coords[::-1])

    def test_fallback_only_for_supported_neighbors(self):
        data={"stations":geometry()["stations"],"edges":{}}
        self.assertEqual(len(ride_shape("2:강남","2:역삼",data)[0]),2)
        self.assertEqual(ride_shape("2:강남","2:시청",data),([],False))
        self.assertEqual(ride_shape("2:시청","1:시청",data),([],False))

    def test_transfer_map(self):
        html=station_map(("2:을지로입구","2:시청","1:시청","1:종각"))
        self.assertEqual(html.count('"className": "rail-track"'),2)
        self.assertEqual(html.count('"className": "rail-link"'),1)
