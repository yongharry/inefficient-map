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
        self.app = AppTest.from_file(Path(__file__).resolve().parents[1] / "streamlit_app.py", default_timeout=10).run()
        self.assertFalse(self.app.exception)

    def select_example(self):
        self.app.selectbox("departure").select("강남").run()
        self.app.selectbox("arrival").select("이대").run()

    def test_initial_and_reset(self):
        self.assertIsNone(self.app.selectbox("departure").value)
        self.assertIsNone(self.app.selectbox("arrival").value)
        self.assertTrue(self.app.button("rail_search_button").disabled)
        self.select_example()
        self.assertFalse(self.app.metric)
        self.app.button("rail_search_button").click().run()
        self.assertTrue(any("전체 예상" in item.value for item in self.app.markdown))
        self.app.button("reset_inputs").click().run()
        self.assertIsNone(self.app.selectbox("departure").value)
        self.assertIsNone(self.app.selectbox("arrival").value)
        self.assertFalse(self.app.metric)

    def test_both_routes_and_scenery_at_time_limit(self):
        for key in ("departure", "arrival"):
            self.assertEqual(len(self.app.selectbox(key).options), 51)
        self.select_example()
        self.app.number_input("allowance").set_value(1).run()
        self.app.button("rail_search_button").click().run()
        self.assertFalse(self.app.exception)
        text = "\n".join(item.value for item in self.app.markdown)
        self.assertIn("2:교대 → 3:교대", text)
        self.assertIn("전체 예상 34.62분", text)
        self.assertIn("추가 0.38분 · 확인된 경관 16점", text)
        self.assertIn("2:당산 → 2:합정", text)

    def test_no_alternative_with_zero_allowance(self):
        self.select_example()
        self.app.number_input("allowance").set_value(0).run()
        self.app.button("rail_search_button").click().run()
        self.assertFalse(self.app.exception)
        self.assertIn("후보를 찾지 못했습니다", self.app.info[0].value)
        self.assertFalse(any(item.label == "지도 표시 경로" for item in self.app.radio))

    def test_same_station_shows_warning_and_clears_routes(self):
        self.select_example()
        self.app.selectbox("arrival").select("강남").run()
        self.assertFalse(self.app.exception)
        self.assertIn("서로 다르게", self.app.warning[0].value)
        self.assertFalse(self.app.metric)

    def test_line_two_single_ride_displays_wait_and_unknown_scenery(self):
        self.app.selectbox("departure").select("강남").run()
        self.app.selectbox("arrival").select("역삼").run()
        self.app.button("rail_search_button").click().run()
        self.assertFalse(self.app.exception)
        values = {metric.label: metric.value for metric in self.app.metric}
        self.assertEqual(values["전체 예상시간"], "4분 00초")
        self.assertEqual(values["확인된 경관 점수"], "평가 자료 없음")
