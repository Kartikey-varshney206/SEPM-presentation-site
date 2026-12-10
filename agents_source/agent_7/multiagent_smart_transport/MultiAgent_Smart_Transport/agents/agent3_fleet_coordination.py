"""
AGENT 3 - Fleet Coordination Agent
Responsibility: Coordinates multiple vehicles.

What it does:
  * Matches waiting passengers to free vehicles. All (passenger, vehicle) pairs
    are scored by pickup ETA (from the Route Planning agent) minus a bonus for
    how long the passenger has waited; the best pairs are assigned greedily
    (a fast approximation of the optimal assignment problem).
  * Before assigning an EV it asks the Energy agent whether the battery is
    enough for the whole trip, and asks the Decision-Making agent for
    permission to use the vehicle (conflict resolution).
  * Drives each trip: pickup -> drop-off.
  * Re-routes every affected vehicle when a road is closed by an accident.
  * Moves idle vehicles toward zones where the Predictive Analytics agent
    expects demand (fleet rebalancing).

Listens to: vehicle.arrived, road.blocked, demand.forecast, policy.update,
            decision.preempted
Publishes : fleet.assigned, trip.pickup, trip.completed, fleet.rebalanced

Run alone :  python -m agents.agent3_fleet_coordination
"""
from core.base_agent import BaseAgent


class FleetCoordinationAgent(BaseAgent):
    name = "FleetCoordination"
    role = "Coordinates multiple vehicles"

    MAX_PICKUP_ETA = 20.0
    WAIT_BONUS = 0.3
    MAX_REBALANCE_PER_TICK = 2

    def setup(self):
        self.forecast = {}
        self.rebalance_enabled = True
        self.assigned = self.completed = self.rebalanced = self.reroutes = 0
        self.denied = 0
        self.bus.subscribe("vehicle.arrived", self._on_arrival)
        self.bus.subscribe("road.blocked", self._on_road_blocked)
        self.bus.subscribe("demand.forecast", self._on_forecast)
        self.bus.subscribe("policy.update", self._on_policy)
        self.bus.subscribe("decision.preempted", self._on_preempted)

    # ------------------------------------------------------------- loop
    def step(self):
        self._assign_trips()
        if self.rebalance_enabled:
            self._rebalance()
        w = self.world
        states = {}
        for v in w.vehicles.values():
            states[v.state] = states.get(v.state, 0) + 1
        busy = sum(states.get(s, 0) for s in ("TO_PICKUP", "TO_DROPOFF"))
        self.metrics.update({
            "trips_assigned": self.assigned,
            "trips_completed": self.completed,
            "passengers_waiting": sum(1 for r in w.requests.values() if r.status == "WAITING"),
            "fleet_utilization_pct": round(100 * busy / len(w.vehicles), 1),
            "idle_vehicles": states.get("IDLE", 0) + states.get("REPOSITIONING", 0),
            "rebalancing_moves": self.rebalanced,
            "reroutes_after_accidents": self.reroutes,
            "assignments_refused(energy/claim)": self.denied,
        })

    def _assign_trips(self):
        w = self.world
        waiting = [r for r in w.requests.values() if r.status == "WAITING"]
        free = [v for v in w.vehicles.values() if v.state in ("IDLE", "REPOSITIONING")]
        if not waiting or not free:
            return
        candidates = []
        for req in waiting:
            waited = w.tick - req.created_tick
            for v in free:
                if w.city.manhattan(v.node, req.origin) > 8:
                    continue
                route, plan = self.route_for(v, req.origin)
                if route is None or plan["eta_min"] > self.MAX_PICKUP_ETA:
                    continue
                candidates.append((plan["eta_min"] - self.WAIT_BONUS * waited, req.rid, v.vid, route, plan))
        candidates.sort(key=lambda c: c[0])
        used_r, used_v = set(), set()
        for _, rid, vid, route, plan in candidates:
            if rid in used_r or vid in used_v:
                continue
            req, v = w.requests[rid], w.vehicles[vid]
            trip = self.bus.request("route.plan", origin=req.origin, dest=req.dest)
            total_km = plan["distance_km"] + trip["distance_km"]
            if not self.bus.request("energy.can_serve", vehicle=v, km=total_km):
                self.denied += 1
                continue
            if not self.bus.request("decision.claim", vid=vid, owner=self.name, task=f"TRIP#{rid}", priority=2):
                self.denied += 1
                continue
            used_r.add(rid)
            used_v.add(vid)
            v.route, v.state, v.request_id = route, "TO_PICKUP", rid
            req.status, req.vehicle_id, req.assigned_tick = "ASSIGNED", vid, w.tick
            self.assigned += 1
            self.publish("fleet.assigned", request_id=rid, vehicle=vid, pickup_eta=round(plan["eta_min"], 1))
            self.note(f"Trip #{rid} {w.city.label(req.origin)}->{w.city.label(req.dest)} assigned to {vid} "
                      f"(pickup ETA {plan['eta_min']:.1f} min)")
            if not v.route:          # vehicle is already at the pickup point
                self._pickup(v, req)

    def _rebalance(self):
        w = self.world
        if not self.forecast:
            return
        idle = [v for v in w.vehicles.values() if v.state == "IDLE"]
        if len(idle) < 3:
            return
        moved = 0
        ranked = sorted(self.forecast.items(), key=lambda kv: kv[1], reverse=True)
        for zone, expected in ranked:
            if moved >= self.MAX_REBALANCE_PER_TICK or expected < 0.4:
                break
            nearby = sum(1 for v in w.vehicles.values()
                         if v.state in ("IDLE", "REPOSITIONING") and w.city.manhattan(v.node, zone) <= 1
                         or (v.state == "REPOSITIONING" and v.route and v.route[-1] == zone))
            if nearby >= 1:
                continue
            candidates = [v for v in idle if w.city.manhattan(v.node, zone) >= 2]
            if not candidates:
                continue
            v = min(candidates, key=lambda c: w.city.manhattan(c.node, zone))
            if not self.bus.request("decision.claim", vid=v.vid, owner=self.name, task="REBALANCE", priority=1):
                continue
            route, plan = self.route_for(v, zone)
            if not route:
                self.bus.request("decision.release", vid=v.vid, owner=self.name)
                continue
            v.route, v.state = route, "REPOSITIONING"
            idle.remove(v)
            moved += 1
            self.rebalanced += 1
            self.publish("fleet.rebalanced", vehicle=v.vid, zone=w.city.label(zone), expected=round(expected, 2))
            self.note(f"{v.vid} repositioned to {w.city.label(zone)} (forecast {expected:.2f} trips / 5 min)")

    # ----------------------------------------------------------- events
    def _pickup(self, v, req):
        w = self.world
        req.status, req.pickup_tick = "ONBOARD", w.tick
        route, plan = self.route_for(v, req.dest)
        v.route, v.state = route or [], "TO_DROPOFF"
        self.publish("trip.pickup", request_id=req.rid, vehicle=v.vid, wait_min=w.tick - req.created_tick)

    def _on_arrival(self, msg):
        v = self.world.vehicles[msg.payload["vid"]]
        w = self.world
        if v.state == "TO_PICKUP":
            self._pickup(v, w.requests[v.request_id])
        elif v.state == "TO_DROPOFF":
            req = w.requests[v.request_id]
            req.status, req.done_tick = "COMPLETED", w.tick
            v.trips_completed += 1
            v.state, v.request_id = "IDLE", None
            self.completed += 1
            self.bus.request("decision.release", vid=v.vid, owner=self.name)
            self.publish("trip.completed", request_id=req.rid, vehicle=v.vid,
                         total_min=w.tick - req.created_tick)
        elif v.state == "REPOSITIONING":
            v.state = "IDLE"
            self.bus.request("decision.release", vid=v.vid, owner=self.name)

    def _on_road_blocked(self, msg):
        blocked = {tuple(r) for r in msg.payload["roads"]}
        for v in self.world.vehicles.values():
            if not v.route:
                continue
            path = [v.node] + v.route
            edges = set(zip(path, path[1:]))
            if v.edge_progress > 0:
                edges.discard((v.node, v.route[0]))   # already on that road
            if edges & blocked:
                route, _ = self.route_for(v, v.route[-1])
                if route is not None:
                    v.route = route
                    v.reroutes += 1
                    self.reroutes += 1
                    self.note(f"{v.vid} re-routed around closed road")

    def _on_forecast(self, msg):
        self.forecast = {int(z): f for z, f in msg.payload["zones"].items()}

    def _on_policy(self, msg):
        if "rebalance" in msg.payload:
            self.rebalance_enabled = msg.payload["rebalance"]

    def _on_preempted(self, msg):
        if msg.payload.get("previous_owner") != self.name:
            return
        v = self.world.vehicles[msg.payload["vid"]]
        if v.request_id is not None and v.state != "TO_DROPOFF":
            req = self.world.requests[v.request_id]
            req.status, req.vehicle_id = "WAITING", None
            v.request_id = None
            self.note(f"{v.vid} taken by {msg.payload['new_owner']} - trip #{req.rid} back to queue")


def demo():
    from core.simulation import TransportSystem
    system = TransportSystem(seed=3)
    system.run(90)
    system.fleet.print_report(last_logs=15)
    print("\n  Vehicle summary:")
    for v in system.world.vehicles.values():
        extra = f"battery {v.battery_pct:5.1f}%" if v.is_ev else f"fuel {v.fuel_l:5.2f} L"
        print(f"    {v.vid:<7} {v.state:<14} trips={v.trips_completed:<3} km={v.odometer_km:6.1f}  {extra}")


if __name__ == "__main__":
    demo()
