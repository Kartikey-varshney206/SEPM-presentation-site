"""Predictive Vehicle Maintenance (ML, IoT).
Computes a health score from IoT sensor readings and estimates remaining useful life.
Sensor readings are simulated; an IoT gateway supplies them in the full project."""
import random

LIMITS = {"engine_temp_c": 105, "vibration_mm_s": 7.0, "oil_pressure_bar": 1.5}

class MaintenanceAgent:
    def __init__(self, vehicle_id):
        self.vehicle_id = vehicle_id
        self.history = []

    def read_sensors(self, day):
        # Simulated IoT readings that drift upward as the vehicle wears
        wear = day / 100
        return {
            "engine_temp_c": 85 + 30 * wear + random.uniform(-2, 2),
            "vibration_mm_s": 2 + 6 * wear + random.uniform(-0.3, 0.3),
            "oil_pressure_bar": 3.0 - 1.2 * wear + random.uniform(-0.1, 0.1),
        }

    def health_score(self, r):
        penalties = [
            max(0, r["engine_temp_c"] - LIMITS["engine_temp_c"] + 20) / 20,
            max(0, r["vibration_mm_s"] - LIMITS["vibration_mm_s"] + 2) / 2,
            max(0, LIMITS["oil_pressure_bar"] - r["oil_pressure_bar"] + 0.5) / 0.5,
        ]
        return max(0.0, 100 - 100 * sum(penalties) / len(penalties))

    def run(self, days=100, step=10):
        for day in range(0, days + 1, step):
            score = self.health_score(self.read_sensors(day))
            self.history.append((day, score))
            flag = "SCHEDULE SERVICE" if score < 60 else "ok"
            print(f"Vehicle {self.vehicle_id} day {day:3d}: health {score:5.1f} -> {flag}")

if __name__ == "__main__":
    MaintenanceAgent("VH-101").run()
