import unittest
import networkx as nx
from mixed_scenery import Trip, compare_points, rail_leg
from walking.scenery_data import segment_id


class MapScenicTrips(unittest.TestCase):
    def setUp(self):
        self.graph = nx.MultiDiGraph(crs="EPSG:4326")
        for i in range(4):
            self.graph.add_node(i,x=127+i*.001,y=37.6)
        for u,v,m in [(0,1,75),(1,3,75),(0,2,100),(2,3,125)]:
            self.graph.add_edge(u,v,length=m)
        self.annotations = {segment_id(0,2):(1,0,1),segment_id(2,3):(1,0,1)}

    def trip(self,budget):
        return compare_points(self.graph,self.annotations,(37.6,127),(37.6,127.003),budget,{})

    def test_time_boundary(self):
        for budget,expected in [(0,False),(.99,False),(1,True),(5,True),(15,True)]:
            base,other,_,_=self.trip(budget)
            self.assertEqual(other is not None,expected)
            if other:
                self.assertGreater(other.score,base.score)
                self.assertLessEqual(other.minutes,base.minutes+budget)

    def test_confirmed_and_missing_exposure(self):
        for path in (("1:용산","1:노량진"),("4:이촌","4:동작"),("7:자양","7:청담")):
            rail = rail_leg(path)
            self.assertEqual(rail.exposure,rail.ride)
            self.assertEqual(rail.unknown,0)
            self.assertLess(Trip((),rail).score,100)
        self.assertEqual(rail_leg(("7:면목","7:사가정")).unknown,1)

    def test_multiple_rail_candidates(self):
        # Isolate the railway choice using two disconnected access nodes.
        self.graph.remove_edges_from(list(self.graph.edges(keys=True)))
        start,end=(37.6,127),(37.6,127.003)
        entrances={"7:건대입구":(0,start),"1:종각":(3,end)}
        base,other,_,_=compare_points(self.graph,{},start,end,60,entrances)
        self.assertIsNotNone(other)
        self.assertNotEqual(base.rail.stations,other.rail.stations)
        self.assertEqual(len(other.rail.stations),len(set(other.rail.stations)))
        self.assertLessEqual(other.minutes,base.minutes+60)
