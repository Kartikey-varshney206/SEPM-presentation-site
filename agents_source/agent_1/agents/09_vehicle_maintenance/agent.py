"""Vehicle Maintenance Agent - predicts component failures from sensor trends."""
from dataclasses import dataclass


@dataclass
class Component:
    name: str
    unit: str
    warn: float      # warning threshold
    fail: float      # failure threshold
    higher_is_worse: bool = True


def linear_fit(xs, ys):
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs) or 1e-9
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    return slope, my - slope * mx


class VehicleMaintenanceAgent:
    COMPONENTS = {
        "brake_pad_wear": Component("Brake pads", "% worn", 70, 90),
        "engine_temp": Component("Engine temperature", "C", 105, 120),
        "battery_health": Component("Battery", "% health", 60, 40, higher_is_worse=False),
        "tire_tread": Component("Tire tread", "mm", 3.0, 1.6, higher_is_worse=False),
    }

    def predict(self, key, history):
        """history: list of (odometer_km, value). Returns status and km until failure."""
        c = self.COMPONENTS[key]
        xs, ys = zip(*history)
        slope, intercept = linear_fit(xs, ys)
        now = ys[-1]
        worse = now >= c.warn if c.higher_is_worse else now <= c.warn
        failed = now >= c.fail if c.higher_is_worse else now <= c.fail
        km_left = None
        moving_toward = slope > 0 if c.higher_is_worse else slope < 0
        if moving_toward and not failed:
            km_left = max((c.fail - now) / slope, 0)
        status = "FAILED" if failed else "SERVICE SOON" if worse or (km_left and km_left < 2000) else "OK"
        return {"component": c.name, "current": f"{now} {c.unit}", "status": status,
                "est_km_to_failure": None if km_left is None else round(km_left)}

    def schedule(self, readings):
        order = {"FAILED": 0, "SERVICE SOON": 1, "OK": 2}
        results = [self.predict(k, h) for k, h in readings.items()]
        return sorted(results, key=lambda r: order[r["status"]])


if __name__ == "__main__":
    agent = VehicleMaintenanceAgent()
    data = {
        "brake_pad_wear": [(20000, 40), (25000, 50), (30000, 62), (35000, 72)],
        "battery_health": [(20000, 95), (30000, 90), (40000, 86)],
        "tire_tread": [(20000, 6.0), (30000, 5.0), (40000, 4.1)],
        "engine_temp": [(20000, 90), (30000, 91), (40000, 90)],
    }
    for r in agent.schedule(data):
        print(r)
