"""Emergency Response Agent - dispatches the nearest suitable unit and requests a green corridor."""
import math
from dataclasses import dataclass


@dataclass
class Unit:
    uid: str
    kind: str                 # ambulance | fire | police
    location: tuple           # (x, y) in km
    available: bool = True


class EmergencyResponseAgent:
    NEEDS = {"medical": ["ambulance"], "fire": ["fire", "ambulance"], "crime": ["police"],
             "road_accident": ["ambulance", "police"]}

    def __init__(self, avg_speed_kmh=60):
        self.units, self.speed, self.log = [], avg_speed_kmh, []

    def add_unit(self, u: Unit):
        self.units.append(u)

    def dispatch(self, incident_type, location, severity=1):
        assigned = []
        for kind in self.NEEDS[incident_type]:
            pool = [u for u in self.units if u.kind == kind and u.available]
            if not pool:
                assigned.append({"kind": kind, "unit": None, "note": "NO UNIT AVAILABLE - request mutual aid"})
                continue
            u = min(pool, key=lambda x: math.dist(x.location, location))
            u.available = False
            dist = math.dist(u.location, location)
            eta = dist / (self.speed * (1.3 if severity >= 3 else 1.0)) * 60
            assigned.append({"kind": kind, "unit": u.uid, "distance_km": round(dist, 2), "eta_min": round(eta, 1),
                             "green_corridor": severity >= 2})
        self.log.append((incident_type, location, assigned))
        return assigned

    def release(self, uid):
        for u in self.units:
            if u.uid == uid:
                u.available = True


if __name__ == "__main__":
    e = EmergencyResponseAgent()
    e.add_unit(Unit("AMB-1", "ambulance", (1, 1)))
    e.add_unit(Unit("AMB-2", "ambulance", (8, 2)))
    e.add_unit(Unit("POL-1", "police", (3, 4)))
    for d in e.dispatch("road_accident", (2, 2), severity=3):
        print(d)
    print("Second incident:", e.dispatch("medical", (7, 3)))
