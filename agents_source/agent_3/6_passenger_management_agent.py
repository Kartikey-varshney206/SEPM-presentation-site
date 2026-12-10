"""
Passenger Management Agent
Main Function: Manages station crowds
AI Agent for Railway Transportation
"""

from datetime import datetime, timedelta
from typing import List, Dict, Optional
import random


class PassengerManagementAgent:
    """
    AI Agent that monitors passenger density at stations,
    predicts crowding, manages platform allocation, and
    issues crowd-control recommendations.
    """

    def __init__(self, agent_id: str = "PMA-PASS-001"):
        self.agent_id = agent_id
        self.name = "Passenger Management Agent"
        self.stations: Dict[str, Dict] = {}
        self.crowd_alerts: List[Dict] = []
        self.platform_assignments: List[Dict] = []
        self.status = "initialized"
        print(f"[{self.name}] Agent {self.agent_id} initialized.")

    def register_station(self, station_id: str, name: str, capacity: int,
                         platforms: int = 4) -> None:
        """Register a railway station with capacity and platform count."""
        self.stations[station_id] = {
            "id": station_id,
            "name": name,
            "capacity": capacity,
            "platforms": platforms,
            "current_occupancy": 0,
            "density": 0.0,               # 0.0 – 1.0
            "status": "normal",
            "last_update": datetime.now()
        }
        print(f"[{self.name}] Station registered: {name} (capacity={capacity}, platforms={platforms})")

    def update_occupancy(self, station_id: str, occupancy: int) -> None:
        """Update real-time passenger count at a station."""
        if station_id not in self.stations:
            print(f"[{self.name}] Unknown station: {station_id}")
            return

        st = self.stations[station_id]
        st["current_occupancy"] = max(0, occupancy)
        st["density"] = st["current_occupancy"] / st["capacity"]
        st["last_update"] = datetime.now()

        # Update status based on density
        if st["density"] >= 0.95:
            st["status"] = "critical"
        elif st["density"] >= 0.80:
            st["status"] = "high"
        elif st["density"] >= 0.60:
            st["status"] = "moderate"
        else:
            st["status"] = "normal"

        print(f"[{self.name}] {st['name']}: occupancy={occupancy} "
              f"({st['density']*100:.1f}% full) → status={st['status']}")

    def predict_crowd(self, station_id: str, minutes_ahead: int = 30) -> Dict:
        """
        Simple demand prediction based on current density and
        time-of-day factor (simulated).
        """
        if station_id not in self.stations:
            return {}

        st = self.stations[station_id]
        hour = datetime.now().hour
        # Peak hours roughly 7-10 and 17-20
        peak_factor = 1.4 if hour in range(7, 11) or hour in range(17, 21) else 1.0
        growth = random.uniform(0.05, 0.25) * peak_factor

        predicted_occupancy = int(st["current_occupancy"] * (1 + growth))
        predicted_density = predicted_occupancy / st["capacity"]

        prediction = {
            "station_id": station_id,
            "station_name": st["name"],
            "minutes_ahead": minutes_ahead,
            "current_occupancy": st["current_occupancy"],
            "predicted_occupancy": predicted_occupancy,
            "predicted_density": round(predicted_density, 3),
            "risk": "high" if predicted_density > 0.85 else "medium" if predicted_density > 0.7 else "low"
        }
        return prediction

    def issue_crowd_alert(self, station_id: str, level: str, message: str) -> None:
        """Raise a crowd management alert."""
        alert = {
            "alert_id": f"CROWD-{len(self.crowd_alerts) + 1:04d}",
            "station_id": station_id,
            "level": level,
            "message": message,
            "timestamp": datetime.now()
        }
        self.crowd_alerts.append(alert)
        print(f"[{self.name}] ALERT [{level.upper()}]: {message}")

    def recommend_actions(self, station_id: str) -> List[str]:
        """Generate crowd-control recommendations."""
        if station_id not in self.stations:
            return []

        st = self.stations[station_id]
        actions = []

        if st["status"] == "critical":
            actions.append("Close additional entrances / implement one-way flow")
            actions.append("Deploy extra staff on platforms")
            actions.append("Announce delay of non-essential trains")
            actions.append("Activate overflow holding areas")
            self.issue_crowd_alert(station_id, "critical",
                                   f"{st['name']} at critical density ({st['density']*100:.0f}%)")
        elif st["status"] == "high":
            actions.append("Increase announcement frequency")
            actions.append("Open all available gates")
            actions.append("Request additional platform staff")
            self.issue_crowd_alert(station_id, "high",
                                   f"{st['name']} experiencing high crowding ({st['density']*100:.0f}%)")
        elif st["status"] == "moderate":
            actions.append("Monitor closely – prepare contingency staff")
        else:
            actions.append("Normal operations – no special action required")

        return actions

    def assign_platform(self, train_id: str, station_id: str,
                        preferred_platform: Optional[int] = None) -> Dict:
        """Assign a platform to an arriving train based on current load."""
        if station_id not in self.stations:
            return {}

        st = self.stations[station_id]
        platform = preferred_platform if preferred_platform else random.randint(1, st["platforms"])

        assignment = {
            "train_id": train_id,
            "station_id": station_id,
            "platform": platform,
            "assigned_at": datetime.now()
        }
        self.platform_assignments.append(assignment)
        print(f"[{self.name}] Train {train_id} assigned to Platform {platform} at {st['name']}")
        return assignment

    def get_station_summary(self) -> None:
        """Print overview of all stations."""
        print(f"\n[{self.name}] === Station Crowd Summary ===")
        for st in self.stations.values():
            print(f"  {st['name']:20} | Occ: {st['current_occupancy']:5d}/{st['capacity']} "
                  f"({st['density']*100:5.1f}%) | Status: {st['status'].upper()}")

    def run(self) -> None:
        """Demo execution."""
        self.status = "running"

        # Register stations
        self.register_station("STN-01", "Central Terminal", capacity=8000, platforms=6)
        self.register_station("STN-02", "North Junction", capacity=3500, platforms=4)
        self.register_station("STN-03", "East Gate", capacity=2200, platforms=3)
        self.register_station("STN-04", "University Halt", capacity=1500, platforms=2)

        # Simulate occupancy updates
        self.update_occupancy("STN-01", 7200)
        self.update_occupancy("STN-02", 2100)
        self.update_occupancy("STN-03", 1950)
        self.update_occupancy("STN-04", 600)

        self.get_station_summary()

        # Predictions and recommendations
        print(f"\n[{self.name}] === Predictions & Recommendations ===")
        for sid in self.stations:
            pred = self.predict_crowd(sid, minutes_ahead=30)
            print(f"  {pred['station_name']}: predicted density in 30 min = "
                  f"{pred['predicted_density']*100:.1f}% (risk={pred['risk']})")
            actions = self.recommend_actions(sid)
            for a in actions:
                print(f"    → {a}")

        # Platform assignments
        self.assign_platform("EXP-101", "STN-01", preferred_platform=3)
        self.assign_platform("PAS-220", "STN-02")
        self.assign_platform("FRT-088", "STN-03")

        print(f"\n[{self.name}] Total crowd alerts: {len(self.crowd_alerts)}")
        self.status = "idle"
        print(f"[{self.name}] Cycle complete. Status: {self.status}")


# -------------------- Demo / Test --------------------
if __name__ == "__main__":
    agent = PassengerManagementAgent()
    agent.run()
