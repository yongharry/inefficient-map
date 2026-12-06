import unittest
from pathlib import Path
import json
from streamlit.testing.v1 import AppTest

class Layout(unittest.TestCase):
    def test_initial_map_and_sidebar(self):
        app = AppTest.from_file(Path(__file__).resolve().parents[1]/"streamlit_app.py").run()
        self.assertFalse(app.exception)
        self.assertEqual(app.sidebar.title[0].value, "비효율 지도")
        maps = app.main.get("component_instance")
        self.assertEqual(len(maps), 1)
        self.assertIn("OpenStreetMap", json.loads(maps[0].proto.json_args)["html"])

    def test_modes_in_panel(self):
        app = AppTest.from_file(Path(__file__).resolve().parents[1]/"streamlit_app.py").run()
        self.assertEqual(app.sidebar.radio[0].options, ["🚇 지하철","🚶 보행"])
