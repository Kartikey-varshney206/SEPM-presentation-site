"""
AGENT 2 - Route Planning Agent
Responsibility: Calculates optimal routes.

Algorithm: A* search on the road graph.
  * Edge cost  = predicted travel time (minutes) using live congestion from the
                 Traffic Intelligence agent + the BPR delay function + weather.
  * Heuristic  = straight-line distance / max speed (admissible, so A* is optimal).
  * Closed roads (accidents reported by the Safety agent) are avoided.
  * Emergency mode: ambulances with a green corridor are much less affected by
    congestion, so the cost function changes for them.

Services  : route.plan(origin, dest, emergency=False) -> {found, path, eta_min, distance_km}
Listens to: road.blocked, road.reopened, policy.update

Run alone :  python -m agents.agent2_route_planning
"""
import heapq
import math

from core.base_agent import BaseAgent
from core.city import WEATHER_FACTORS


class RoutePlanningAgent(BaseAgent):
    name = "RoutePlanning"
    role = "Calculates optimal routes"

    EMERGENCY_FACTOR = 0.55

    def setup(self):
        self.closed = set()
        self.ratios = {}
        self.congestion_penalty = 1.0     # tuned by the Decision-Making agent
        self.queries = 0
        self.nodes_expanded = 0
        self.failed = 0
        self.bus.register_service("route.plan", self.plan)
        self.bus.subscribe("road.blocked", self._on_blocked)
        self.bus.subscribe("road.reopened", self._on_reopened)
        self.bus.subscribe("policy.update", self._on_policy)

    # ----------------------------------------------------------- events
    def _on_blocked(self, msg):
        for road in msg.payload["roads"]:
            self.closed.add(tuple(road))
        self.note(f"Closed roads now avoided: {len(self.closed)} (incident #{msg.payload.get('incident_id')})")

    def _on_reopened(self, msg):
        for road in msg.payload["roads"]:
            self.closed.discard(tuple(road))
        self.note(f"Road reopened - incident #{msg.payload.get('incident_id')} cleared")

    def _on_policy(self, msg):
        penalty = msg.payload.get("congestion_penalty")
        if penalty is not None and penalty != self.congestion_penalty:
            self.congestion_penalty = penalty
            self.note(f"Policy: congestion penalty set to {penalty}")

    # ------------------------------------------------------------- loop
    def step(self):
        if self.bus.has_service("traffic.snapshot"):
            self.ratios = self.bus.request("traffic.snapshot")["ratios"]
        self.metrics.update({
            "route_queries_total": self.queries,
            "avg_nodes_expanded": round(self.nodes_expanded / max(1, self.queries), 1),
            "closed_roads": len(self.closed),
            "no_route_found": self.failed,
            "congestion_penalty": self.congestion_penalty,
        })

    # -------------------------------------------------------------- A*
    def edge_cost(self, key, emergency=False):
        if key in self.closed:
            return math.inf
        road = self.world.city.roads[key]
        ratio = self.ratios.get(key, road.congestion_ratio())
        if emergency:
            return road.free_flow_minutes() * self.EMERGENCY_FACTOR * (1 + 0.05 * ratio)
        weather = WEATHER_FACTORS.get(self.world.weather, 1.0)
        return road.free_flow_minutes() * (1 + 0.15 * ratio ** 4 * self.congestion_penalty) * weather

    def heuristic(self, node, dest, emergency=False):
        city = self.world.city
        minutes = city.distance(node, dest) / city.max_speed_kmh * 60.0
        return minutes * (self.EMERGENCY_FACTOR if emergency else 1.0)

    def plan(self, origin, dest, emergency=False):
        self.queries += 1
        city = self.world.city
        if origin == dest:
            return {"found": True, "path": [origin], "eta_min": 0.0, "distance_km": 0.0}
        g = {origin: 0.0}
        came = {}
        heap = [(self.heuristic(origin, dest, emergency), 0.0, origin)]
        closed_set = set()
        while heap:
            _, cost, node = heapq.heappop(heap)
            if node in closed_set:
                continue
            closed_set.add(node)
            self.nodes_expanded += 1
            if node == dest:
                path = [dest]
                while path[-1] != origin:
                    path.append(came[path[-1]])
                path.reverse()
                dist = sum(city.roads[(a, b)].length_km for a, b in zip(path, path[1:]))
                return {"found": True, "path": path, "eta_min": round(cost, 2), "distance_km": round(dist, 2)}
            for nb in city.neighbors(node):
                step_cost = self.edge_cost((node, nb), emergency)
                if math.isinf(step_cost):
                    continue
                new_g = cost + step_cost
                if new_g < g.get(nb, math.inf):
                    g[nb] = new_g
                    came[nb] = node
                    heapq.heappush(heap, (new_g + self.heuristic(nb, dest, emergency), new_g, nb))
        self.failed += 1
        return {"found": False, "path": [], "eta_min": math.inf, "distance_km": 0.0}


def demo():
    from core.simulation import TransportSystem
    system = TransportSystem(seed=5)
    system.run(30)
    agent = system.route
    city = system.world.city
    a, b = city.node_id(0, 0), city.node_id(5, 5)

    def show(title, plan):
        print(f"\n  {title}")
        print("    path :", " -> ".join(city.label(n) for n in plan["path"]))
        print(f"    ETA  : {plan['eta_min']:.1f} min   distance: {plan['distance_km']:.2f} km")

    show("Normal route University -> Airport Road", agent.plan(a, b))
    show("Ambulance route (emergency mode)", agent.plan(a, b, emergency=True))
    p = agent.plan(a, b)["path"]
    blocked = [(p[2], p[3]), (p[3], p[2])]
    system.bus.publish("road.blocked", "Demo", {"roads": blocked, "incident_id": 0})
    show(f"Re-planned after accident closes {city.label(p[2])}-{city.label(p[3])}", agent.plan(a, b))
    agent.step()
    agent.print_report()


if __name__ == "__main__":
    demo()
