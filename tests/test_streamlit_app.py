"""Exercise the web interface with the real STEP 4 engine and CSVs."""

from pathlib import Path
import unittest

try:
    from streamlit.testing.v1 import AppTest
except ModuleNotFoundError as error:
    if error.name != "streamlit":
        raise
    AppTest = None


@unittest.skipIf(AppTest is None, "Install requirements.txt to run the Streamlit tests.")
class TestStreamlitApp(unittest.TestCase):
    def setUp(self):
        self.app = AppTest.from_file(Path(__file__).resolve().parents[1] / "streamlit_app.py").run()
        self.assertFalse(self.app.exception)

    def test_both_routes_and_scenery_at_time_limit(self):
        for key in ("departure", "arrival"):
            self.assertEqual(len(self.app.selectbox(key).options), 43)
        self.app.number_input("allowance").set_value(1).run()
        self.assertFalse(self.app.exception)
        self.assertEqual(
            [metric.value for metric in self.app.metric],
            ["32분 00초", "0분 00초", "24.2 km", "16점", "33분 00초", "1분 00초", "24.6 km", "20점"],
        )
        text = "\n".join(item.value for item in self.app.markdown)
        self.assertIn("당산철교", text)
        self.assertIn("잠실철교", text)
        self.assertIn("지상철", text)
        self.assertIn("1. 강남\n2. 역삼", text)

    def test_no_alternative_with_zero_allowance(self):
        self.app.number_input("allowance").set_value(0).run()
        self.assertFalse(self.app.exception)
        self.assertIn("대체 경로가 없습니다", self.app.info[0].value)
        self.assertEqual(len(self.app.metric), 4)

    def test_same_station_shows_warning_and_clears_routes(self):
        self.app.selectbox("arrival").select("강남").run()
        self.assertFalse(self.app.exception)
        self.assertIn("서로 다르게", self.app.warning[0].value)
        self.assertFalse(self.app.metric)
