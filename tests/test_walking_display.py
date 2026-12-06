"""Verify the walking result map supports single and overlapping routes."""
import unittest
from walking.result_map import result_map, scenery_color
from walking.scenic import Comparison, ScenicRoute


class WalkingDisplay(unittest.TestCase):
    def setUp(self):
        self.fast = ScenicRoute((1,2), ((37.61,127.04),(37.62,127.05)), 100, 0, (0,0,0))

    def render(self, alternative):
        result = Comparison(self.fast, alternative, (0,0), 0, 0)
        return result_map(result, {}, None).get_root().render()

    def test_single_route(self):
        html = self.render(None)
        self.assertEqual(html.count('type="button" data-index='), 1)
        self.assertIn('>최단경로</button>', html)
        self.assertNotIn('>풍경 우선 경로</button>', html)

    def test_identical_route_is_drawn_once(self):
        html = self.render(self.fast)
        self.assertEqual(html.count('"className": "walk-solid"'), 1)
        self.assertNotIn('>풍경 우선 경로</button>', html)

    def test_overlapping_routes_have_hit_layers_and_shared_keys(self):
        alternate = ScenicRoute((1,2,3), (*self.fast.coordinates, (37.63,127.06)), 130, 5, (0,0,0))
        html = self.render(alternate)
        self.assertIn('data-index="1">풍경 우선 경로', html)
        self.assertEqual(html.count('"className": "walk-solid"'), 3)
        self.assertEqual(html.count('"className": "route-hit route-hit-'), 3)
        self.assertIn('"pane": "routeInk0"', html)
        self.assertIn('"pane": "routeHit1"', html)
        self.assertEqual(html.count('key: "((37.61, 127.04), (37.62, 127.05))"'), 2)

    def test_color_threshold(self):
        for fractions in [(0,0,0), (.49,.49,.49), (.01,0,0)]:
            self.assertEqual(scenery_color(fractions), "#808781")
        self.assertEqual(scenery_color((0,.5,0)), "#396C49")

    def test_dominant_category(self):
        self.assertEqual(scenery_color((.8,.5,.7)), "#396C49")
        self.assertEqual(scenery_color((.6,.6,.7)), "#358B9B")
        self.assertEqual(scenery_color((.5,0,.5)), "#358B9B")
