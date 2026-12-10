"""
The simulated smart city ("the environment").

The World contains the physical reality: roads, traffic volumes, weather,
passengers requesting rides, accidents, fleet vehicles, ambulances and
charging stations. It does NOT make decisions - that is the job of the
agents. Agents perceive the world through sensors (read_sensors,
camera_confirm, demand_log) and act on it by changing vehicle routes/states.

One simulation tick = 1 minute of city time.
"""
import math
import random

from .city import CityNetwork
from .entities import ChargingStation, EmergencyUnit, Incident, TripRequest, Vehicle


def traffic_profile(minute_of_day):
    """Typical weekday traffic level (0..~1.1) with morning and evening peaks."""
    h = (minute_of_day / 60.0) % 24
    return (0.35
            + 0.55 * math.exp(-((h - 8.75) / 1.3) ** 2)
            + 0.60 * math.exp(-((h - 18.0) / 1.6) ** 2))


def poisson(rng, lam):
    """Knuth's Poisson sampler (no numpy needed)."""
    if lam <= 0:
        return 0
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


class World:
    def __init__(self, seed=42, rows=6, cols=6, n_vehicles=16, ev_share=0.6,
                 start_minute=7 * 60 + 30, demand_scale=1.0, accident_scale=1.0):
        self.rng = random.Random(seed)
        self.city = CityNetwork(rows, cols, seed)
        self.tick = 0
        self.start_minute = start_minute
        self.weather = "CLEAR"
        self.demand_scale = demand_scale
        self.accident_scale = accident_scale
        self.events = []
        self.demand_log = []

        c = self.city
        R, C = rows, cols
        # Points of interest -> they create more travel demand
        self.landmarks = {
            c.node_id(R // 2, C // 2): ("City Centre (CBD)", 4.0),
            c.node_id(R - 1, 0): ("Railway Station", 3.5),
            c.node_id(0, C - 1): ("IT Tech Park", 3.0),
            c.node_id(0, 0): ("University", 2.5),
            c.node_id(R - 1, C - 1): ("Airport Road", 2.0),
        }
        self.zone_weight = {n: 1.0 for n in c.nodes}
        for node, (_, weight) in self.landmarks.items():
            self.zone_weight[node] = weight
        self.road_bias = {k: self.rng.uniform(0.75, 1.2) for k in c.roads}

        # Fleet
        self.vehicles = {}
        n_ev = int(round(n_vehicles * ev_share))
        nodes = list(c.nodes)
        for i in range(n_vehicles):
            kind = "EV" if i < n_ev else "ICE"
            v = Vehicle(vid=f"{kind}-{i + 1:02d}", kind=kind, node=self.rng.choice(nodes))
            if kind == "EV":
                v.battery_pct = round(self.rng.uniform(18, 100), 1)
            self.vehicles[v.vid] = v

        # Emergency services
        self.units = {}
        for uid, (r, col), name in (("AMB-1", (1, 1), "City Hospital"),
                                    ("AMB-2", (R - 2, C - 2), "General Hospital")):
            node = c.node_id(r, col)
            self.units[uid] = EmergencyUnit(uid=uid, base_node=node, base_name=name, node=node)

        # EV charging stations
        self.stations = {}
        for sid, (r, col) in (("CS-A", (1, C - 2)), ("CS-B", (R - 2, 1)), ("CS-C", (R - 1, C // 2))):
            self.stations[sid] = ChargingStation(sid=sid, node=c.node_id(r, col))

        self.requests = {}
        self.incidents = {}
        self._next_request = 1
        self._next_incident = 1

        level = traffic_profile(self.minute_of_day)
        for key, road in c.roads.items():
            road.volume = road.capacity * level * self.road_bias[key]

    # ------------------------------------------------------------- clock
    @property
    def minute_of_day(self):
        return (self.start_minute + self.tick) % (24 * 60)

    @property
    def clock(self):
        m = self.minute_of_day
        return f"{m // 60:02d}:{m % 60:02d}"

    def emit(self, event_type, **data):
        self.events.append({"type": event_type, **data})

    # ------------------------------------------------------- environment
    def advance_environment(self):
        """Advance the city by one minute: weather, traffic, demand, accidents."""
        self.tick += 1
        self.events = []
        rng = self.rng

        # Weather changes now and then
        if rng.random() < 0.01:
            new = rng.choices(["CLEAR", "RAIN", "FOG"], weights=[0.55, 0.35, 0.10])[0]
            if new != self.weather:
                self.weather = new
                self.emit("weather.changed", weather=new)

        # Traffic volumes follow the daily profile; accidents push traffic onto nearby roads
        level = traffic_profile(self.minute_of_day)
        incident_nodes = set()
        for inc in self.incidents.values():
            if inc.active:
                incident_nodes.update(inc.road)
        for key, road in self.city.roads.items():
            target = road.capacity * level * self.road_bias[key]
            if road.incident:
                target *= 1.6
            elif key[0] in incident_nodes or key[1] in incident_nodes:
                target *= 1.25
            noise = rng.gauss(0, 0.05 * road.capacity)
            road.volume = max(0.0, 0.8 * road.volume + 0.2 * (target + noise))

        # Passenger trip requests (Poisson arrivals per zone)
        counts = {}
        base_rate = 0.034 * self.demand_scale
        nodes = list(self.city.nodes)
        for zone, weight in self.zone_weight.items():
            k = poisson(rng, base_rate * weight * level)
            if not k:
                continue
            counts[zone] = k
            for _ in range(k):
                choices = [n for n in nodes if self.city.manhattan(zone, n) >= 2]
                weights = [self.zone_weight[n] for n in choices]
                dest = rng.choices(choices, weights=weights)[0]
                req = TripRequest(rid=self._next_request, origin=zone, dest=dest, created_tick=self.tick)
                self.requests[req.rid] = req
                self._next_request += 1
        self.demand_log.append(counts)

        # Passengers give up after waiting 25 minutes
        for req in self.requests.values():
            if req.status == "WAITING" and self.tick - req.created_tick > 25:
                req.status = "CANCELLED"
                self.emit("trip.cancelled", request_id=req.rid)

        # Random accidents - more likely on congested roads and in bad weather
        active = sum(1 for i in self.incidents.values() if i.active)
        weather_risk = {"CLEAR": 1.0, "RAIN": 1.8, "FOG": 2.2}[self.weather]
        if active < 3:
            for key in self.city.undirected_roads():
                road = self.city.roads[key]
                if road.incident:
                    continue
                p = 0.00006 * self.accident_scale * (1 + 2 * road.congestion_ratio() ** 2) * weather_risk
                if rng.random() < p:
                    self.create_incident(key)
                    break

    def create_incident(self, key, severity=None):
        """Create an accident on a road (both directions become a crawl)."""
        u, v = min(key), max(key)
        severity = severity or self.rng.choice([1, 1, 2, 2, 3])
        inc = Incident(iid=self._next_incident, road=(u, v), tick=self.tick,
                       severity=severity, clearance_min=4 + 3 * severity)
        self._next_incident += 1
        self.incidents[inc.iid] = inc
        self.city.roads[(u, v)].incident = True
        self.city.roads[(v, u)].incident = True
        return inc

    def resolve_incident(self, iid):
        inc = self.incidents[iid]
        inc.cleared_tick = self.tick
        u, v = inc.road
        self.city.roads[(u, v)].incident = False
        self.city.roads[(v, u)].incident = False

    # ----------------------------------------------------------- sensors
    def read_sensors(self):
        """Inductive loop detectors + speed cameras on every road (noisy)."""
        out = {}
        for key, road in self.city.roads.items():
            speed = road.current_speed_kmh(self.weather)
            if road.incident:
                speed = self.rng.uniform(0.0, 6.0)
            out[key] = {
                "volume": max(0.0, road.volume * (1 + self.rng.gauss(0, 0.05))),
                "speed_kmh": max(0.0, speed * (1 + self.rng.gauss(0, 0.04))),
                "capacity": road.capacity,
            }
        return out

    def camera_confirm(self, key):
        """CCTV check of a road. Returns the incident id if there is an accident."""
        u, v = min(key), max(key)
        for inc in self.incidents.values():
            if inc.active and inc.road == (u, v):
                return inc.iid
        return None

    # ---------------------------------------------------------- movement
    def move_vehicles(self):
        for v in self.vehicles.values():
            if self._advance(v, factor=1.0):
                self.emit("vehicle.arrived", vid=v.vid, node=v.node, state=v.state)
        for u in self.units.values():
            factor = 0.55 if u.state == "EN_ROUTE" else 1.0   # sirens + green corridor
            if self._advance(u, factor=factor):
                self.emit("unit.arrived", uid=u.uid, node=u.node, state=u.state)

    def _advance(self, mover, factor):
        """Move along the route for one minute. Returns True if it just arrived."""
        if not mover.route:
            return False
        budget, moved_km = 1.0, 0.0
        while budget > 1e-9 and mover.route:
            road = self.city.road(mover.node, mover.route[0])
            remaining = road.travel_time_minutes(self.weather) * factor - mover.edge_progress
            if budget >= remaining:
                budget -= remaining
                mover.node = mover.route.pop(0)
                mover.edge_progress = 0.0
                moved_km += road.length_km
            else:
                mover.edge_progress += budget
                budget = 0.0
        mover.odometer_km += moved_km
        if isinstance(mover, Vehicle) and moved_km:
            if mover.is_ev:
                kwh = moved_km * mover.kwh_per_km
                mover.energy_kwh += kwh
                mover.battery_pct = max(0.0, mover.battery_pct - kwh / mover.battery_kwh * 100)
            else:
                mover.fuel_l += moved_km * mover.fuel_l_per_km
        return not mover.route

    def position(self, mover, factor=1.0):
        """Interpolated (x, y) position, used by the dashboard."""
        x, y = self.city.nodes[mover.node]
        if mover.route and mover.edge_progress > 0:
            road = self.city.road(mover.node, mover.route[0])
            frac = min(1.0, mover.edge_progress / max(1e-6, road.travel_time_minutes(self.weather) * factor))
            x2, y2 = self.city.nodes[mover.route[0]]
            x, y = x + (x2 - x) * frac, y + (y2 - y) * frac
        return x, y
