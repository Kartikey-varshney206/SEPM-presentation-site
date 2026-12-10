import itertools, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from route_agent import RoutePlanningAgent
from route_agent.algorithms import search
from route_agent.planner import plan_multi


class T(unittest.TestCase):
    def setUp(self):
        self.a = RoutePlanningAgent()
        self.g = self.a.graph

    def test_astar_matches_dijkstra(self):
        for mode in ("time", "distance"):
            for s, e in itertools.permutations(list(self.g.nodes)[:8], 2):
                r1 = search(self.g, s, e, mode, use_astar=True)
                r2 = search(self.g, s, e, mode, use_astar=False)
                self.assertAlmostEqual(r1.cost(mode), r2.cost(mode), places=6)

    def test_avoid_tolls(self):
        r = search(self.g, "Silk Board", "Electronic City", avoid_tolls=True)
        self.assertTrue(r is None or r.tolls == 0)

    def test_closed_road_reroutes(self):
        r1 = search(self.g, "Majestic", "MG Road")
        self.g.set_closed("Majestic", "MG Road")
        r2 = search(self.g, "Majestic", "MG Road")
        self.assertNotEqual(r1.path, r2.path)

    def test_multi_stop_optimal(self):
        stops = ["Koramangala", "Indiranagar", "Jayanagar"]
        order, route = plan_multi(self.g, "Majestic", stops, end="Majestic")
        best = min(
            sum(search(self.g, a, b).minutes for a, b in zip(o, o[1:]))
            for o in (["Majestic", *p, "Majestic"] for p in itertools.permutations(stops)))
        self.assertAlmostEqual(route.minutes, best, places=6)

    def test_nlp_and_fuzzy(self):
        out = self.a.handle("fastest route from majestc to whitefeild avoid tolls")
        self.assertIn("Majestic", out); self.assertIn("Whitefield", out)


if __name__ == "__main__":
    unittest.main()
