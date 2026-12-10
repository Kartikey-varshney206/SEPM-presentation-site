"""
Train Energy Optimization Agent
Main Function: Reduces energy consumption
AI Agent for Railway Transportation
"""

from datetime import datetime, timedelta
from typing import List, Dict, Optional
import random
import math


class TrainEnergyOptimizationAgent:
    """
    AI Agent that optimizes energy consumption of trains by
    recommending efficient driving profiles, regenerative braking
    usage, coasting strategies, and schedule-aware speed profiles.
    """

    def __init__(self, agent_id: str = "TEOA-001"):
        self.agent_id = agent_id
        self.name = "Train Energy Optimization Agent"
        self.trains: Dict[str, Dict] = {}
        self.energy_logs: List[Dict] = []
        self.recommendations: List[Dict] = []
        self.status = "initialized"
        print(f"[{self.name}] Agent {self.agent_id} initialized.")

    def register_train(self, train_id: str, train_type: str, mass_tonnes: float,
                       max_power_kw: float, max_speed_kmh: float) -> None:
        """Register a train for energy monitoring and optimization."""
        self.trains[train_id] = {
            "id": train_id,
            "type": train_type,               # "passenger", "freight", "highspeed"
            "mass_tonnes": mass_tonnes,
            "max_power_kw": max_power_kw,
            "max_speed_kmh": max_speed_kmh,
            "current_speed_kmh": 0.0,
            "energy_consumed_kwh": 0.0,
            "energy_regenerated_kwh": 0.0,
            "distance_km": 0.0,
            "efficiency_score": 100.0
        }
        print(f"[{self.name}] Registered {train_id} ({train_type}) – "
              f"mass={mass_tonnes} t, max power={max_power_kw} kW")

    def simulate_trip_segment(self, train_id: str, distance_km: float,
                              avg_speed_kmh: float, elevation_change_m: float = 0.0,
                              use_regen: bool = True) -> Dict:
        """
        Simulate energy consumption for a trip segment.
        Uses simplified physics-inspired model.
        """
        if train_id not in self.trains:
            print(f"[{self.name}] Unknown train: {train_id}")
            return {}

        t = self.trains[train_id]
        mass_kg = t["mass_tonnes"] * 1000

        # Time in hours
        time_h = distance_km / max(avg_speed_kmh, 1)

        # Rolling resistance + aerodynamic drag (very simplified)
        # Energy ≈ force × distance; force approximated
        rolling_coeff = 0.002
        aero_coeff = 0.5
        speed_ms = avg_speed_kmh / 3.6

        rolling_force = rolling_coeff * mass_kg * 9.81
        aero_force = aero_coeff * (speed_ms ** 2)
        grade_force = mass_kg * 9.81 * (elevation_change_m / (distance_km * 1000 + 1e-6))

        total_force = rolling_force + aero_force + grade_force
        mechanical_energy_j = total_force * (distance_km * 1000)
        mechanical_energy_kwh = mechanical_energy_j / 3.6e6

        # Efficiency losses (motors, converters, etc.)
        system_efficiency = 0.85
        energy_drawn_kwh = mechanical_energy_kwh / system_efficiency

        # Regenerative braking credit (when descending or decelerating)
        regen_kwh = 0.0
        if use_regen and elevation_change_m < -10:
            regen_kwh = abs(mechanical_energy_kwh) * 0.4 * system_efficiency
        elif use_regen and random.random() < 0.3:
            regen_kwh = energy_drawn_kwh * random.uniform(0.05, 0.15)

        net_energy = energy_drawn_kwh - regen_kwh

        # Update train state
        t["energy_consumed_kwh"] += energy_drawn_kwh
        t["energy_regenerated_kwh"] += regen_kwh
        t["distance_km"] += distance_km
        t["current_speed_kmh"] = avg_speed_kmh

        # Efficiency score (lower net energy per km is better)
        specific_energy = net_energy / max(distance_km, 0.1)
        # Baseline ~15 kWh/km for reference; score decreases with higher consumption
        t["efficiency_score"] = max(0, min(100, 100 - (specific_energy - 8) * 4))

        log = {
            "train_id": train_id,
            "distance_km": distance_km,
            "avg_speed_kmh": avg_speed_kmh,
            "elevation_change_m": elevation_change_m,
            "energy_drawn_kwh": round(energy_drawn_kwh, 2),
            "energy_regenerated_kwh": round(regen_kwh, 2),
            "net_energy_kwh": round(net_energy, 2),
            "specific_energy_kwh_per_km": round(specific_energy, 2),
            "timestamp": datetime.now()
        }
        self.energy_logs.append(log)

        print(f"[{self.name}] {train_id}: {distance_km} km @ {avg_speed_kmh} km/h → "
              f"net {net_energy:.1f} kWh ({specific_energy:.2f} kWh/km)")
        return log

    def recommend_driving_profile(self, train_id: str, remaining_distance_km: float,
                                  time_available_min: float) -> Dict:
        """
        Recommend an energy-efficient speed profile given remaining
        distance and available time.
        """
        if train_id not in self.trains:
            return {}

        t = self.trains[train_id]
        max_speed = t["max_speed_kmh"]

        # Minimum average speed needed to meet schedule
        min_avg_speed = (remaining_distance_km / max(time_available_min / 60, 0.01))
        min_avg_speed = min(min_avg_speed, max_speed)

        # Optimal strategy: accelerate to a moderate speed, coast, then brake
        recommended_cruise = min(max_speed * 0.85, max(min_avg_speed * 1.1, 60))
        recommended_cruise = round(recommended_cruise, 0)

        # Estimated energy saving vs full-speed running
        full_speed_energy_est = remaining_distance_km * 18  # rough kWh
        eco_energy_est = remaining_distance_km * 11
        saving_pct = ((full_speed_energy_est - eco_energy_est) / full_speed_energy_est) * 100

        rec = {
            "train_id": train_id,
            "recommended_cruise_speed_kmh": recommended_cruise,
            "min_required_avg_speed_kmh": round(min_avg_speed, 1),
            "strategy": "Accelerate → Cruise → Coast → Regenerative Brake",
            "estimated_energy_saving_pct": round(saving_pct, 1),
            "use_regenerative_braking": True,
            "avoid_unnecessary_stops": True,
            "generated_at": datetime.now()
        }
        self.recommendations.append(rec)

        print(f"[{self.name}] Recommendation for {train_id}:")
        print(f"  Cruise at ~{recommended_cruise} km/h | "
              f"Est. energy saving: {saving_pct:.1f}%")
        print(f"  Strategy: {rec['strategy']}")
        return rec

    def get_energy_report(self) -> None:
        """Print energy consumption summary for all trains."""
        print(f"\n[{self.name}] === Energy Consumption Report ===")
        for t in self.trains.values():
            net = t["energy_consumed_kwh"] - t["energy_regenerated_kwh"]
            specific = net / max(t["distance_km"], 0.1)
            print(f"  {t['id']} ({t['type']}):")
            print(f"    Distance          : {t['distance_km']:.1f} km")
            print(f"    Energy drawn      : {t['energy_consumed_kwh']:.1f} kWh")
            print(f"    Regenerated       : {t['energy_regenerated_kwh']:.1f} kWh")
            print(f"    Net consumption   : {net:.1f} kWh")
            print(f"    Specific energy   : {specific:.2f} kWh/km")
            print(f"    Efficiency score  : {t['efficiency_score']:.1f}/100")

    def run(self) -> None:
        """Demo execution."""
        self.status = "running"

        # Register trains
        self.register_train("EXP-101", "passenger", mass_tonnes=450, max_power_kw=4000, max_speed_kmh=160)
        self.register_train("FRT-330", "freight", mass_tonnes=2200, max_power_kw=6000, max_speed_kmh=100)
        self.register_train("HSP-01", "highspeed", mass_tonnes=380, max_power_kw=8000, max_speed_kmh=300)

        # Simulate trip segments
        print(f"\n[{self.name}] Simulating trip segments...")
        self.simulate_trip_segment("EXP-101", distance_km=45, avg_speed_kmh=120, elevation_change_m=30)
        self.simulate_trip_segment("EXP-101", distance_km=28, avg_speed_kmh=95, elevation_change_m=-40, use_regen=True)
        self.simulate_trip_segment("FRT-330", distance_km=60, avg_speed_kmh=70, elevation_change_m=15)
        self.simulate_trip_segment("HSP-01", distance_km=120, avg_speed_kmh=250, elevation_change_m=5)

        # Recommendations
        print(f"\n[{self.name}] Generating driving recommendations...")
        self.recommend_driving_profile("EXP-101", remaining_distance_km=55, time_available_min=40)
        self.recommend_driving_profile("FRT-330", remaining_distance_km=80, time_available_min=90)
        self.recommend_driving_profile("HSP-01", remaining_distance_km=200, time_available_min=55)

        self.get_energy_report()
        self.status = "idle"
        print(f"\n[{self.name}] Cycle complete. Status: {self.status}")


# -------------------- Demo / Test --------------------
if __name__ == "__main__":
    agent = TrainEnergyOptimizationAgent()
    agent.run()
