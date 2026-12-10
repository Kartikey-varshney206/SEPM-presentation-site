"""
Unit + integration tests for all 8 agents.

    python -m unittest discover -s tests -v
"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.agent5_predictive_analytics import HoltForecaster  # noqa: E402
from core.message_bus import MessageBus  # noqa: E402
from core.simulation import TransportSystem  # noqa: E402


class TestMessageBus(unittest.TestCase):
    def test_publish_subscribe_and_services(self):
        bus = MessageBus()
        got = []
        bus.subscribe("a.b", lambda m: got.append(m.payload["x"]))
        bus.subscribe("*", lambda m: got.append("any"))
        bus.publish("a.b", "test", {"x": 1})
        self.assertEqual(got, [1, "any"])
        bus.register_service("add", lambda a, b: a + b)
        self.assertEqual(bus.request("add", a=2, b=3), 5)
        with self.assertRaises(LookupError):
            bus.request("missing")


class TestAgent1TrafficIntelligence(unittest.TestCase):
    def test_congestion_index_and_signals(self):
        s = TransportSystem(seed=1).run(20)
        t = s.traffic
        self.assertTrue(0 <= t.congestion_index <= 100)
        self.assertEqual(len(t.smoothed), len(s.world.city.roads))
        for plan in t.signal_plans.values():
            if plan["mode"] == "ADAPTIVE":
                self.assertEqual(plan["ns"] + plan["ew"], t.CYCLE_S - t.LOST_TIME_S)
                self.assertGreaterEqual(min(plan["ns"], plan["ew"]), t.MIN_GREEN_S)

    def test_classify(self):
        from agents.agent1_traffic_intelligence import TrafficIntelligenceAgent as T
        self.assertEqual([T.classify(r) for r in (0.2, 0.6, 0.9, 1.2)], ["FREE", "MODERATE", "HEAVY", "JAMMED"])


class TestAgent2RoutePlanning(unittest.TestCase):
    def setUp(self):
        self.s = TransportSystem(seed=2)
        self.s.step()
        self.city = self.s.world.city

    def brute_force_best(self, a, b):
        """Dijkstra without heuristic, to verify A* optimality."""
        r = self.s.route
        dist = {a: 0.0}
        todo = set(self.city.nodes)
        while todo:
            u = min(todo, key=lambda n: dist.get(n, math.inf))
            todo.remove(u)
            for v in self.city.neighbors(u):
                d = dist.get(u, math.inf) + r.edge_cost((u, v))
                if d < dist.get(v, math.inf):
                    dist[v] = d
        return dist[b]

    def test_astar_is_optimal(self):
        for a, b in ((0, 35), (5, 30), (14, 21), (3, 33)):
            plan = self.s.route.plan(a, b)
            self.assertTrue(plan["found"])
            self.assertAlmostEqual(plan["eta_min"], self.brute_force_best(a, b), places=1)

    def test_avoids_closed_road(self):
        plan = self.s.route.plan(0, 35)
        u, v = plan["path"][1], plan["path"][2]
        self.s.bus.publish("road.blocked", "test", {"roads": [[u, v], [v, u]]})
        new = self.s.route.plan(0, 35)
        self.assertNotIn((u, v), list(zip(new["path"], new["path"][1:])))

    def test_emergency_is_faster(self):
        self.assertLess(self.s.route.plan(0, 35, emergency=True)["eta_min"], self.s.route.plan(0, 35)["eta_min"])


class TestAgent3FleetCoordination(unittest.TestCase):
    def test_trips_get_served(self):
        s = TransportSystem(seed=3).run(120)
        k = s.decision.kpis()
        self.assertGreater(k["trips_completed"], 50)
        self.assertGreater(k["service_rate_pct"], 90)
        for r in s.world.requests.values():
            if r.status == "COMPLETED":
                self.assertLessEqual(r.created_tick, r.pickup_tick)
                self.assertLessEqual(r.pickup_tick, r.done_tick)

    def test_reroute_on_blocked_road(self):
        s = TransportSystem(seed=3, accident_scale=0).run(30)
        while not any(len(v.route) >= 3 for v in s.world.vehicles.values()):
            s.step()
        moving = next(v for v in s.world.vehicles.values() if len(v.route) >= 3)
        path = [moving.node] + moving.route
        blocked = (path[1], path[2])          # a road the vehicle has not reached yet
        s.bus.publish("road.blocked", "test", {"roads": [list(blocked), [blocked[1], blocked[0]]]})
        new_path = [moving.node] + moving.route
        self.assertNotIn(blocked, list(zip(new_path, new_path[1:])))
        self.assertEqual(new_path[-1], path[-1])  # still going to the same destination


class TestAgent4SafetyMonitoring(unittest.TestCase):
    def test_detects_accident_and_closes_road(self):
        s = TransportSystem(seed=4, accident_scale=0).run(10)
        inc = s.world.create_incident((14, 15), severity=2)
        s.run(4)
        self.assertIsNotNone(inc.detected_tick)
        self.assertIn((14, 15), s.route.closed)
        self.assertIn((15, 14), s.route.closed)
        self.assertEqual(s.safety.false_alarms, 0)


class TestAgent5PredictiveAnalytics(unittest.TestCase):
    def test_holt_learns_a_trend(self):
        f = HoltForecaster(alpha=0.5, beta=0.3)
        for t in range(40):
            f.update(2 * t + 5)
        self.assertAlmostEqual(f.forecast(1), 2 * 40 + 5, delta=1.0)

    def test_publishes_forecast(self):
        s = TransportSystem(seed=5).run(60)
        self.assertEqual(len(s.predictive.forecast), len(s.world.city.nodes))
        self.assertGreater(s.bus.topic_counts["demand.forecast"], 5)


class TestAgent6EmergencyManagement(unittest.TestCase):
    def test_full_incident_lifecycle(self):
        s = TransportSystem(seed=6, accident_scale=0).run(5)
        inc = s.world.create_incident((20, 21), severity=1)
        s.run(40)
        self.assertIsNotNone(inc.unit_id)
        self.assertIsNotNone(inc.arrival_tick)
        self.assertIsNotNone(inc.cleared_tick)
        self.assertNotIn((20, 21), s.route.closed)
        self.assertFalse(s.world.city.roads[(20, 21)].incident)


class TestAgent7EnergyManagement(unittest.TestCase):
    def test_low_battery_ev_gets_charged(self):
        s = TransportSystem(seed=7)
        ev = next(v for v in s.world.vehicles.values() if v.is_ev)
        ev.battery_pct = 10.0
        s.run(1)
        self.assertIn(ev.state, ("TO_CHARGE", "WAITING_CHARGE", "CHARGING"))
        s.run(80)
        self.assertGreaterEqual(ev.battery_pct, 25)

    def test_feasibility_check(self):
        s = TransportSystem(seed=7)
        ev = next(v for v in s.world.vehicles.values() if v.is_ev)
        ev.battery_pct = 15.0
        self.assertFalse(s.energy.can_serve(vehicle=ev, km=20))
        ev.battery_pct = 90.0
        self.assertTrue(s.energy.can_serve(vehicle=ev, km=20))


class TestAgent8DecisionMaking(unittest.TestCase):
    def test_priority_arbitration(self):
        s = TransportSystem(seed=8)
        d = s.decision
        vid = next(iter(s.world.vehicles))
        self.assertTrue(d.claim(vid, "FleetCoordination", "REBALANCE", 1))
        self.assertFalse(d.claim(vid, "EnergyManagement", "CHARGE", 1))   # equal priority -> denied
        self.assertTrue(d.claim(vid, "EnergyManagement", "CHARGE", 3))    # higher -> override
        self.assertEqual(d.claims[vid]["owner"], "EnergyManagement")

    def test_never_interrupts_passenger(self):
        s = TransportSystem(seed=8)
        v = next(iter(s.world.vehicles.values()))
        s.decision.claim(v.vid, "FleetCoordination", "TRIP#1", 2)
        v.state = "TO_DROPOFF"
        self.assertFalse(s.decision.claim(v.vid, "EnergyManagement", "CHARGE", 3))


class TestWholeSystem(unittest.TestCase):
    def test_long_run_is_stable(self):
        s = TransportSystem(seed=42).run(600)
        k = s.decision.kpis()
        self.assertGreater(k["trips_completed"], 300)
        self.assertGreaterEqual(min(v.battery_pct for v in s.world.vehicles.values() if v.is_ev), 0)
        for agent in s.agents:
            self.assertTrue(agent.metrics, f"{agent.name} produced no metrics")


if __name__ == "__main__":
    unittest.main()
