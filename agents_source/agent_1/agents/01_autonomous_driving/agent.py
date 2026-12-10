"""Autonomous Driving Agent - sense -> plan -> act loop for a self-driving vehicle."""
from dataclasses import dataclass


@dataclass
class Perception:
    speed: float             # m/s
    obstacle_dist: float     # m to nearest obstacle ahead (inf if none)
    lane_offset: float       # m from lane centre (+ = right)
    light: str               # 'green' | 'yellow' | 'red' | 'none'
    light_dist: float = float("inf")
    speed_limit: float = 13.9  # m/s (~50 km/h)


@dataclass
class Control:
    throttle: float  # 0..1
    brake: float     # 0..1
    steer: float     # -1..1
    reason: str


class AutonomousDrivingAgent:
    def __init__(self, time_gap=2.0, kp_lane=0.4, max_decel=6.0):
        self.time_gap, self.kp_lane, self.max_decel = time_gap, kp_lane, max_decel

    def _stop_distance(self, v):
        return v * v / (2 * self.max_decel)

    def decide(self, p: Perception) -> Control:
        steer = max(-1.0, min(1.0, -self.kp_lane * p.lane_offset))
        safe_gap = p.speed * self.time_gap + 3
        # Emergency braking
        if p.obstacle_dist < self._stop_distance(p.speed) + 2:
            return Control(0, 1.0, steer, "emergency brake: obstacle")
        # Traffic light handling
        if p.light in ("red", "yellow") and p.light_dist < self._stop_distance(p.speed) * 2 + 5:
            return Control(0, min(1.0, 0.4 + p.speed / 20), steer, f"stopping for {p.light} light")
        # Car following
        if p.obstacle_dist < safe_gap:
            return Control(0, 0.3, steer, "following distance too short")
        # Cruise control
        if p.speed < p.speed_limit:
            return Control(min(1.0, (p.speed_limit - p.speed) / 5 + 0.1), 0, steer, "accelerating to limit")
        return Control(0, 0.05 if p.speed > p.speed_limit + 1 else 0, steer, "cruising")


if __name__ == "__main__":
    agent = AutonomousDrivingAgent()
    scenarios = [
        Perception(10, float("inf"), 0.5, "none"),
        Perception(14, 30, -0.2, "none"),
        Perception(12, float("inf"), 0.0, "red", 25),
        Perception(15, 8, 0.0, "none"),
    ]
    for s in scenarios:
        print(s, "->", agent.decide(s))
