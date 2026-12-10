"""
City road network model.

The city is a grid of intersections (nodes) connected by two-way roads.
Every direction of a road is a separate directed edge so congestion can be
different in each direction (like real morning traffic into the city centre).

Travel time uses the standard BPR (Bureau of Public Roads) volume-delay
function used in transport engineering:

        t = t_free_flow * (1 + 0.15 * (volume / capacity) ** 4)
"""
import math
import random

# Multipliers applied to travel time in different weather conditions
WEATHER_FACTORS = {"CLEAR": 1.0, "RAIN": 1.25, "FOG": 1.4}


class Road:
    """A directed road segment from intersection u to intersection v."""

    __slots__ = ("u", "v", "length_km", "speed_limit_kmh", "capacity", "kind",
                 "volume", "incident")

    def __init__(self, u, v, length_km, speed_limit_kmh, capacity, kind):
        self.u = u
        self.v = v
        self.length_km = length_km
        self.speed_limit_kmh = speed_limit_kmh
        self.capacity = capacity          # vehicles on the segment at saturation
        self.kind = kind                  # "ARTERIAL" or "LOCAL"
        self.volume = 0.0                 # current number of vehicles
        self.incident = False             # physical accident on this road

    @property
    def key(self):
        return (self.u, self.v)

    def free_flow_minutes(self):
        return self.length_km / self.speed_limit_kmh * 60.0

    def congestion_ratio(self):
        return self.volume / self.capacity

    def travel_time_minutes(self, weather="CLEAR"):
        t = self.free_flow_minutes() * (1.0 + 0.15 * self.congestion_ratio() ** 4)
        t *= WEATHER_FACTORS.get(weather, 1.0)
        if self.incident:
            t *= 6.0  # an accident turns the road into a crawl
        return t

    def current_speed_kmh(self, weather="CLEAR"):
        return self.length_km / (self.travel_time_minutes(weather) / 60.0)


class CityNetwork:
    """Grid road network. Node id = row * cols + col."""

    def __init__(self, rows=6, cols=6, seed=7):
        if rows < 4 or cols < 4:
            raise ValueError("The city grid must be at least 4 x 4")
        self.rows, self.cols = rows, cols
        rng = random.Random(seed)
        self.nodes = {}
        for r in range(rows):
            for c in range(cols):
                self.nodes[r * cols + c] = (float(c), float(r))

        self.roads = {}
        self.adj = {n: [] for n in self.nodes}
        arterial_rows = {0, rows // 2, rows - 1}
        arterial_cols = {0, cols // 2, cols - 1}
        for r in range(rows):
            for c in range(cols):
                u = r * cols + c
                for dr, dc in ((0, 1), (1, 0)):
                    rr, cc = r + dr, c + dc
                    if rr >= rows or cc >= cols:
                        continue
                    v = rr * cols + cc
                    arterial = (dr == 0 and r in arterial_rows) or (dc == 0 and c in arterial_cols)
                    # length >= straight-line distance keeps the A* heuristic admissible
                    length = round(rng.uniform(1.0, 1.35), 2)
                    if arterial:
                        speed, cap, kind = 60, 40, "ARTERIAL"
                    else:
                        speed, cap, kind = 40, 22, "LOCAL"
                    for a, b in ((u, v), (v, u)):
                        self.roads[(a, b)] = Road(a, b, length, speed, cap, kind)
                        self.adj[a].append(b)
        self.max_speed_kmh = max(r.speed_limit_kmh for r in self.roads.values())

    # ---------------------------------------------------------------- helpers
    def road(self, u, v):
        return self.roads[(u, v)]

    def neighbors(self, u):
        return self.adj[u]

    def node_id(self, row, col):
        return row * self.cols + col

    def row_col(self, node):
        return divmod(node, self.cols)

    def label(self, node):
        r, c = self.row_col(node)
        return f"R{r}C{c}"

    def distance(self, a, b):
        (x1, y1), (x2, y2) = self.nodes[a], self.nodes[b]
        return math.hypot(x1 - x2, y1 - y2)

    def manhattan(self, a, b):
        (x1, y1), (x2, y2) = self.nodes[a], self.nodes[b]
        return abs(x1 - x2) + abs(y1 - y2)

    def undirected_roads(self):
        return [k for k in self.roads if k[0] < k[1]]
