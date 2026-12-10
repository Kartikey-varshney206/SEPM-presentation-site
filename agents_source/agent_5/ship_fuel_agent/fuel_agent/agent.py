"""Fuel optimization agent: observe forecast -> re-plan -> act -> record."""
from dataclasses import dataclass

from optimizer import plan


@dataclass(frozen=True)
class Leg:
    name: str
    distance_nm: float
    wave_m: float
    wave_angle: float
    current_kn: float


class FuelAgent:
    def __init__(self, vessel, eta_hours):
        self.vessel = vessel
        self.eta_hours = eta_hours
        self.elapsed = 0.0
        self.fuel = 0.0
        self.log = []

    def step(self, forecast_legs, actual_leg):
        speed = plan(self.vessel, forecast_legs, self.eta_hours - self.elapsed)[0]
        hours, fuel = self.vessel.sail(speed, actual_leg)
        self.elapsed += hours
        self.fuel += fuel
        advice = f"{actual_leg.name}: set {speed:.1f} kn (waves {actual_leg.wave_m:.1f} m)"
        self.log.append(dict(leg=actual_leg.name, speed_kn=round(speed, 1),
                             hours=round(hours, 2), fuel_t=round(fuel, 2)))
        return advice

    def run(self, forecast, actual):
        for i, leg in enumerate(actual):
            # The current leg is observed; later legs are still forecasts.
            print(self.step([leg] + forecast[i + 1:], leg))
