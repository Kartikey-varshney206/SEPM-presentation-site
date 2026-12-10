import unittest

from risk import assess

CALM = {"wind_speed_10m": 10, "wind_gusts_10m": 15,
        "wave_height": 1, "visibility": 20000}


class RiskTest(unittest.TestCase):
    def test_levels(self):
        self.assertEqual(assess(CALM)[0], "LOW")
        self.assertEqual(assess({**CALM, "wave_height": 5})[0], "DANGER")
        self.assertEqual(assess({**CALM, "visibility": 2000})[0], "CAUTION")
        self.assertEqual(assess({})[0], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
