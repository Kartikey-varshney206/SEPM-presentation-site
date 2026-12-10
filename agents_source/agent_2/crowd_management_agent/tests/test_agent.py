import tempfile
import unittest
from pathlib import Path

from crowd_engine import CrowdManagementAgent, fruin_los
from vision_counter import analyze_crowd_image, classify_crowd, ensure_sample_frames


class TestCrowdManagementAgent(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.agent = CrowdManagementAgent(db_path=Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_fruin_los_boundaries(self):
        self.assertEqual(fruin_los(0.2)[0], "A")
        self.assertEqual(fruin_los(0.6)[0], "C")
        self.assertEqual(fruin_los(1.5)[0], "E")
        self.assertEqual(fruin_los(2.4)[0], "F")

    def test_verified_intervention_reduces_peak_density(self):
        self.agent.apply_scenario("stadium_rush")
        initial_peak = self.agent.snapshot()["peak_density"]
        action = self.agent.verify_and_pick_action()
        self.assertIsNotNone(action)
        self.assertLess(action["projected_peak"], action["baseline_peak"])
        self.assertGreater(initial_peak, 1.0)

    def test_autopilot_step_logs_to_sqlite(self):
        self.agent.apply_scenario("train_delay")
        self.agent.step(dt_min=1.0)
        logs = self.agent.recent_logs(10)
        self.assertTrue(len(logs) >= 2)
        self.assertTrue(any(l["kind"] == "VERIFIED_ACTION" for l in logs))

    def test_ml_15m_forecast_present_for_all_zones(self):
        snap = self.agent.snapshot()
        self.assertEqual(len(snap["zones"]), 6)
        for z in snap["zones"]:
            self.assertGreater(z["forecast_15m_density"], 0.0)
            self.assertIn(z["forecast_15m_los"], ("A", "B", "C", "D", "E", "F"))

    def test_opencv_vision_detects_crowd_and_heatmap(self):
        samples = ensure_sample_frames()
        rush = analyze_crowd_image(samples["rush"].read_bytes(), is_synthetic_sample=True)
        calm = analyze_crowd_image(samples["calm"].read_bytes(), is_synthetic_sample=True)
        empty = analyze_crowd_image(samples["empty"].read_bytes(), is_synthetic_sample=True)
        self.assertGreater(rush["detected_in_frame"], calm["detected_in_frame"])
        self.assertGreater(rush["red_pct"], calm["red_pct"])
        self.assertGreater(calm["blue_pct"], rush["blue_pct"])
        self.assertEqual(empty["crowd_level"], "FLAGGED")
        self.assertTrue(empty["flagged"])
        self.assertTrue(rush["annotated_image_data_url"].startswith("data:image/jpeg;base64,"))
        zoomed_out = classify_crowd(284, [], red_pct=28.0, blue_pct=72.0)
        self.assertEqual(zoomed_out["crowd_level"], "DECENTLY_CROWDED")


if __name__ == "__main__":
    unittest.main()
