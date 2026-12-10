import unittest

from main import constant_speed, load
from optimizer import plan
from vessel import Vessel


class PlanTests(unittest.TestCase):
    def setUp(self):
        self.v, self.legs = Vessel(), load("route.csv")

    def test_meets_eta_and_beats_constant_speed(self):
        speeds = plan(self.v, self.legs, 185)
        res = [self.v.sail(s, l) for s, l in zip(speeds, self.legs)]
        self.assertLessEqual(sum(h for h, _ in res), 185)
        self.assertLess(sum(f for _, f in res), constant_speed(self.v, self.legs, 185)[2])

    def test_impossible_eta_uses_max_speed(self):
        self.assertEqual(plan(self.v, self.legs, 10), [self.v.max_speed] * len(self.legs))


if __name__ == "__main__":
    unittest.main()
