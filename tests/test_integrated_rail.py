import unittest
import networkx as nx
from collections import Counter
from rail_network import network, rail_trip

class IntegratedRail(unittest.TestCase):
    def test_city_hall_both_directions(self):
        for a,b in (("1:시청","2:시청"),("2:시청","1:시청")):
            self.assertEqual(network()[a][b]["cost"],264)
            self.assertEqual(network()[a][b]["walk"],84)

    def test_interline_travel_cost(self):
        path, ride, _, wait, walk = rail_trip("8:모란", "3:지축")
        edges = [network()[a][b] for a, b in zip(path, path[1:])]
        self.assertTrue(any(edge["walk"] for edge in edges))
        self.assertAlmostEqual((ride+walk+wait)*60, 180+sum(e["cost"] for e in edges))

    def test_scenic_route_beyond_first_128_simple_paths(self):
        # 잠실→서울역: 20분 안의 단순 경로 169개 중 70개가 역·호선을 다시 방문합니다.
        # 7·4호선 한강 횡단 경로는 167번째라서 예전 128개 상한에 잘려 나갔습니다.
        from rail_scenery import alternative, no_revisits
        path = rail_trip("8:잠실", "1:서울역")[0]
        base, other = alternative(path, 20)
        self.assertIsNotNone(other)
        route, (seconds, points, _) = other
        self.assertEqual(base[:2], (2132, 20))
        self.assertEqual((seconds, points), (3328, 36))
        self.assertTrue(no_revisits(route))
        self.assertLessEqual(seconds, base[0] + 20 * 60)
        self.assertGreater(points, base[1])
        self.assertIn("7:청담", route)

    def test_branches_and_direction(self):
        rail = network()
        for a, b in (("2:성수", "2:용답"), ("2:신도림", "2:도림천"),
                     ("5:강동", "5:둔촌동"), ("5:강동", "5:길동")):
            self.assertTrue(rail.has_edge(a, b))
            self.assertTrue(rail.has_edge(b, a))
        self.assertFalse(rail.has_edge("2:신설동", "2:도림천"))
        self.assertFalse(rail.has_edge("5:하남검단산", "5:둔촌동"))
        self.assertTrue(rail.has_edge("6:응암", "6:역촌"))
        self.assertFalse(rail.has_edge("6:역촌", "6:응암"))
        self.assertEqual(rail["8:천호"]["5:천호"]["walk"], 29)


    def test_line_nine_local_and_connectivity(self):
        graph = network()
        counts = Counter(node.split(":")[0] for node in graph)
        self.assertEqual(counts["9"], 38)
        self.assertTrue(nx.is_strongly_connected(graph))
        self.assertEqual(graph["9:개화"]["9:김포공항"]["meters"], 3600)
        self.assertEqual(graph["9:개화"]["9:김포공항"]["seconds"], 280)
        self.assertEqual(graph["9:김포공항"]["9:개화"]["seconds"], 270)
        self.assertEqual(graph["9:석촌"]["8:석촌"]["walk"], 68)
        self.assertFalse(graph.has_edge("9:개화", "9:가양"))
