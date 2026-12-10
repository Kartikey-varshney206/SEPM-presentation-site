"""Multi-Agent Smart City Transportation (LLM, Multi-Agent Framework).
A coordinator collects reports from traffic, parking and bus agents and issues city-wide decisions.
An LLM can replace the rule-based coordinator in the full project."""

class TrafficAgent:
    name = "traffic"
    def report(self, step):
        congestion = [0.2, 0.5, 0.9, 0.4][step % 4]
        return {"congestion": congestion}

class ParkingAgent:
    name = "parking"
    def report(self, step):
        return {"free_ratio": [0.4, 0.1, 0.0, 0.3][step % 4]}

class BusAgent:
    name = "bus"
    def report(self, step):
        return {"waiting_pax": [30, 120, 200, 60][step % 4]}

class CoordinatorAgent:
    def __init__(self, agents):
        self.agents = agents

    def decide(self, reports):
        actions = []
        if reports["traffic"]["congestion"] > 0.8:
            actions.append("Extend green time on congested corridor")
        if reports["parking"]["free_ratio"] < 0.05:
            actions.append("Divert drivers to park-and-ride")
        if reports["bus"]["waiting_pax"] > 150:
            actions.append("Dispatch extra buses on the busy route")
        return actions or ["No action needed"]

    def run(self, steps=4):
        for step in range(steps):
            reports = {a.name: a.report(step) for a in self.agents}
            print(f"Step {step}: " + "; ".join(self.decide(reports)))

if __name__ == "__main__":
    CoordinatorAgent([TrafficAgent(), ParkingAgent(), BusAgent()]).run()
