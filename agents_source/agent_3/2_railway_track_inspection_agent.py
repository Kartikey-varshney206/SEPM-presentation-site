"""
Railway Track Inspection Agent
Main Function: Detects track defects
AI Agent for Railway Transportation
"""

from datetime import datetime
from typing import List, Dict, Tuple
import random


class RailwayTrackInspectionAgent:
    """
    AI Agent that inspects railway tracks using sensor/vision data
    and detects defects such as cracks, misalignment, wear, etc.
    """

    DEFECT_TYPES = [
        "Crack",
        "Rail Wear",
        "Misalignment",
        "Broken Fastener",
        "Corrosion",
        "Ballast Deficiency",
        "Geometry Deviation"
    ]

    SEVERITY_LEVELS = ["Low", "Medium", "High", "Critical"]

    def __init__(self, agent_id: str = "RTIA-001"):
        self.agent_id = agent_id
        self.name = "Railway Track Inspection Agent"
        self.inspection_log: List[Dict] = []
        self.defects_found: List[Dict] = []
        self.status = "initialized"
        print(f"[{self.name}] Agent {self.agent_id} initialized.")

    def simulate_sensor_data(self, track_section: str, length_km: float) -> Dict:
        """Simulate sensor readings for a track section."""
        return {
            "track_section": track_section,
            "length_km": length_km,
            "vibration_level": round(random.uniform(0.1, 5.0), 2),
            "temperature_c": round(random.uniform(15, 55), 1),
            "geometry_deviation_mm": round(random.uniform(0, 12), 2),
            "ultrasonic_anomaly": random.choice([True, False, False, False]),
            "timestamp": datetime.now()
        }

    def analyze_track(self, sensor_data: Dict) -> List[Dict]:
        """
        Analyze sensor data and detect potential defects.
        Returns list of detected defects.
        """
        defects = []
        section = sensor_data["track_section"]

        # Rule-based + simulated AI detection
        if sensor_data["geometry_deviation_mm"] > 8.0:
            defects.append(self._create_defect(
                section, "Geometry Deviation", "High",
                f"Deviation of {sensor_data['geometry_deviation_mm']} mm exceeds threshold"
            ))

        if sensor_data["vibration_level"] > 3.5:
            defects.append(self._create_defect(
                section, "Rail Wear", "Medium",
                f"High vibration level: {sensor_data['vibration_level']}"
            ))

        if sensor_data["ultrasonic_anomaly"]:
            severity = random.choice(["Medium", "High", "Critical"])
            defects.append(self._create_defect(
                section, "Crack", severity,
                "Ultrasonic sensor detected internal anomaly"
            ))

        if sensor_data["temperature_c"] > 45:
            defects.append(self._create_defect(
                section, "Corrosion", "Low",
                f"Elevated temperature may accelerate corrosion: {sensor_data['temperature_c']}°C"
            ))

        # Random additional defect (simulating vision model)
        if random.random() < 0.25:
            defect_type = random.choice(self.DEFECT_TYPES)
            severity = random.choice(self.SEVERITY_LEVELS)
            defects.append(self._create_defect(
                section, defect_type, severity,
                "Detected by computer-vision module"
            ))

        return defects

    def _create_defect(self, section: str, defect_type: str, severity: str, description: str) -> Dict:
        defect = {
            "id": f"DEF-{len(self.defects_found) + 1:04d}",
            "track_section": section,
            "type": defect_type,
            "severity": severity,
            "description": description,
            "detected_at": datetime.now(),
            "status": "open"
        }
        self.defects_found.append(defect)
        return defect

    def inspect_section(self, track_section: str, length_km: float = 1.0) -> List[Dict]:
        """Perform full inspection of a track section."""
        print(f"[{self.name}] Inspecting section: {track_section} ({length_km} km)...")
        sensor_data = self.simulate_sensor_data(track_section, length_km)
        defects = self.analyze_track(sensor_data)

        log_entry = {
            "section": track_section,
            "length_km": length_km,
            "defects_count": len(defects),
            "sensor_data": sensor_data,
            "timestamp": datetime.now()
        }
        self.inspection_log.append(log_entry)

        if defects:
            print(f"[{self.name}] Found {len(defects)} defect(s) in {track_section}:")
            for d in defects:
                print(f"  - [{d['severity']}] {d['type']}: {d['description']}")
        else:
            print(f"[{self.name}] No defects detected in {track_section}. Track is healthy.")

        return defects

    def get_critical_defects(self) -> List[Dict]:
        """Return defects with High or Critical severity."""
        return [d for d in self.defects_found if d["severity"] in ("High", "Critical")]

    def generate_report(self) -> None:
        """Print inspection summary report."""
        print(f"\n[{self.name}] === Inspection Report ===")
        print(f"  Total sections inspected : {len(self.inspection_log)}")
        print(f"  Total defects found      : {len(self.defects_found)}")
        critical = self.get_critical_defects()
        print(f"  Critical/High defects    : {len(critical)}")
        if critical:
            print("  Action required for:")
            for d in critical:
                print(f"    • {d['id']} | {d['track_section']} | {d['type']} ({d['severity']})")

    def run(self, sections: List[Tuple[str, float]] = None) -> None:
        """Demo execution of the agent."""
        self.status = "running"
        if sections is None:
            sections = [
                ("Section-A1", 2.5),
                ("Section-B3", 1.8),
                ("Section-C2", 3.0),
                ("Section-D4", 1.2),
            ]
        print(f"\n[{self.name}] Starting inspection cycle...")
        for section, length in sections:
            self.inspect_section(section, length)
        self.generate_report()
        self.status = "idle"
        print(f"[{self.name}] Cycle complete. Status: {self.status}")


# -------------------- Demo / Test --------------------
if __name__ == "__main__":
    agent = RailwayTrackInspectionAgent()
    agent.run()
