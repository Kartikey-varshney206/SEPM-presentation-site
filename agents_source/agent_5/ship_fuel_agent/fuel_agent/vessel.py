"""Simplified ship fuel model. Calibrate these values against your noon reports."""
import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Vessel:
    power_coeff: float = 3.2       # kW per knot^3 in calm water
    sfoc: float = 175.0            # g fuel per kWh, main engine
    aux_tph: float = 0.12          # auxiliary engines, tonnes per hour
    min_speed: float = 9.0         # knots through water
    max_speed: float = 16.0
    wave_coeff: float = 0.035      # added resistance per m^2 of wave height

    def fuel_rate(self, speed, wave_m, wave_angle):
        """Tonnes per hour. wave_angle: 0 = head sea, 180 = following sea."""
        exposure = (1 + math.cos(math.radians(wave_angle))) / 2
        power = self.power_coeff * speed ** 3 * (1 + self.wave_coeff * wave_m ** 2 * exposure)
        return power * self.sfoc / 1e6 + self.aux_tph

    def sail(self, speed, leg):
        """Return (hours, fuel_tonnes) for one leg."""
        hours = leg.distance_nm / (speed + leg.current_kn)
        return hours, hours * self.fuel_rate(speed, leg.wave_m, leg.wave_angle)

    def speeds(self, step=0.1):
        n = round((self.max_speed - self.min_speed) / step)
        return [self.min_speed + i * step for i in range(n + 1)]
