"""Multi-stop planning (a small Travelling-Salesman problem)."""
import itertools
from .algorithms import search, Route


def _leg_matrix(graph, points, mode, avoid_tolls, avoid_nodes):
    m = {}
    for a in points:
        for b in points:
            if a != b:
                m[(a, b)] = search(graph, a, b, mode, avoid_tolls, avoid_nodes)
    return m


def _order_cost(order, m, mode):
    total = 0.0
    for a, b in zip(order, order[1:]):
        r = m[(a, b)]
        if r is None:
            return float("inf")
        total += r.cost(mode)
    return total


def _two_opt(order, m, mode, fixed_end):
    best, improved = order[:], True
    hi = len(best) - (1 if fixed_end else 0)
    while improved:
        improved = False
        for i in range(1, hi - 1):
            for j in range(i + 1, hi):
                cand = best[:i] + best[i:j + 1][::-1] + best[j + 1:]
                if _order_cost(cand, m, mode) < _order_cost(best, m, mode) - 1e-9:
                    best, improved = cand, True
    return best


def plan_multi(graph, start, stops, end=None, mode="time", avoid_tolls=False, avoid_nodes=()):
    """Visit every stop. If end is None, finish at the last stop in the best order.
    If end == start, it is a round trip. Exact for <=7 stops, else NN + 2-opt."""
    stops = [s for s in dict.fromkeys(stops) if s not in (start, end)]
    points = list(dict.fromkeys([start, *stops] + ([end] if end else [])))
    m = _leg_matrix(graph, points, mode, avoid_tolls, avoid_nodes)
    tail = [end] if end else []

    if len(stops) <= 7:
        best_order, best_cost = None, float("inf")
        for perm in itertools.permutations(stops):
            order = [start, *perm, *tail]
            c = _order_cost(order, m, mode)
            if c < best_cost:
                best_order, best_cost = order, c
    else:
        order, left = [start], set(stops)
        while left:
            nxt = min(left, key=lambda s: m[(order[-1], s)].cost(mode) if m[(order[-1], s)] else float("inf"))
            order.append(nxt)
            left.remove(nxt)
        order += tail
        best_order = _two_opt(order, m, mode, bool(tail))
        best_cost = _order_cost(best_order, m, mode)
    if best_order is None or best_cost == float("inf"):
        return None

    path, dist, mins, tolls, exp = [start], 0.0, 0.0, 0, 0
    for a, b in zip(best_order, best_order[1:]):
        r = m[(a, b)]
        path += r.path[1:]
        dist += r.distance_km; mins += r.minutes; tolls += r.tolls; exp += r.expanded
    route = Route(path, dist, mins, exp, tolls, "A* + TSP")
    return best_order, route
