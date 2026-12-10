"""Route Optimization Agent - shortest (distance) and fastest (time) routes via Dijkstra."""
import heapq


class RouteOptimizationAgent:
    def __init__(self):
        self.graph = {}  # node -> list of (neighbor, distance_km, speed_kmh, congestion 0..1)

    def add_road(self, a, b, distance_km, speed_kmh, congestion=0.0, bidirectional=True):
        self.graph.setdefault(a, []).append((b, distance_km, speed_kmh, congestion))
        if bidirectional:
            self.graph.setdefault(b, []).append((a, distance_km, speed_kmh, congestion))

    def update_congestion(self, a, b, congestion):
        for pair in ((a, b), (b, a)):
            self.graph[pair[0]] = [(n, d, s, congestion if n == pair[1] else c)
                                   for n, d, s, c in self.graph.get(pair[0], [])]

    @staticmethod
    def _time_h(d, s, c):
        return d / max(s * (1 - 0.9 * c), 1)  # congestion slows effective speed

    def route(self, start, goal, mode="fastest"):
        cost = (lambda d, s, c: d) if mode == "shortest" else self._time_h
        pq, best, prev = [(0, start)], {start: 0}, {}
        while pq:
            g, u = heapq.heappop(pq)
            if u == goal:
                break
            if g > best.get(u, float("inf")):
                continue
            for v, d, s, c in self.graph.get(u, []):
                ng = g + cost(d, s, c)
                if ng < best.get(v, float("inf")):
                    best[v], prev[v] = ng, u
                    heapq.heappush(pq, (ng, v))
        if goal not in best:
            return None
        path, n = [goal], goal
        while n != start:
            n = prev[n]
            path.append(n)
        path.reverse()
        dist = sum(next(d for v, d, *_ in self.graph[a] if v == b) for a, b in zip(path, path[1:]))
        eta = sum(self._time_h(*next((d, s, c) for v, d, s, c in self.graph[a] if v == b))
                  for a, b in zip(path, path[1:])) * 60
        return {"path": path, "distance_km": round(dist, 2), "eta_min": round(eta, 1)}


if __name__ == "__main__":
    a = RouteOptimizationAgent()
    a.add_road("A", "B", 5, 50)
    a.add_road("B", "D", 5, 50)
    a.add_road("A", "C", 8, 100)
    a.add_road("C", "D", 8, 100)
    print("Shortest:", a.route("A", "D", "shortest"))
    print("Fastest :", a.route("A", "D", "fastest"))
    a.update_congestion("C", "D", 0.9)
    print("Fastest after congestion:", a.route("A", "D", "fastest"))
