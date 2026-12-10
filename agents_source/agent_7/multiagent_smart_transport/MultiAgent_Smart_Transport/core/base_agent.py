"""Base class shared by all 8 agents."""
from collections import deque


class BaseAgent:
    """
    Every agent follows the classic agent loop on each tick:

        perceive  ->  reason / decide  ->  act  ->  communicate

    Agents only know the MessageBus (to talk to other agents) and the World
    (their environment, observed through sensors).
    """

    name = "BaseAgent"
    role = ""

    def __init__(self, bus, world):
        self.bus = bus
        self.world = world
        self.log = deque(maxlen=300)
        self.metrics = {}
        self.setup()

    # Agents override these two
    def setup(self):
        pass

    def step(self):
        raise NotImplementedError

    # ---------------------------------------------------------- helpers
    def publish(self, topic, **payload):
        return self.bus.publish(topic, self.name, payload)

    def note(self, text):
        self.log.append(f"[{self.world.clock} t={self.world.tick:03d}] {text}")

    def route_for(self, mover, dest, emergency=False):
        """
        Ask the RoutePlanning agent for a route for a vehicle/ambulance.
        If the mover is half-way along a road it first finishes that road.
        Returns (route_list, plan_dict) or (None, plan_dict) if no route exists.
        """
        if mover.route and mover.edge_progress > 0:
            start, prefix = mover.route[0], [mover.route[0]]
        else:
            start, prefix = mover.node, []
            mover.edge_progress = 0.0
        plan = self.bus.request("route.plan", origin=start, dest=dest, emergency=emergency)
        if not plan["found"]:
            return None, plan
        return prefix + plan["path"][1:], plan

    def status(self):
        return {"name": self.name, "role": self.role, "metrics": dict(self.metrics),
                "log": list(self.log)[-6:]}

    def print_report(self, last_logs=12):
        print(f"\n=== {self.name} Agent - {self.role} ===")
        for k, v in self.metrics.items():
            print(f"  {k:<32}: {v}")
        if self.log:
            print("  Recent activity:")
            for line in list(self.log)[-last_logs:]:
                print("   ", line)
