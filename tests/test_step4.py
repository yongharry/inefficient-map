"""STEP 4 순환선 경로 비교와 콘솔 출력의 회귀 테스트."""

from contextlib import redirect_stdout
from io import StringIO
import unittest
from unittest.mock import patch

from inefficient_map_step2 import load_graph, shortest_path
from inefficient_map_step3 import load_scenery
from inefficient_map_step4 import main, recommend_routes


class TestStep4(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.graph = load_graph()
        cls.scenery = load_scenery(cls.graph)

    def test_alternative_at_exact_time_limit_in_both_directions(self):
        for start, end in (("강남", "이대"), ("이대", "강남")):
            with self.subTest(start=start, end=end):
                shortest, alternative = recommend_routes(self.graph, self.scenery, start, end, 1)
                self.assertEqual((shortest.seconds, shortest.score), (1920, 16))
                self.assertEqual((alternative.seconds, alternative.score), (1980, 20))
                for route in (shortest, alternative):
                    self.assertEqual((route.stations[0], route.stations[-1]), (start, end))
                    self.assertEqual(len(route.stations), len(set(route.stations)))
                self.assertEqual(set(shortest.stations) & set(alternative.stations), {start, end})
                _, baseline_seconds, baseline_km = shortest_path(self.graph, start, end)
                self.assertEqual((shortest.seconds, shortest.distance_km), (baseline_seconds, baseline_km))

    def test_higher_score_outside_time_limit_is_not_recommended(self):
        shortest, alternative = recommend_routes(self.graph, self.scenery, "강남", "이대", 0)
        self.assertEqual((shortest.seconds, shortest.score), (1920, 16))
        self.assertIsNone(alternative)

    def test_equal_travel_times_favor_higher_score(self):
        shortest, alternative = recommend_routes(self.graph, self.scenery, "강변", "신도림", 0)
        self.assertEqual((shortest.seconds, shortest.score), (1950, 20))
        self.assertIsNone(alternative)

    def test_equal_scenery_scores_do_not_justify_detour(self):
        neutral_scenery = {
            edge: {"ground_status": "unclassified", "han_river_crossing": False, "description": ""}
            for edge in self.scenery
        }
        shortest, alternative = recommend_routes(self.graph, neutral_scenery, "강남", "이대", 60)
        self.assertEqual(shortest.score, 0)
        self.assertIsNone(alternative)

    def test_invalid_inputs(self):
        for start, end, extra in (("강남", "강남", 1), ("가짜역", "이대", 1),
                                  ("강남", "이대", -1), ("강남", "이대", 0.5)):
            with self.subTest(start=start, end=end, extra=extra), self.assertRaises(ValueError):
                recommend_routes(self.graph, self.scenery, start, end, extra)

    def test_disconnected_cycle_is_rejected(self):
        graph = {**self.graph, "A": [("B", 60, 1), ("C", 60, 1)],
                 "B": [("C", 60, 1), ("A", 60, 1)],
                 "C": [("A", 60, 1), ("B", 60, 1)]}
        for end in ("이대", "A"):
            with self.subTest(end=end), self.assertRaises(ValueError):
                recommend_routes(graph, self.scenery, "강남", end, 1)

    def test_console_comparison_and_no_alternative(self):
        for extra, expected in (("1", "--- 풍경 우선 대체 경로 ---"),
                                ("0", "풍경 점수가 높은 대체 경로가 없습니다.")):
            with self.subTest(extra=extra):
                output = StringIO()
                with patch("builtins.input", side_effect=[" 강남역 ", "이대역", extra]), redirect_stdout(output):
                    main()
                self.assertIn("표준 역간 소요시간 합계: 32분 00초", output.getvalue())
                self.assertIn("풍경 점수(프로젝트 임시 기준): 16점", output.getvalue())
                self.assertIn(expected, output.getvalue())


if __name__ == "__main__":
    unittest.main()
