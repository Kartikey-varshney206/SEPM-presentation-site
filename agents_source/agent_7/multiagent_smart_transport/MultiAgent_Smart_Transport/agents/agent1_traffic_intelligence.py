"""
AGENT 1 - Traffic Intelligence Agent
Responsibility: Analyzes traffic conditions.

What it does every minute:
  1. Reads loop-detector / speed-camera data for every road (noisy sensors).
  2. Smooths the readings with an Exponential Moving Average (EMA) to remove noise.
  3. Classifies each road: FREE / MODERATE / HEAVY / JAMMED.
  4. Computes a city-wide Congestion Index (capacity weighted, 0-100).
  5. Finds the top congestion hotspots.
  6. Computes adaptive traffic-signal green times for every junction
     (green split proportional to approaching traffic, Webster-style).
  7. Gives ambulances a "green corridor" (signal pre-emption) on request.

Publishes : traffic.update
Services  : traffic.snapshot, traffic.preempt_signals

Run alone :  python -m agents.agent1_traffic_intelligence
"""
from core.base_agent import BaseAgent


class TrafficIntelligenceAgent(BaseAgent):
    name = "TrafficIntelligence"
    role = "Analyzes traffic conditions"

    ALPHA = 0.4          # EMA smoothing factor
    CYCLE_S = 90         # signal cycle length (seconds)
    LOST_TIME_S = 10     # amber + all-red time per cycle
    MIN_GREEN_S = 15

    def setup(self):
        self.smoothed = {}          # road -> smoothed volume/capacity ratio
        self.speed = {}             # road -> smoothed speed km/h
        self.congestion_index = 0.0
        self.hotspots = []
        self.signal_plans = {}
        self.preempted = {}         # node -> tick until which it is pre-empted
        self._last_level = None
        self.bus.register_service("traffic.snapshot", self.snapshot)
        self.bus.register_service("traffic.preempt_signals", self.preempt_signals)

    @staticmethod
    def classify(ratio):
        if ratio < 0.5:
            return "FREE"
        if ratio < 0.8:
            return "MODERATE"
        if ratio < 1.0:
            return "HEAVY"
        return "JAMMED"

    # --------------------------------------------------------------- loop
    def step(self):
        readings = self.world.read_sensors()                      # perceive
        a = self.ALPHA
        for key, r in readings.items():                           # reason
            ratio = r["volume"] / r["capacity"]
            self.smoothed[key] = a * ratio + (1 - a) * self.smoothed.get(key, ratio)
            self.speed[key] = a * r["speed_kmh"] + (1 - a) * self.speed.get(key, r["speed_kmh"])

        roads = self.world.city.roads
        total_cap = sum(r.capacity for r in roads.values())
        weighted = sum(self.smoothed[k] * roads[k].capacity for k in roads)
        self.congestion_index = min(100.0, 100.0 * weighted / total_cap)
        level = self.classify(self.congestion_index / 100.0)

        ranked = sorted(self.smoothed.items(), key=lambda kv: kv[1], reverse=True)
        self.hotspots = [(k, round(v, 2)) for k, v in ranked[:5] if v >= 0.85]

        self._update_signal_plans()                               # act

        if level != self._last_level:
            self.note(f"City traffic level changed to {level} (index {self.congestion_index:.1f})")
            self._last_level = level
        self.publish("traffic.update",                            # communicate
                     congestion_index=round(self.congestion_index, 1),
                     level=level,
                     hotspots=[[list(k), v] for k, v in self.hotspots])

        counts = {"FREE": 0, "MODERATE": 0, "HEAVY": 0, "JAMMED": 0}
        for v in self.smoothed.values():
            counts[self.classify(v)] += 1
        self.metrics.update({
            "congestion_index": round(self.congestion_index, 1),
            "traffic_level": level,
            "roads_free/moderate/heavy/jammed": "/".join(str(counts[c]) for c in counts),
            "hotspots": len(self.hotspots),
            "signals_preempted_now": len(self.preempted),
            "avg_speed_kmh": round(sum(self.speed.values()) / len(self.speed), 1),
        })

    def _update_signal_plans(self):
        city = self.world.city
        tick = self.world.tick
        self.preempted = {n: t for n, t in self.preempted.items() if t >= tick}
        green_total = self.CYCLE_S - self.LOST_TIME_S
        for node, (x, _) in city.nodes.items():
            ns = ew = 0.0
            for nb in city.neighbors(node):
                vol = self.smoothed.get((nb, node), 0.0) * city.roads[(nb, node)].capacity
                if city.nodes[nb][0] == x:
                    ns += vol
                else:
                    ew += vol
            if node in self.preempted:
                self.signal_plans[node] = {"mode": "EMERGENCY_GREEN", "ns": None, "ew": None}
                continue
            total = ns + ew or 1.0
            ns_green = round(green_total * ns / total)
            ns_green = max(self.MIN_GREEN_S, min(green_total - self.MIN_GREEN_S, ns_green))
            self.signal_plans[node] = {"mode": "ADAPTIVE", "ns": ns_green, "ew": green_total - ns_green}

    # ----------------------------------------------------------- services
    def snapshot(self):
        return {"ratios": dict(self.smoothed), "speeds": dict(self.speed),
                "congestion_index": self.congestion_index, "hotspots": list(self.hotspots)}

    def preempt_signals(self, nodes, duration):
        until = self.world.tick + int(duration)
        for n in nodes:
            self.preempted[n] = max(until, self.preempted.get(n, 0))
        self.note(f"Green corridor: {len(nodes)} junctions pre-empted for {int(duration)} min")
        return len(nodes)


def demo():
    from core.simulation import TransportSystem
    system = TransportSystem(seed=11)
    system.run(60)
    agent = system.traffic
    city = system.world.city
    agent.print_report()
    print("\n  Top congestion hotspots (road : volume/capacity):")
    for (u, v), ratio in agent.hotspots:
        print(f"    {city.label(u)} -> {city.label(v)} : {ratio:.2f}  [{agent.classify(ratio)}]")
    print("\n  Adaptive signal plans (green seconds) for a few junctions:")
    for node in list(city.nodes)[:6]:
        plan = agent.signal_plans[node]
        print(f"    {city.label(node)}: {plan}")


if __name__ == "__main__":
    demo()
