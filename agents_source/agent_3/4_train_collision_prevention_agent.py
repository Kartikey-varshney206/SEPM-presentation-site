"""
Train Collision Prevention Agent
Main Function: Supports collision avoidance
AI Agent for Railway Transportation
"""

from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
import math


class TrainCollisionPreventionAgent:
    """
    AI Agent that continuously monitors train positions, speeds,
    and routes to detect potential collision risks and issue
    warnings or automatic braking commands.
    """

    def __init__(self, agent_id: str = "TCPA-001", safe_distance_km: float = 2.0):
        self.agent_id = agent_id
        self.name = "Train Collision Prevention Agent"
        self.safe_distance_km = safe_distance_km
        self.trains: Dict[str, Dict] = {}
        self.alerts: List[Dict] = []
        self.status = "initialized"
        print(f"[{self.name}] Agent {self.agent_id} initialized. "
              f"Safe distance threshold: {safe_distance_km} km")

    def register_train(self, train_id: str, position_km: float, speed_kmh: float,
                       direction: str, track_id: str) -> None:
        """Register or update a train's real-time state."""
        self.trains[train_id] = {
            "id": train_id,
            "position_km": position_km,
            "speed_kmh": speed_kmh,
            "direction": direction,          # "up" or "down"
            "track_id": track_id,
            "last_update": datetime.now(),
            "braking": False
        }
        print(f"[{self.name}] Tracking Train {train_id} on {track_id} "
              f"at {position_km:.1f} km, speed {speed_kmh} km/h ({direction})")

    def update_position(self, train_id: str, position_km: float, speed_kmh: float) -> None:
        """Update live position and speed."""
        if train_id in self.trains:
            self.trains[train_id]["position_km"] = position_km
            self.trains[train_id]["speed_kmh"] = speed_kmh
            self.trains[train_id]["last_update"] = datetime.now()

    def calculate_distance(self, t1: Dict, t2: Dict) -> float:
        """Calculate absolute distance between two trains (km)."""
        return abs(t1["position_km"] - t2["position_km"])

    def estimate_time_to_collision(self, t1: Dict, t2: Dict) -> Optional[float]:
        """
        Estimate time to collision in minutes if trains are approaching.
        Returns None if not on collision course.
        """
        if t1["track_id"] != t2["track_id"]:
            return None
        if t1["direction"] == t2["direction"]:
            # Same direction – relative speed matters
            if t1["position_km"] < t2["position_km"] and t1["speed_kmh"] > t2["speed_kmh"]:
                rel_speed = t1["speed_kmh"] - t2["speed_kmh"]
                dist = t2["position_km"] - t1["position_km"]
                return (dist / rel_speed) * 60 if rel_speed > 0 else None
            elif t2["position_km"] < t1["position_km"] and t2["speed_kmh"] > t1["speed_kmh"]:
                rel_speed = t2["speed_kmh"] - t1["speed_kmh"]
                dist = t1["position_km"] - t2["position_km"]
                return (dist / rel_speed) * 60 if rel_speed > 0 else None
            return None
        else:
            # Opposite directions – closing speed is sum of speeds
            closing_speed = t1["speed_kmh"] + t2["speed_kmh"]
            dist = abs(t1["position_km"] - t2["position_km"])
            return (dist / closing_speed) * 60 if closing_speed > 0 else None

    def assess_risk(self, t1: Dict, t2: Dict) -> Dict:
        """Assess collision risk between two trains."""
        distance = self.calculate_distance(t1, t2)
        ttc = self.estimate_time_to_collision(t1, t2)

        risk_level = "NONE"
        if distance < self.safe_distance_km * 0.5:
            risk_level = "CRITICAL"
        elif distance < self.safe_distance_km:
            risk_level = "HIGH"
        elif ttc is not None and ttc < 5:
            risk_level = "HIGH"
        elif ttc is not None and ttc < 10:
            risk_level = "MEDIUM"
        elif ttc is not None and ttc < 20:
            risk_level = "LOW"

        return {
            "train_1": t1["id"],
            "train_2": t2["id"],
            "distance_km": round(distance, 2),
            "time_to_collision_min": round(ttc, 1) if ttc else None,
            "risk_level": risk_level,
            "same_track": t1["track_id"] == t2["track_id"]
        }

    def scan_for_risks(self) -> List[Dict]:
        """Scan all pairs of trains for collision risks."""
        risks = []
        train_list = list(self.trains.values())
        for i in range(len(train_list)):
            for j in range(i + 1, len(train_list)):
                assessment = self.assess_risk(train_list[i], train_list[j])
                if assessment["risk_level"] != "NONE":
                    risks.append(assessment)
        return risks

    def issue_alert(self, risk: Dict) -> None:
        """Issue a collision alert and optionally trigger braking."""
        alert = {
            "alert_id": f"ALERT-{len(self.alerts) + 1:04d}",
            "timestamp": datetime.now(),
            "risk": risk,
            "action_taken": None
        }

        print(f"\n[{self.name}] *** {risk['risk_level']} RISK DETECTED ***")
        print(f"  Trains: {risk['train_1']} <-> {risk['train_2']}")
        print(f"  Distance: {risk['distance_km']} km")
        if risk["time_to_collision_min"]:
            print(f"  Est. time to collision: {risk['time_to_collision_min']} min")

        if risk["risk_level"] in ("HIGH", "CRITICAL"):
            # Automatic braking command
            for tid in (risk["train_1"], risk["train_2"]):
                if tid in self.trains:
                    self.trains[tid]["braking"] = True
                    self.trains[tid]["speed_kmh"] = max(0, self.trains[tid]["speed_kmh"] * 0.4)
            alert["action_taken"] = "EMERGENCY BRAKING INITIATED"
            print(f"  ACTION: Emergency braking initiated for both trains.")
        elif risk["risk_level"] == "MEDIUM":
            alert["action_taken"] = "SPEED REDUCTION ADVISORY"
            print(f"  ACTION: Speed reduction advisory issued.")
        else:
            alert["action_taken"] = "MONITORING"
            print(f"  ACTION: Continue monitoring.")

        self.alerts.append(alert)

    def run_safety_cycle(self) -> None:
        """Main safety monitoring cycle."""
        print(f"\n[{self.name}] Running collision risk scan...")
        risks = self.scan_for_risks()
        if not risks:
            print(f"[{self.name}] All clear. No collision risks detected.")
        else:
            for risk in risks:
                self.issue_alert(risk)

    def get_status_summary(self) -> None:
        """Print current status of all tracked trains."""
        print(f"\n[{self.name}] === Train Status ===")
        for t in self.trains.values():
            brake_status = " [BRAKING]" if t["braking"] else ""
            print(f"  {t['id']}: pos={t['position_km']:.1f} km | "
                  f"speed={t['speed_kmh']:.0f} km/h | "
                  f"dir={t['direction']} | track={t['track_id']}{brake_status}")

    def run(self) -> None:
        """Demo execution."""
        self.status = "running"

        # Register sample trains (some on collision course)
        self.register_train("EXP-101", position_km=12.5, speed_kmh=90, direction="up", track_id="MAIN-01")
        self.register_train("LOC-205", position_km=15.8, speed_kmh=75, direction="down", track_id="MAIN-01")
        self.register_train("FRT-330", position_km=40.0, speed_kmh=60, direction="up", track_id="MAIN-02")
        self.register_train("PAS-412", position_km=42.2, speed_kmh=80, direction="up", track_id="MAIN-02")
        self.register_train("EXP-150", position_km=8.0, speed_kmh=100, direction="up", track_id="MAIN-01")

        self.get_status_summary()
        self.run_safety_cycle()
        self.get_status_summary()

        self.status = "idle"
        print(f"\n[{self.name}] Safety cycle complete. Status: {self.status}")
        print(f"[{self.name}] Total alerts issued: {len(self.alerts)}")


# -------------------- Demo / Test --------------------
if __name__ == "__main__":
    agent = TrainCollisionPreventionAgent(safe_distance_km=3.0)
    agent.run()
