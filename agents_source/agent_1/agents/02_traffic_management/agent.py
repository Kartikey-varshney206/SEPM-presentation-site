"""Traffic Management Agent - adaptive 4-way traffic signal controller."""
from dataclasses import dataclass, field


@dataclass
class Approach:
    name: str
    queue: int = 0               # vehicles waiting
    emergency: bool = False      # emergency vehicle approaching


class TrafficManagementAgent:
    def __init__(self, min_green=10, max_green=60, cycle_budget=120, per_vehicle=2.0, yellow=3):
        self.min_green, self.max_green = min_green, max_green
        self.cycle_budget, self.per_vehicle, self.yellow = cycle_budget, per_vehicle, yellow

    def plan_cycle(self, approaches):
        """Return ordered list of (approach_name, green_seconds)."""
        # Emergency override: give green to emergency approaches first
        emergency = [a for a in approaches if a.emergency]
        if emergency:
            return [(a.name, self.max_green) for a in emergency]
        total = sum(a.queue for a in approaches) or 1
        plan = []
        for a in sorted(approaches, key=lambda x: -x.queue):
            share = self.cycle_budget * a.queue / total
            green = max(self.min_green, min(self.max_green, max(share, a.queue * self.per_vehicle)))
            plan.append((a.name, round(green, 1)))
        return plan

    def signal_states(self, plan):
        timeline, t = [], 0
        for name, green in plan:
            timeline.append((t, name, "GREEN", green))
            t += green
            timeline.append((t, name, "YELLOW", self.yellow))
            t += self.yellow
        return timeline


if __name__ == "__main__":
    agent = TrafficManagementAgent()
    approaches = [Approach("North", 22), Approach("South", 15), Approach("East", 5), Approach("West", 9)]
    plan = agent.plan_cycle(approaches)
    print("Normal plan:", plan)
    for row in agent.signal_states(plan):
        print(row)
    approaches[2].emergency = True
    print("Emergency plan:", agent.plan_cycle(approaches))
