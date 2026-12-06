"""Verify the walking UI independently of the on-disk OSM dataset."""

from pathlib import Path
import json
import unittest
from unittest.mock import patch

try:
    from streamlit.testing.v1 import AppTest
    from walking.scenic import Comparison, ScenicRoute
except ModuleNotFoundError as error:
    if error.name not in {"streamlit", "folium", "networkx", "osmnx", "osmium", "shapely"}:
        raise
    AppTest = None


APP = Path(__file__).resolve().parents[1] / "streamlit_app.py"


@unittest.skipUnless(AppTest, "Install requirements.txt and walking/requirements.txt.")
class TestStreamlitWalking(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(APP).run()
        self.shortest = ScenicRoute((1, 2), ((37.6, 127.0), (37.61, 127.01)), 2686, 9.72, (50, 60, 70))
        self.alternative = ScenicRoute(
            (1, 3, 2), ((37.6, 127.0), (37.605, 127.02), (37.61, 127.01)),
            2774, 15.43, (689, 63, 438),
        )

    def open_walking(self):
        self.app.radio("travel_mode").set_value("🚶 보행").run()
        self.assertFalse(self.app.exception)

    def select_example(self):
        self.app.selectbox("walk_departure").select("공릉역 (노원구)").run()
        self.app.selectbox("walk_arrival").select("돌곶이역 (성북구)").run()
        self.assertFalse(self.app.metric)
        self.app.button("walking_search_button").click().run()

    def test_representative_comparison_and_map(self):
        result = Comparison(self.shortest, self.alternative, (6.1, 0.8), 5, 0.8)
        with patch("walking.web.load_network", return_value=((object(), {}), (1,))), patch(
            "walking.scenic.compare_walks", return_value=result
        ) as calculate:
            self.open_walking()
            self.select_example()
            self.assertEqual(self.app.selectbox("walk_departure").value, "공릉역 (노원구)")
            self.assertEqual(self.app.selectbox("walk_arrival").value, "돌곶이역 (성북구)")
            self.assertEqual(calculate.call_args.args[-1], 5)
            self.assertEqual([metric.value for metric in self.app.metric][3::4], ["9.72 / 100", "15.43 / 100"])
            self.assertIn("OpenStreetMap", json.loads(self.app.get("component_instance")[0].proto.json_args)["html"])
            self.app.run()
            calculate.assert_called_once()

    def test_missing_cache_leaves_subway_available(self):
        with patch("walking.web.load_network", side_effect=FileNotFoundError):
            self.open_walking()
            self.assertIn("walking.scenery_data", self.app.code[0].value)
            self.assertFalse(self.app.metric)
        self.app.radio("travel_mode").set_value("🚇 지하철").run()
        self.assertEqual(len(self.app.selectbox("departure").options), 51)

    def test_no_alternative_still_shows_shortest_map(self):
        result = Comparison(self.shortest, None, (6.1, 0.8), 0, 0.1)
        with patch("walking.web.load_network", return_value=((object(), {}), (1,))), patch(
            "walking.scenic.compare_walks", return_value=result
        ):
            self.open_walking()
            self.select_example()
            self.assertIn("대체 경로를 찾지 못했습니다", self.app.info[0].value)
            self.assertEqual(len(self.app.metric), 4)
            self.assertEqual(len(self.app.get("component_instance")), 1)

    def test_resource_reuses_same_revision(self):
        from walking.web import cached_network

        cached_network.clear()
        self.addCleanup(cached_network.clear)
        with patch("walking.scenic.load_scenic_network", side_effect=lambda directory: object()) as load:
            first = cached_network(Path("test"), (1,))
            self.assertIs(first, cached_network(Path("test"), (1,)))
            self.assertIsNot(first, cached_network(Path("test"), (2,)))
            self.assertEqual(load.call_count, 2)
