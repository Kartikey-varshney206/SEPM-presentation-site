"""
AGENT 6 - Emergency Management Agent
Responsibility: Coordinates emergency response.

Workflow for every accident reported by the Safety Monitoring agent:
  1. Queue the incident by severity (major accidents first).
  2. Pick the ambulance with the lowest emergency-mode ETA (idle or returning).
  3. Get an emergency route from the Route Planning agent.
  4. Ask the Traffic Intelligence agent for a GREEN CORRIDOR (all signals on
     the route switched to green for the ambulance).
  5. Track arrival, on-scene clearance time and response time.
  6. When the scene is cleared: reopen the road (road.reopened) and send the
     ambulance back to its hospital.

Listens to: safety.incident_detected, unit.arrived
Publishes : emergency.dispatched, emergency.on_scene, road.reopened

Run alone :  python -m agents.agent6_emergency_management
"""
import math

from core.base_agent import BaseAgent


class EmergencyManagementAgent(BaseAgent):
    name = "EmergencyManagement"
    role = "Coordinates emergency response"

    def setup(self):
        self.pending = []
        self.response_times = []
        self.dispatches = 0
        self.cleared = 0
        self.bus.subscribe("safety.incident_detected", self._on_incident)
        self.bus.subscribe("unit.arrived", self._on_unit_arrived)

    def _on_incident(self, msg):
        self.pending.append(msg.payload["incident_id"])

    def step(self):
        w = self.world
        # 1) dispatch waiting incidents, most severe first
        self.pending.sort(key=lambda iid: (-w.incidents[iid].severity, w.incidents[iid].tick))
        for iid in list(self.pending):
            if self._dispatch(w.incidents[iid]):
                self.pending.remove(iid)

        # 2) clear scenes whose work is done
        for unit in w.units.values():
            if unit.state == "ON_SCENE" and w.tick >= unit.on_scene_until:
                inc = w.incidents[unit.incident_id]
                w.resolve_incident(inc.iid)
                self.cleared += 1
                u, v = inc.road
                self.publish("road.reopened", roads=[[u, v], [v, u]], incident_id=inc.iid)
                self.note(f"Incident #{inc.iid} cleared by {unit.uid}; road reopened, returning to {unit.base_name}")
                route, _ = self.route_for(unit, unit.base_node)
                unit.route, unit.state, unit.incident_id = route or [], "RETURNING", None
                if not unit.route:
                    unit.state = "IDLE"

        busy = sum(1 for u in w.units.values() if u.state in ("EN_ROUTE", "ON_SCENE"))
        self.metrics.update({
            "ambulance_dispatches": self.dispatches,
            "incidents_cleared": self.cleared,
            "incidents_waiting_for_unit": len(self.pending),
            "units_busy": f"{busy}/{len(w.units)}",
            "avg_response_time_min": round(sum(self.response_times) / len(self.response_times), 1)
            if self.response_times else "-",
            "worst_response_time_min": max(self.response_times) if self.response_times else "-",
        })

    def _dispatch(self, inc):
        w = self.world
        target = inc.road[0]
        best = None
        for unit in w.units.values():
            if unit.state not in ("IDLE", "RETURNING"):
                continue
            route, plan = self.route_for(unit, target, emergency=True)
            if route is None:
                continue
            if best is None or plan["eta_min"] < best[2]["eta_min"]:
                best = (unit, route, plan)
        if best is None:
            return False
        unit, route, plan = best
        unit.route, unit.state, unit.incident_id = route, "EN_ROUTE", inc.iid
        unit.missions += 1
        inc.unit_id, inc.dispatch_tick = unit.uid, w.tick
        self.dispatches += 1
        corridor = [unit.node] + route
        if self.bus.has_service("traffic.preempt_signals"):
            self.bus.request("traffic.preempt_signals", nodes=corridor, duration=math.ceil(plan["eta_min"]) + 2)
        self.publish("emergency.dispatched", incident_id=inc.iid, unit=unit.uid,
                     eta_min=round(plan["eta_min"], 1), corridor_junctions=len(corridor))
        self.note(f"{unit.uid} dispatched from {w.city.label(unit.node)} to incident #{inc.iid} "
                  f"(severity {inc.severity}), ETA {plan['eta_min']:.1f} min with green corridor")
        if not unit.route:
            self._arrive(unit)
        return True

    def _on_unit_arrived(self, msg):
        unit = self.world.units[msg.payload["uid"]]
        if unit.state == "EN_ROUTE":
            self._arrive(unit)
        elif unit.state == "RETURNING":
            unit.state = "IDLE"

    def _arrive(self, unit):
        w = self.world
        inc = w.incidents[unit.incident_id]
        inc.arrival_tick = w.tick
        response = w.tick - inc.detected_tick
        self.response_times.append(response)
        unit.state = "ON_SCENE"
        unit.on_scene_until = w.tick + inc.clearance_min
        self.publish("emergency.on_scene", incident_id=inc.iid, unit=unit.uid, response_min=response)
        self.note(f"{unit.uid} on scene of incident #{inc.iid} after {response} min; "
                  f"clearance takes {inc.clearance_min} min")


def demo():
    from core.simulation import TransportSystem
    system = TransportSystem(seed=4, accident_scale=0)
    w = system.world
    city = w.city
    system.run(5)
    for (r1, c1), (r2, c2), sev in (((3, 4), (3, 5), 3), ((4, 0), (5, 0), 1)):
        key = (city.node_id(r1, c1), city.node_id(r2, c2))
        w.create_incident(key, severity=sev)
        print(f"  >> accident (severity {sev}) created on {city.label(key[0])}-{city.label(key[1])}")
    system.run(40)
    system.emergency.print_report(last_logs=15)
    print("\n  Incident timeline (minute numbers):")
    for inc in w.incidents.values():
        print(f"    #{inc.iid} happened={inc.tick} detected={inc.detected_tick} dispatched={inc.dispatch_tick} "
              f"arrived={inc.arrival_tick} cleared={inc.cleared_tick} unit={inc.unit_id}")


if __name__ == "__main__":
    demo()
