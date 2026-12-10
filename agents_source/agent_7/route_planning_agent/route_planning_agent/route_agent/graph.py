"""Road network model: nodes (places) and weighted, bidirectional edges (roads)."""
import json
import math
import difflib
from dataclasses import dataclass

ROAD_FACTOR = 1.25  # road length ~ 1.25 x straight-line distance


def haversine(a, b):
    """Straight-line distance in km between (lat, lon) pairs."""
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    d = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371.0 * 2 * math.asin(math.sqrt(d))


@dataclass
class Edge:
    to: str
    dist: float           # km
    speed: float          # free-flow km/h
    traffic: float = 1.0  # >= 1.0, multiplies travel time
    toll: bool = False
    closed: bool = False

    def minutes(self):
        return self.dist / (self.speed / self.traffic) * 60.0


class Graph:
    def __init__(self):
        self.nodes = {}  # name -> (lat, lon)
        self.adj = {}    # name -> {neighbor: Edge}

    def add_node(self, name, lat, lon):
        self.nodes[name] = (lat, lon)
        self.adj.setdefault(name, {})

    def add_edge(self, a, b, speed=40.0, traffic=1.0, toll=False, dist=None):
        if dist is None:
            dist = haversine(self.nodes[a], self.nodes[b]) * ROAD_FACTOR
        self.adj[a][b] = Edge(b, dist, speed, traffic, toll)
        self.adj[b][a] = Edge(a, dist, speed, traffic, toll)

    @classmethod
    def from_json(cls, path):
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        g = cls()
        for n in data["nodes"]:
            g.add_node(n["name"], n["lat"], n["lon"])
        for e in data["edges"]:
            g.add_edge(e["a"], e["b"], e.get("speed", 40), e.get("traffic", 1.0), e.get("toll", False), e.get("dist"))
        return g

    def find_node(self, text):
        """Fuzzy match free text to a node name (case-insensitive)."""
        text = text.strip().strip(".,").lower()
        names = {n.lower(): n for n in self.nodes}
        if text in names:
            return names[text]
        hit = difflib.get_close_matches(text, list(names), n=1, cutoff=0.6)
        if hit:
            return names[hit[0]]
        for low, orig in names.items():
            if text and (text in low or low in text):
                return orig
        return None

    def _both(self, a, b):
        return self.adj[a][b], self.adj[b][a]

    def set_traffic(self, a, b, factor):
        for e in self._both(a, b):
            e.traffic = max(1.0, float(factor))

    def set_closed(self, a, b, closed=True):
        for e in self._both(a, b):
            e.closed = closed

    def max_speed(self):
        return max(e.speed for nb in self.adj.values() for e in nb.values())
