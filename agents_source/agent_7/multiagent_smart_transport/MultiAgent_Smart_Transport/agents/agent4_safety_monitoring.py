"""
AGENT 4 - Safety Monitoring Agent
Responsibility: Monitors safety risks.

What it does:
  * Automatic Incident Detection (AID): learns the normal speed of every road
    (EMA) and flags a road when the measured speed collapses below 25% of
    normal for 2 consecutive minutes. A CCTV check then confirms the accident,
    which avoids false alarms.
  * On a confirmed accident it closes the road (road.blocked) and alerts the
    Emergency Management agent (safety.incident_detected).
  * Calculates a 0..1 risk score for every road from congestion, weather,
    speed anomalies and accident history.
  * Issues speed advisories in rain / fog.

Publishes : safety.incident_detected, road.blocked, safety.update, safety.advisory

Run alone :  python -m agents.agent4_safety_monitoring
"""
from core.base_agent import BaseAgent


class SafetyMonitoringAgent(BaseAgent):
    name = "SafetyMonitoring"
    role = "Monitors safety risks"

    ANOMALY_RATIO = 0.25
    CONFIRM_MINUTES = 2
    HIGH_RISK = 0.6
    WEATHER_RISK = {"CLEAR": 1.0, "RAIN": 1.6, "FOG": 2.0}
    ADVISORY = {"CLEAR": None, "RAIN": 40, "FOG": 30}

    def setup(self):
        self.normal_speed = {}
        self.anomaly = {}
        self.risk = {}
        self.known = set()
        self.history = {}
        self.false_alarms = 0
        self.detection_delays = []
        self.advisory = None

    def step(self):
        w = self.world
        readings = w.read_sensors()
        wr = self.WEATHER_RISK[w.weather]
        for key, r in readings.items():
            normal = self.normal_speed.get(key, r["speed_kmh"])
            is_anomaly = r["speed_kmh"] < self.ANOMALY_RATIO * normal
            if is_anomaly:
                self.anomaly[key] = self.anomaly.get(key, 0) + 1
            else:
                self.anomaly[key] = 0
                self.normal_speed[key] = 0.8 * normal + 0.2 * r["speed_kmh"]

            if self.anomaly[key] >= self.CONFIRM_MINUTES:
                self._investigate(key)

            congestion = r["volume"] / r["capacity"]
            undirected = (min(key), max(key))
            risk = (0.35 * min(1.5, congestion) ** 2
                    + 0.25 * (wr - 1.0)
                    + 0.30 * (1.0 if is_anomaly else 0.0)
                    + 0.10 * min(3, self.history.get(undirected, 0)))
            self.risk[key] = round(min(1.0, risk), 3)

        high = [k for k, v in self.risk.items() if v >= self.HIGH_RISK]
        self.publish("safety.update", high_risk_roads=[list(k) for k in high],
                     avg_risk=round(sum(self.risk.values()) / len(self.risk), 3))

        advisory = self.ADVISORY[w.weather]
        if advisory != self.advisory:
            self.advisory = advisory
            self.publish("safety.advisory", weather=w.weather, speed_limit_kmh=advisory)
            self.note(f"Weather {w.weather}: " + (f"speed advisory {advisory} km/h" if advisory else "advisory lifted"))

        active = [i for i in w.incidents.values() if i.active]
        self.metrics.update({
            "incidents_detected": len(self.known),
            "active_incidents": len(active),
            "avg_detection_delay_min": round(sum(self.detection_delays) / len(self.detection_delays), 1)
            if self.detection_delays else "-",
            "false_alarms_filtered_by_cctv": self.false_alarms,
            "high_risk_roads": len(high),
            "avg_road_risk": round(sum(self.risk.values()) / len(self.risk), 3),
            "speed_advisory_kmh": self.advisory or "none",
        })

    def _investigate(self, key):
        iid = self.world.camera_confirm(key)
        if iid is None:
            self.false_alarms += 1
            self.anomaly[key] = 0
            return
        if iid in self.known:
            return
        w = self.world
        inc = w.incidents[iid]
        self.known.add(iid)
        inc.detected_tick = w.tick
        self.detection_delays.append(w.tick - inc.tick)
        self.history[inc.road] = self.history.get(inc.road, 0) + 1
        u, v = inc.road
        self.note(f"ACCIDENT #{iid} confirmed on {w.city.label(u)}-{w.city.label(v)} "
                  f"(severity {inc.severity}, detected {w.tick - inc.tick} min after it happened)")
        self.publish("road.blocked", roads=[[u, v], [v, u]], incident_id=iid)
        self.publish("safety.incident_detected", incident_id=iid, road=[u, v], severity=inc.severity)


def demo():
    from core.simulation import TransportSystem
    system = TransportSystem(seed=8, accident_scale=0)
    system.run(10)
    city = system.world.city
    key = (city.node_id(2, 2), city.node_id(2, 3))
    print(f"\n  >> Simulating an accident on {city.label(key[0])}-{city.label(key[1])} at t={system.world.tick}")
    system.world.create_incident(key, severity=2)
    system.run(25)
    system.safety.print_report()
    print("\n  Highest-risk roads now:")
    for k, r in sorted(system.safety.risk.items(), key=lambda kv: -kv[1])[:5]:
        print(f"    {city.label(k[0])} -> {city.label(k[1])}: risk {r:.2f}")


if __name__ == "__main__":
    demo()
