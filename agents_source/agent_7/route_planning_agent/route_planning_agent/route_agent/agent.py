"""The agent: perceive (parse request) -> plan -> act (respond) -> adapt (re-plan on events)."""
import re
from pathlib import Path
from .graph import Graph
from .algorithms import search
from .planner import plan_multi

DEFAULT_MAP = Path(__file__).resolve().parent.parent / "data" / "city_graph.json"


class RoutePlanningAgent:
    def __init__(self, graph=None):
        self.graph = graph or Graph.from_json(DEFAULT_MAP)
        self.last_request = None

    # ---------- perception ----------
    def parse(self, text):
        t = text.strip()
        low = t.lower()
        req = {
            "mode": "distance" if re.search(r"shortest|least distance", low) else "time",
            "avoid_tolls": bool(re.search(r"avoid(ing)? tolls?|no tolls?|toll[- ]free", low)),
            "round_trip": bool(re.search(r"round ?trip|return|come back", low)),
            "avoid_nodes": [], "via": [],
        }
        m = re.search(r"avoid (?!tolls?)(.+?)(?:\s+(?:and|with|via|fastest|shortest)\b|$)", low)
        if m:
            req["avoid_nodes"] = [n for n in (self.graph.find_node(x) for x in re.split(r",| and ", m.group(1))) if n]
        m = re.search(r"(?:via|through|stops?(?: at)?)\s+(.+?)(?:\s+(?:avoid|fastest|shortest|round|return|and return|no tolls)\b|$)", low)
        if m:
            req["via"] = [n for n in (self.graph.find_node(x) for x in re.split(r",|\band\b", m.group(1))) if n]
        m = re.search(r"from (.+?) to (.+?)(?:\s+(?:via|through|stops?|avoid|fastest|shortest|round|return|no|toll)\b|[,.]|$)", low)
        if not m:
            raise ValueError("Try: 'fastest route from Majestic to Whitefield via Koramangala avoid tolls'")
        req["start"], req["end"] = self.graph.find_node(m.group(1)), self.graph.find_node(m.group(2))
        if not req["start"] or not req["end"]:
            raise ValueError("I couldn't recognise one of the places. Known: " + ", ".join(sorted(self.graph.nodes)))
        return req

    # ---------- planning ----------
    def plan(self, start, end, via=(), mode="time", avoid_tolls=False, avoid_nodes=(), round_trip=False):
        if via:
            res = plan_multi(self.graph, start, list(via), end=start if round_trip else end,
                             mode=mode, avoid_tolls=avoid_tolls, avoid_nodes=avoid_nodes)
            if res is None:
                return None, None
            order, route = res
            return route, order
        route = search(self.graph, start, end, mode, avoid_tolls, avoid_nodes)
        return route, ([start, end] if route else None)

    # ---------- action + explanation ----------
    def handle(self, text):
        low = text.strip().lower()
        ev = self._handle_event(low)
        if ev:
            return ev
        req = self.parse(text)
        self.last_request = req
        return self._respond(req)

    def _respond(self, req):
        route, order = self.plan(req["start"], req["end"], req["via"], req["mode"],
                                 req["avoid_tolls"], req["avoid_nodes"], req["round_trip"])
        if not route:
            return "No route found with those constraints (roads closed / tolls / avoided places)."
        goal = "fastest" if req["mode"] == "time" else "shortest"
        lines = [f"Optimal ({goal}) route:", "  " + " -> ".join(route.path),
                 f"Distance: {route.distance_km:.1f} km | ETA: {route.minutes:.0f} min | Toll roads: {route.tolls}"]
        if req["via"]:
            lines.append("Stop order chosen: " + " -> ".join(order))
        lines.append(f"[{route.algorithm}, {route.expanded} nodes expanded]")
        return "\n".join(lines)

    # ---------- adaptation ----------
    def _handle_event(self, low):
        m = re.match(r"(?:close|block) (?:road )?(.+?) (?:to|-|and) (.+)$", low)
        if m:
            a, b = self.graph.find_node(m.group(1)), self.graph.find_node(m.group(2))
            if a and b and b in self.graph.adj[a]:
                self.graph.set_closed(a, b)
                return f"Road {a} <-> {b} closed." + self._replan()
            return "That road doesn't exist on the map."
        m = re.match(r"traffic (?:on )?(.+?) (?:to|-|and) (.+?) (?:is |x|factor )?(\d+(?:\.\d+)?)$", low)
        if m:
            a, b = self.graph.find_node(m.group(1)), self.graph.find_node(m.group(2))
            if a and b and b in self.graph.adj[a]:
                self.graph.set_traffic(a, b, float(m.group(3)))
                return f"Traffic on {a} <-> {b} set to x{m.group(3)}." + self._replan()
            return "That road doesn't exist on the map."
        if low in ("reset", "clear traffic"):
            for a in self.graph.adj:
                for b, e in self.graph.adj[a].items():
                    e.closed, e.traffic = False, 1.0
            return "All closures and traffic cleared."
        return None

    def _replan(self):
        if not self.last_request:
            return ""
        return "\nRe-planning your last trip:\n" + self._respond(self.last_request)
