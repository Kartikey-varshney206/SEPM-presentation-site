"""
AGENT 8 - Decision-Making Agent (the coordinator / "brain")
Responsibility: Coordinates decisions among agents.

What it does:
  * Resource arbitration: every agent that wants to control a fleet vehicle
    must "claim" it first. Claims have priorities:
          3 = energy-critical (battery about to run out)
          2 = passenger trip
          1 = optional work (rebalancing, opportunistic charging)
    A higher priority claim can override a lower one, but a vehicle carrying a
    passenger is never taken away. Every decision is logged with its reason.
  * City-level policy: watches the outputs of the other agents and changes
    global policies, then broadcasts them (policy.update):
        - heavy congestion        -> routing avoids congested roads harder
        - demand surge forecast   -> fleet rebalancing switched on
        - too many idle vehicles  -> rebalancing kept on, etc.
  * KPI dashboard: computes system-wide performance indicators every minute.

Services  : decision.claim, decision.release
Listens to: traffic.update, demand.forecast, energy.update, safety.update, * (message counting)
Publishes : policy.update, decision.preempted

Run alone :  python -m agents.agent8_decision_making
"""
from collections import deque

from core.base_agent import BaseAgent


class DecisionMakingAgent(BaseAgent):
    name = "DecisionMaking"
    role = "Coordinates decisions among agents"

    def setup(self):
        self.claims = {}
        self.decisions = deque(maxlen=200)
        self.history = []
        self.context = {"congestion_index": 0.0, "forecast": 0.0, "avg_battery": 0.0,
                        "co2_avoided_kg": 0.0, "high_risk_roads": 0}
        self.policy = {"congestion_penalty": 1.0, "rebalance": True}
        self.granted = self.denied = self.overrides = 0
        self.messages_seen = 0
        self.bus.register_service("decision.claim", self.claim)
        self.bus.register_service("decision.release", self.release)
        self.bus.subscribe("traffic.update", lambda m: self.context.update(congestion_index=m.payload["congestion_index"]))
        self.bus.subscribe("demand.forecast", lambda m: self.context.update(forecast=m.payload["city_total"]))
        self.bus.subscribe("energy.update", lambda m: self.context.update(avg_battery=m.payload["avg_battery"],
                                                                           co2_avoided_kg=m.payload["co2_avoided_kg"]))
        self.bus.subscribe("safety.update", lambda m: self.context.update(high_risk_roads=len(m.payload["high_risk_roads"])))
        self.bus.subscribe("*", self._count)

    def _count(self, msg):
        self.messages_seen += 1

    def decide(self, text):
        self.decisions.append({"tick": self.world.tick, "clock": self.world.clock, "text": text})
        self.note(text)

    # ---------------------------------------------------------- services
    def claim(self, vid, owner, task, priority):
        v = self.world.vehicles[vid]
        cur = self.claims.get(vid)
        if cur is None or cur["owner"] == owner:
            self.claims[vid] = {"owner": owner, "task": task, "priority": priority}
            self.granted += 1
            return True
        if priority > cur["priority"] and v.state != "TO_DROPOFF":
            self.decide(f"CONFLICT on {vid}: {owner} ({task}, p{priority}) overrides "
                        f"{cur['owner']} ({cur['task']}, p{cur['priority']})")
            self.claims[vid] = {"owner": owner, "task": task, "priority": priority}
            self.overrides += 1
            self.granted += 1
            self.publish("decision.preempted", vid=vid, previous_owner=cur["owner"], new_owner=owner)
            return True
        self.denied += 1
        if len(self.decisions) == 0 or "denied" not in self.decisions[-1]["text"] or vid not in self.decisions[-1]["text"]:
            self.decide(f"CONFLICT on {vid}: {owner} ({task}, p{priority}) denied - "
                        f"{cur['owner']} holds it for {cur['task']}")
        return False

    def release(self, vid, owner):
        cur = self.claims.get(vid)
        if cur and cur["owner"] == owner:
            del self.claims[vid]
            return True
        return False

    # -------------------------------------------------------------- loop
    def step(self):
        w = self.world
        ctx = self.context

        # Hysteresis (different on/off thresholds) stops the policy from flip-flopping
        penalty = self.policy["congestion_penalty"]
        if ctx["congestion_index"] > 75:
            penalty = 2.5      # avoid congested roads more strongly
        elif ctx["congestion_index"] < 65:
            penalty = 1.0
        free = sum(1 for v in w.vehicles.values() if v.state in ("IDLE", "REPOSITIONING"))
        waiting = sum(1 for r in w.requests.values() if r.status == "WAITING")
        rebalance = self.policy["rebalance"]
        if rebalance and waiting >= free + 3:
            rebalance = False  # every free vehicle is needed for waiting passengers
        elif not rebalance and waiting == 0 and free >= 2:
            rebalance = True
        new_policy = {"congestion_penalty": penalty, "rebalance": rebalance}
        if new_policy != self.policy:
            reasons = []
            if penalty != self.policy["congestion_penalty"]:
                reasons.append(f"congestion index {ctx['congestion_index']:.0f} -> routing penalty {penalty}")
            if rebalance != self.policy["rebalance"]:
                reasons.append(f"{waiting} waiting vs {free} free vehicles -> rebalancing "
                               f"{'ON' if rebalance else 'OFF'}")
            self.policy = new_policy
            self.decide("POLICY: " + "; ".join(reasons))
            self.publish("policy.update", **new_policy)

        k = self.kpis()
        self.history.append({"tick": w.tick, "clock": w.clock, "congestion": k["congestion_index"],
                             "waiting": k["passengers_waiting"], "completed": k["trips_completed"],
                             "avg_wait": k["avg_wait_min"], "utilization": k["fleet_utilization_pct"],
                             "avg_battery": k["avg_ev_battery_pct"], "incidents": k["active_incidents"]})
        self.metrics.update({
            "claims_granted": self.granted,
            "claims_denied": self.denied,
            "priority_overrides": self.overrides,
            "active_claims": len(self.claims),
            "policy_routing_penalty": self.policy["congestion_penalty"],
            "policy_rebalancing": "ON" if self.policy["rebalance"] else "OFF",
            "messages_coordinated": self.messages_seen,
        })

    def kpis(self):
        w = self.world
        reqs = list(w.requests.values())
        picked = [r for r in reqs if r.pickup_tick is not None]
        done = [r for r in reqs if r.status == "COMPLETED"]
        cancelled = [r for r in reqs if r.status == "CANCELLED"]
        incidents = list(w.incidents.values())
        responded = [i for i in incidents if i.arrival_tick is not None and i.detected_tick is not None]
        busy = sum(1 for v in w.vehicles.values() if v.state in ("TO_PICKUP", "TO_DROPOFF"))
        closed = done + cancelled
        return {
            "clock": w.clock,
            "weather": w.weather,
            "congestion_index": round(self.context["congestion_index"], 1),
            "trip_requests": len(reqs),
            "trips_completed": len(done),
            "trips_cancelled": len(cancelled),
            "passengers_waiting": sum(1 for r in reqs if r.status == "WAITING"),
            "service_rate_pct": round(100 * len(done) / len(closed), 1) if closed else 100.0,
            "avg_wait_min": round(sum(r.pickup_tick - r.created_tick for r in picked) / len(picked), 1) if picked else 0.0,
            "avg_trip_min": round(sum(r.done_tick - r.pickup_tick for r in done) / len(done), 1) if done else 0.0,
            "fleet_utilization_pct": round(100 * busy / len(w.vehicles), 1),
            "incidents_total": len(incidents),
            "active_incidents": sum(1 for i in incidents if i.active),
            "avg_emergency_response_min": round(sum(i.arrival_tick - i.detected_tick for i in responded) / len(responded), 1)
            if responded else 0.0,
            "avg_ev_battery_pct": self.context["avg_battery"],
            "co2_avoided_kg": self.context["co2_avoided_kg"],
            "forecast_next_5min": self.context["forecast"],
        }


def demo():
    from core.simulation import TransportSystem
    system = TransportSystem(seed=9)
    system.run(30)
    agent = system.decision
    w = system.world

    print("\n  --- Conflict scenario 1: rebalancing vs low battery ---")
    ev = None
    while ev is None:
        ev = next((v for v in w.vehicles.values() if v.is_ev and v.state == "IDLE"), None)
        if ev is None:
            system.step()
    agent.release(ev.vid, agent.claims.get(ev.vid, {}).get("owner"))
    target = w.city.node_id(0, 0) if ev.node != w.city.node_id(0, 0) else w.city.node_id(5, 5)
    agent.claim(ev.vid, "FleetCoordination", "REBALANCE", 1)
    ev.route, _ = system.fleet.route_for(ev, target)
    ev.state, ev.battery_pct = "REPOSITIONING", 20.0
    print(f"  {ev.vid} is repositioning for the fleet but its battery is only 20%")
    system.energy.step()
    print(f"  -> {ev.vid} is now {ev.state} (owner: {agent.claims[ev.vid]['owner']})")

    print("\n  --- Conflict scenario 2: a passenger is on board ---")
    system.run(20)
    busy = next((v for v in w.vehicles.values() if v.state == "TO_DROPOFF"), None)
    if busy:
        ok = agent.claim(busy.vid, "EnergyManagement", "CHARGE", 3)
        print(f"  Energy agent asks for {busy.vid} (carrying a passenger) -> granted={ok}")

    system.run(70)
    agent.print_report()
    print("\n  Decision log (last 12):")
    for d in list(agent.decisions)[-12:]:
        print(f"    [{d['clock']}] {d['text']}")
    print("\n  System KPIs:")
    for k, v in agent.kpis().items():
        print(f"    {k:<28}: {v}")


if __name__ == "__main__":
    demo()
