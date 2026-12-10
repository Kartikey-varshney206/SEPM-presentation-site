"""
TransportSystem - wires the 8 agents, the message bus and the world together
and runs the simulation loop.

Order of agents in one tick (1 minute):
    World.advance_environment()      traffic, weather, passengers, accidents
    1 TrafficIntelligence            sense & analyse traffic
    2 RoutePlanning                  refresh live road costs
    4 SafetyMonitoring               detect accidents, close roads
    6 EmergencyManagement            dispatch ambulances
    5 PredictiveAnalytics            forecast demand
    7 EnergyManagement               charging decisions
    3 FleetCoordination              assign trips, rebalance
    8 DecisionMaking                 policy + KPIs
    World.move_vehicles()            everything drives for one minute
"""
from agents.agent1_traffic_intelligence import TrafficIntelligenceAgent
from agents.agent2_route_planning import RoutePlanningAgent
from agents.agent3_fleet_coordination import FleetCoordinationAgent
from agents.agent4_safety_monitoring import SafetyMonitoringAgent
from agents.agent5_predictive_analytics import PredictiveAnalyticsAgent
from agents.agent6_emergency_management import EmergencyManagementAgent
from agents.agent7_energy_management import EnergyManagementAgent
from agents.agent8_decision_making import DecisionMakingAgent

from .message_bus import MessageBus
from .world import World


class TransportSystem:
    def __init__(self, seed=42, **world_kwargs):
        self.seed = seed
        self.bus = MessageBus()
        self.world = World(seed=seed, **world_kwargs)
        b, w = self.bus, self.world
        self.decision = DecisionMakingAgent(b, w)
        self.traffic = TrafficIntelligenceAgent(b, w)
        self.route = RoutePlanningAgent(b, w)
        self.safety = SafetyMonitoringAgent(b, w)
        self.emergency = EmergencyManagementAgent(b, w)
        self.predictive = PredictiveAnalyticsAgent(b, w)
        self.energy = EnergyManagementAgent(b, w)
        self.fleet = FleetCoordinationAgent(b, w)
        self.agents = [self.traffic, self.route, self.safety, self.emergency,
                       self.predictive, self.energy, self.fleet, self.decision]
        # Agents numbered as in the project brief
        self.agents_by_number = [self.traffic, self.route, self.fleet, self.safety,
                                 self.predictive, self.emergency, self.energy, self.decision]

    def _flush_world_events(self, start):
        events = self.world.events[start:]
        for ev in events:
            payload = {k: v for k, v in ev.items() if k != "type"}
            self.bus.publish(ev["type"], "World", payload)
        return len(self.world.events)

    def step(self):
        w = self.world
        w.advance_environment()
        self.bus.tick = w.tick
        seen = self._flush_world_events(0)
        for agent in self.agents:
            agent.step()
        w.move_vehicles()
        self._flush_world_events(seen)

    def run(self, ticks, on_tick=None):
        for _ in range(ticks):
            self.step()
            if on_tick:
                on_tick(self)
        return self

    # ------------------------------------------------------------ outputs
    def snapshot(self):
        """JSON-friendly state of the whole system (used by the dashboard)."""
        w, city = self.world, self.world.city
        roads = [{"u": u, "v": v,
                  "ratio": round(self.traffic.smoothed.get((u, v), r.congestion_ratio()), 3),
                  "closed": (u, v) in self.route.closed,
                  "incident": r.incident,
                  "kind": r.kind}
                 for (u, v), r in city.roads.items()]
        vehicles = []
        for v in w.vehicles.values():
            x, y = w.position(v)
            vehicles.append({"id": v.vid, "kind": v.kind, "state": v.state, "x": x, "y": y,
                             "battery": round(v.battery_pct, 1) if v.is_ev else None,
                             "trips": v.trips_completed})
        units = []
        for u in w.units.values():
            x, y = w.position(u, 0.55 if u.state == "EN_ROUTE" else 1.0)
            units.append({"id": u.uid, "state": u.state, "x": x, "y": y, "missions": u.missions})
        stations = [{"id": s.sid, "x": city.nodes[s.node][0], "y": city.nodes[s.node][1],
                     "charging": len(s.charging), "queue": len(s.queue), "ports": s.ports}
                    for s in w.stations.values()]
        incidents = [{"id": i.iid, "x": (city.nodes[i.road[0]][0] + city.nodes[i.road[1]][0]) / 2,
                      "y": (city.nodes[i.road[0]][1] + city.nodes[i.road[1]][1]) / 2,
                      "severity": i.severity, "detected": i.detected_tick is not None,
                      "unit": i.unit_id}
                     for i in w.incidents.values() if i.active]
        waiting = {}
        for r in w.requests.values():
            if r.status == "WAITING":
                waiting[r.origin] = waiting.get(r.origin, 0) + 1
        return {
            "tick": w.tick, "clock": w.clock, "weather": w.weather,
            "grid": {"rows": city.rows, "cols": city.cols},
            "nodes": [{"id": n, "x": x, "y": y, "label": city.label(n),
                       "preempted": n in self.traffic.preempted} for n, (x, y) in city.nodes.items()],
            "landmarks": [{"x": city.nodes[n][0], "y": city.nodes[n][1], "name": name}
                          for n, (name, _) in w.landmarks.items()],
            "hospitals": [{"x": city.nodes[u.base_node][0], "y": city.nodes[u.base_node][1], "name": u.base_name}
                          for u in w.units.values()],
            "roads": roads, "vehicles": vehicles, "units": units, "stations": stations,
            "incidents": incidents,
            "waiting": [{"x": city.nodes[n][0], "y": city.nodes[n][1], "count": c} for n, c in waiting.items()],
            "forecast": [{"x": city.nodes[n][0], "y": city.nodes[n][1], "value": f}
                         for n, f in self.predictive.forecast.items()],
            "kpis": self.decision.kpis(),
            "agents": [a.status() for a in self.agents_by_number],
            "messages": self.bus.recent(16, exclude_topics=("traffic.update", "safety.update", "energy.update")),
            "decisions": list(self.decision.decisions)[-10:],
            "timeline": self.decision.history[-180:],
        }

    def report(self):
        return {
            "seed": self.seed,
            "simulated_minutes": self.world.tick,
            "end_clock": self.world.clock,
            "kpis": self.decision.kpis(),
            "agents": {a.name: a.metrics for a in self.agents_by_number},
            "bus": {"messages_published": sum(self.bus.topic_counts.values()),
                    "messages_by_topic": dict(self.bus.topic_counts),
                    "service_calls": dict(self.bus.service_calls)},
            "decision_log": list(self.decision.decisions),
            "incidents": [{"id": i.iid, "road": [self.world.city.label(n) for n in i.road], "severity": i.severity,
                           "occurred": i.tick, "detected": i.detected_tick, "dispatched": i.dispatch_tick,
                           "arrived": i.arrival_tick, "cleared": i.cleared_tick, "unit": i.unit_id}
                          for i in self.world.incidents.values()],
        }
