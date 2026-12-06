from collections import Counter
import json
import unittest

from rail_network import network
from ui.rail_map import geometry, picker_map
from ui.station_picker import accept_station_selection, station_groups


class StationPickerTests(unittest.TestCase):
    def test_support_and_verified_transfers(self):
        groups = station_groups()
        selectable = Counter(node for group in groups for node in group)
        self.assertEqual(selectable, Counter(network().nodes.keys() & geometry()["stations"].keys()))
        self.assertEqual(len(selectable), 318)
        self.assertIn(("1:시청", "2:시청"), groups)
        self.assertIn(("2:동대문역사문화공원", "4:동대문역사문화공원", "5:동대문역사문화공원"), groups)

    def test_only_explicit_supported_selection_is_accepted_once(self):
        state = {}
        self.assertFalse(accept_station_selection(state, {"lat": 37.5, "lng": 127}))
        self.assertFalse(accept_station_selection(state, {"role": "arrival", "station": "9:없는역", "event": "1"}))
        event = {"role": "departure", "station": "1:시청", "event": "2"}
        self.assertTrue(accept_station_selection(state, event))
        self.assertEqual(state["station_selection"], ("departure", "1:시청"))
        self.assertFalse(accept_station_selection(state, event))
        self.assertTrue(accept_station_selection(state, event | {"station": "2:시청", "event": "3"}))
        self.assertEqual(state["station_selection"], ("departure", "2:시청"))

    def test_map_contains_picker_and_route(self):
        initial = picker_map()
        self.assertIn("markerClusterGroup", initial)
        self.assertIn('data-rail-station="2:홍대입구"', initial)
        self.assertIn('data-rail-station="1:시청"', initial)
        self.assertNotIn("rail-track", initial)
        result = picker_map((("departure", "2:강남"), ("arrival", "2:역삼")),
                            ("2:강남", "2:역삼"))
        self.assertIn(json.dumps("출발 강남")[1:-1], result)
        self.assertIn(json.dumps("도착 역삼")[1:-1], result)
        self.assertIn("rail-track", result)
        self.assertIn("requestAnimationFrame(advance)", result)
        self.assertNotIn("markerClusterGroup", result)
        self.assertNotIn('data-rail-station="2:홍대입구"', result)
        self.assertNotIn("L.circleMarker", result)

    def test_result_marks_only_transfers_on_selected_route(self):
        selection = (("departure", "2:을지로입구"), ("arrival", "1:종각"))
        result = picker_map(selection, ("2:을지로입구", "2:시청", "1:시청", "1:종각"))
        self.assertEqual(result.count('"className": "rail-transfer-marker"'), 1)
        self.assertNotIn('data-rail-station="2:시청"', result)
        self.assertIn('"dashArray": "3 7"', result)
