"""Tools (plain Python functions) used by the sub-agents.

All the real calculation lives here, in deterministic code. The agents decide WHAT to
call; these functions do the maths (great-circle distance, wind-adjusted time and fuel,
Dijkstra shortest path). The Gemini SDK builds each tool's schema from the function name,
type hints and docstring, so keep the docstrings clear.
"""
import heapq
import math

from data import AIRPORTS, EDGES, AIRCRAFT, FUEL_PRICE_USD_PER_KG, KT_TO_KMH

OBJECTIVES = ("distance", "time", "fuel", "cost")


# ---------------- internal helpers ----------------
def _haversine_km(a: str, b: str) -> float:
    la1, lo1 = math.radians(AIRPORTS[a]["lat"]), math.radians(AIRPORTS[a]["lon"])
    la2, lo2 = math.radians(AIRPORTS[b]["lat"]), math.radians(AIRPORTS[b]["lon"])
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def _leg(a: str, b: str):
    """Return info about the airway segment a->b, or None if no such segment exists."""
    if (a, b) in EDGES:
        e, hw = EDGES[(a, b)], EDGES[(a, b)]["headwind_kt"]
    elif (b, a) in EDGES:
        e, hw = EDGES[(b, a)], -EDGES[(b, a)]["headwind_kt"]
    else:
        return None
    return {
        "from": a, "to": b,
        "distance_km": round(_haversine_km(a, b), 1),
        "headwind_kt": hw,
        "weather": e["weather"],
        "closed": e["closed"],
        "reason": e.get("reason"),
    }


def _leg_metrics(leg: dict, aircraft: str) -> dict:
    ac = AIRCRAFT[aircraft]
    ground_speed = max(ac["cruise_kmh"] - leg["headwind_kt"] * KT_TO_KMH, 100.0)
    flight_h = leg["distance_km"] / ground_speed
    time_h = flight_h + ac["overhead_time_h"]
    fuel_kg = ac["burn_kg_per_h"] * flight_h + ac["overhead_fuel_kg"]
    cost_usd = fuel_kg * FUEL_PRICE_USD_PER_KG + ac["landing_fee_usd"]
    return {"distance": leg["distance_km"], "time": time_h, "fuel": fuel_kg, "cost": cost_usd}


def _neighbors(node: str, avoid_closed: bool):
    for other in AIRPORTS:
        if other == node:
            continue
        leg = _leg(node, other)
        if leg and not (avoid_closed and leg["closed"]):
            yield other, leg


def _validate(codes: list, aircraft: str = "A320"):
    bad = [c for c in codes if c not in AIRPORTS]
    if bad:
        return f"Unknown airport code(s): {bad}. Use list_airports to see valid codes."
    if aircraft not in AIRCRAFT:
        return f"Unknown aircraft '{aircraft}'. Choose from {list(AIRCRAFT)}."
    return None


def _summarise(route: list, aircraft: str) -> dict:
    legs, totals = [], {"distance": 0.0, "time": 0.0, "fuel": 0.0, "cost": 0.0}
    for a, b in zip(route, route[1:]):
        leg = _leg(a, b)
        if leg is None:
            return {"error": f"No airway segment between {a} and {b}."}
        m = _leg_metrics(leg, aircraft)
        for k in totals:
            totals[k] += m[k]
        legs.append({**leg, "time_h": round(m["time"], 2), "fuel_kg": round(m["fuel"])})
    return {
        "route": route,
        "aircraft": aircraft,
        "total_distance_km": round(totals["distance"]),
        "total_time_h": round(totals["time"], 2),
        "total_fuel_kg": round(totals["fuel"]),
        "total_cost_usd": round(totals["cost"]),
        "closed_legs": [f'{l["from"]}->{l["to"]}' for l in legs if l["closed"]],
        "legs": legs,
    }


# ---------------- RouteSearchAgent tools ----------------
def list_airports() -> dict:
    """List all airport codes the system knows, with city names."""
    return {code: a["name"] for code, a in AIRPORTS.items()}


def find_candidate_routes(origin: str, destination: str, max_stops: int = 2, avoid_closed: bool = True) -> dict:
    """Find alternative routes from origin to destination with at most max_stops intermediate
    airports. Returns up to 6 routes sorted by total distance."""
    origin, destination = origin.upper(), destination.upper()
    err = _validate([origin, destination])
    if err:
        return {"error": err}
    found = []

    def dfs(path):
        node = path[-1]
        if node == destination:
            found.append(list(path))
            return
        if len(path) - 1 > max_stops:  # intermediate stops used so far
            return
        for nxt, _ in _neighbors(node, avoid_closed):
            if nxt not in path:
                path.append(nxt)
                dfs(path)
                path.pop()

    dfs([origin])
    routes = []
    for r in found:
        s = _summarise(r, "A320")
        routes.append({"route": r, "distance_km": s["total_distance_km"]})
    routes.sort(key=lambda x: x["distance_km"])
    if not routes:
        return {"error": "No route found with those constraints."}
    return {"routes": routes[:6]}


# ---------------- WeatherAgent tools ----------------
def get_route_weather(route: list[str]) -> dict:
    """Get weather and headwind (positive = headwind, negative = tailwind, in knots) for each
    leg of a route given as a list of airport codes, e.g. ["BLR", "HYD", "DEL"]."""
    route = [c.upper() for c in route]
    err = _validate(route)
    if err:
        return {"error": err}
    legs = []
    for a, b in zip(route, route[1:]):
        leg = _leg(a, b)
        if leg is None:
            return {"error": f"No airway segment between {a} and {b}."}
        legs.append({"leg": f"{a}->{b}", "headwind_kt": leg["headwind_kt"], "weather": leg["weather"]})
    worst = max(legs, key=lambda l: l["headwind_kt"])
    return {"legs": legs, "strongest_headwind_leg": worst["leg"], "strongest_headwind_kt": worst["headwind_kt"]}


# ---------------- AirspaceAgent tools ----------------
def check_airspace(route: list[str]) -> dict:
    """Check whether any leg of a route (list of airport codes) is closed or restricted."""
    route = [c.upper() for c in route]
    err = _validate(route)
    if err:
        return {"error": err}
    blocked = []
    for a, b in zip(route, route[1:]):
        leg = _leg(a, b)
        if leg is None:
            blocked.append({"leg": f"{a}->{b}", "reason": "No airway segment exists"})
        elif leg["closed"]:
            blocked.append({"leg": f"{a}->{b}", "reason": leg["reason"]})
    return {"status": "blocked" if blocked else "clear", "blocked_legs": blocked}


# ---------------- FuelCostAgent tools ----------------
def estimate_route_metrics(route: list[str], aircraft: str = "A320") -> dict:
    """Estimate total distance, flight time, fuel burn and cost for a given route (list of
    airport codes) and aircraft type (A320, B737 or A350). Accounts for headwinds and stops."""
    route = [c.upper() for c in route]
    aircraft = aircraft.upper()
    err = _validate(route, aircraft)
    if err:
        return {"error": err}
    return _summarise(route, aircraft)


# ---------------- OptimizerAgent tools ----------------
def optimize_route(origin: str, destination: str, objective: str = "fuel",
                   aircraft: str = "A320", avoid_closed: bool = True) -> dict:
    """Find the best route from origin to destination by Dijkstra's algorithm.
    objective is one of: distance, time, fuel, cost. Closed airways are avoided by default."""
    origin, destination, aircraft = origin.upper(), destination.upper(), aircraft.upper()
    objective = objective.lower()
    err = _validate([origin, destination], aircraft)
    if err:
        return {"error": err}
    if objective not in OBJECTIVES:
        return {"error": f"Unknown objective '{objective}'. Choose from {list(OBJECTIVES)}."}

    best = {origin: 0.0}
    prev = {}
    heap = [(0.0, origin)]
    while heap:
        d, node = heapq.heappop(heap)
        if node == destination:
            break
        if d > best.get(node, math.inf):
            continue
        for nxt, leg in _neighbors(node, avoid_closed):
            nd = d + _leg_metrics(leg, aircraft)[objective]
            if nd < best.get(nxt, math.inf):
                best[nxt] = nd
                prev[nxt] = node
                heapq.heappush(heap, (nd, nxt))

    if destination not in best:
        return {"error": "No route available between those airports with the current restrictions."}
    route, node = [destination], destination
    while node != origin:
        node = prev[node]
        route.append(node)
    route.reverse()
    result = _summarise(route, aircraft)
    result["objective"] = objective
    return result
