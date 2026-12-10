"""Shortest-path search: Dijkstra and A* over a configurable cost function."""
import heapq
from dataclasses import dataclass, field
from .graph import haversine


@dataclass
class Route:
    path: list
    distance_km: float
    minutes: float
    expanded: int = 0
    tolls: int = 0
    algorithm: str = ""

    def cost(self, mode):
        return self.distance_km if mode == "distance" else self.minutes


def edge_cost(edge, mode, avoid_tolls):
    if edge.closed or (avoid_tolls and edge.toll):
        return None  # impassable
    return edge.dist if mode == "distance" else edge.minutes()


def search(graph, start, goal, mode="time", avoid_tolls=False, avoid_nodes=(), use_astar=True):
    """Return the optimal Route or None. mode: 'time' | 'distance'."""
    avoid_nodes = set(avoid_nodes) - {start, goal}
    vmax = graph.max_speed()

    def h(n):
        if not use_astar:
            return 0.0
        d = haversine(graph.nodes[n], graph.nodes[goal])
        return d if mode == "distance" else d / vmax * 60.0  # admissible

    best = {start: 0.0}
    prev = {}
    pq = [(h(start), 0.0, start)]
    done, expanded = set(), 0
    while pq:
        _, g, u = heapq.heappop(pq)
        if u in done:
            continue
        done.add(u)
        expanded += 1
        if u == goal:
            break
        for v, e in graph.adj[u].items():
            if v in avoid_nodes:
                continue
            c = edge_cost(e, mode, avoid_tolls)
            if c is None:
                continue
            ng = g + c
            if ng < best.get(v, float("inf")):
                best[v], prev[v] = ng, u
                heapq.heappush(pq, (ng + h(v), ng, v))
    if goal not in done:
        return None
    path = [goal]
    while path[-1] != start:
        path.append(prev[path[-1]])
    path.reverse()
    dist = mins = 0.0
    tolls = 0
    for a, b in zip(path, path[1:]):
        e = graph.adj[a][b]
        dist += e.dist
        mins += e.minutes()
        tolls += e.toll
    return Route(path, dist, mins, expanded, tolls, "A*" if use_astar else "Dijkstra")
