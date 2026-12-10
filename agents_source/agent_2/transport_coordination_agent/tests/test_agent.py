import tempfile
import unittest
from pathlib import Path

from coord_engine import TransportCoordinationAgent


class TestTransportCoordinationAgent(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.agent = TransportCoordinationAgent(db_path=Path(self.tmp.name) / "coord_test.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_rail_delay_causes_missed_transfers_before_sync(self):
        snap = self.agent.apply_scenario("rail_delay_cascade")
        self.assertGreater(snap["metrics"]["missed_connections"], 0)
        self.assertLess(snap["metrics"]["sync_score"], 90)

    def test_optimize_rescues_missed_transfers_and_saves_wait(self):
        self.agent.apply_scenario("rail_delay_cascade")
        res = self.agent.optimize_step()
        self.assertEqual(res["after"]["missed_connections"], 0)
        self.assertGreater(res["after"]["sync_score"], res["before"]["sync_score"])
        self.assertGreater(res["saved_pax_min"], 0)

    def test_metro_fault_triggers_bus_bridge_or_phase_sync(self):
        self.agent.apply_scenario("metro_signal_fault")
        res = self.agent.optimize_step()
        self.assertTrue(len(res["actions"]) >= 1)
        self.assertEqual(res["after"]["missed_connections"], 0)

    def test_delay_injection_logged_to_sqlite(self):
        self.agent.inject_delay("TX-101", 4.0)
        logs = self.agent.recent_logs(5)
        self.assertTrue(any(l["kind"] == "DELAY" for l in logs))


if __name__ == "__main__":
    unittest.main()
