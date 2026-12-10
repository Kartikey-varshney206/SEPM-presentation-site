"""Fleet Management Agent - tracks vehicles, assigns jobs, reports fleet status."""
import math
from dataclasses import dataclass, field


def haversine_km(a, b):
    (la1, lo1), (la2, lo2) = map(lambda p: (math.radians(p[0]), math.radians(p[1])), (a, b))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


@dataclass
class Vehicle:
    vid: str
    location: tuple            # (lat, lon)
    fuel_pct: float = 100.0
    status: str = "idle"       # idle | busy | maintenance
    odometer_km: float = 0.0
    job: str = None


class FleetManagementAgent:
    def __init__(self):
        self.vehicles = {}

    def register(self, v: Vehicle):
        self.vehicles[v.vid] = v

    def update_position(self, vid, location, fuel_pct=None):
        v = self.vehicles[vid]
        v.odometer_km += haversine_km(v.location, location)
        v.location = location
        if fuel_pct is not None:
            v.fuel_pct = fuel_pct

    def assign_job(self, job_id, pickup, min_fuel=20):
        candidates = [v for v in self.vehicles.values() if v.status == "idle" and v.fuel_pct >= min_fuel]
        if not candidates:
            return None
        v = min(candidates, key=lambda x: haversine_km(x.location, pickup))
        v.status, v.job = "busy", job_id
        return v.vid, round(haversine_km(v.location, pickup), 2)

    def complete_job(self, vid):
        v = self.vehicles[vid]
        v.status, v.job = "idle", None

    def report(self):
        by = {}
        for v in self.vehicles.values():
            by[v.status] = by.get(v.status, 0) + 1
        low_fuel = [v.vid for v in self.vehicles.values() if v.fuel_pct < 20]
        return {"total": len(self.vehicles), "by_status": by, "low_fuel": low_fuel,
                "total_km": round(sum(v.odometer_km for v in self.vehicles.values()), 1)}


if __name__ == "__main__":
    f = FleetManagementAgent()
    f.register(Vehicle("TRK-1", (12.97, 77.59)))
    f.register(Vehicle("TRK-2", (13.08, 80.27), fuel_pct=15))
    f.register(Vehicle("TRK-3", (12.30, 76.65)))
    print("Assigned:", f.assign_job("JOB-100", (12.95, 77.60)))
    f.update_position("TRK-1", (13.00, 77.70))
    print("Report:", f.report())
