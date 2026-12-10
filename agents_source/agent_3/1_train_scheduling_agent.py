"""
Train Scheduling Agent
Main Function: Optimizes train schedules
AI Agent for Railway Transportation
"""

from datetime import datetime, timedelta
from typing import List, Dict, Optional
import random


class TrainSchedulingAgent:
    """
    AI Agent that optimizes train schedules based on demand,
    track availability, and operational constraints.
    """

    def __init__(self, agent_id: str = "TSA-001"):
        self.agent_id = agent_id
        self.name = "Train Scheduling Agent"
        self.schedules: List[Dict] = []
        self.stations: List[str] = []
        self.status = "initialized"
        print(f"[{self.name}] Agent {self.agent_id} initialized.")

    def add_station(self, station_name: str) -> None:
        """Register a railway station."""
        if station_name not in self.stations:
            self.stations.append(station_name)
            print(f"[{self.name}] Station added: {station_name}")

    def create_schedule(
        self,
        train_id: str,
        origin: str,
        destination: str,
        departure_time: datetime,
        travel_duration_minutes: int,
        priority: int = 1
    ) -> Dict:
        """
        Create a new train schedule entry.
        Priority: 1 (high) to 5 (low)
        """
        arrival_time = departure_time + timedelta(minutes=travel_duration_minutes)
        schedule = {
            "train_id": train_id,
            "origin": origin,
            "destination": destination,
            "departure": departure_time,
            "arrival": arrival_time,
            "duration_minutes": travel_duration_minutes,
            "priority": priority,
            "status": "scheduled"
        }
        self.schedules.append(schedule)
        print(f"[{self.name}] Schedule created for Train {train_id}: "
              f"{origin} -> {destination} at {departure_time.strftime('%H:%M')}")
        return schedule

    def detect_conflicts(self) -> List[Dict]:
        """Detect overlapping schedules that may cause conflicts."""
        conflicts = []
        sorted_schedules = sorted(self.schedules, key=lambda x: x["departure"])
        for i in range(len(sorted_schedules)):
            for j in range(i + 1, len(sorted_schedules)):
                s1, s2 = sorted_schedules[i], sorted_schedules[j]
                # Simple conflict: same origin and overlapping time window
                if (s1["origin"] == s2["origin"] and
                    s1["departure"] < s2["arrival"] and
                    s2["departure"] < s1["arrival"]):
                    conflicts.append({
                        "train_1": s1["train_id"],
                        "train_2": s2["train_id"],
                        "reason": "Time overlap at same origin"
                    })
        return conflicts

    def optimize_schedule(self) -> List[Dict]:
        """
        Optimize schedules by resolving conflicts based on priority.
        Higher priority (lower number) trains keep their slots.
        """
        conflicts = self.detect_conflicts()
        if not conflicts:
            print(f"[{self.name}] No conflicts found. Schedule is optimal.")
            return self.schedules

        print(f"[{self.name}] Found {len(conflicts)} conflict(s). Optimizing...")
        for conflict in conflicts:
            t1 = next(s for s in self.schedules if s["train_id"] == conflict["train_1"])
            t2 = next(s for s in self.schedules if s["train_id"] == conflict["train_2"])
            if t1["priority"] <= t2["priority"]:
                # Delay lower priority train
                delay = timedelta(minutes=15)
                t2["departure"] += delay
                t2["arrival"] += delay
                t2["status"] = "rescheduled"
                print(f"[{self.name}] Delayed Train {t2['train_id']} by 15 minutes.")
            else:
                delay = timedelta(minutes=15)
                t1["departure"] += delay
                t1["arrival"] += delay
                t1["status"] = "rescheduled"
                print(f"[{self.name}] Delayed Train {t1['train_id']} by 15 minutes.")
        return self.schedules

    def get_schedule_summary(self) -> None:
        """Print current schedule summary."""
        print(f"\n[{self.name}] === Schedule Summary ===")
        for s in sorted(self.schedules, key=lambda x: x["departure"]):
            print(f"  Train {s['train_id']}: {s['origin']} -> {s['destination']} | "
                  f"Dep: {s['departure'].strftime('%H:%M')} | "
                  f"Arr: {s['arrival'].strftime('%H:%M')} | Status: {s['status']}")

    def run(self) -> None:
        """Demo execution of the agent."""
        self.status = "running"
        print(f"\n[{self.name}] Starting optimization cycle...")
        self.optimize_schedule()
        self.get_schedule_summary()
        self.status = "idle"
        print(f"[{self.name}] Cycle complete. Status: {self.status}")


# -------------------- Demo / Test --------------------
if __name__ == "__main__":
    agent = TrainSchedulingAgent()

    # Add stations
    for st in ["Central Station", "North Junction", "East Terminal", "West Yard"]:
        agent.add_station(st)

    # Create sample schedules
    now = datetime.now().replace(second=0, microsecond=0)
    agent.create_schedule("TR-101", "Central Station", "North Junction", now + timedelta(minutes=10), 45, priority=1)
    agent.create_schedule("TR-202", "Central Station", "East Terminal", now + timedelta(minutes=15), 60, priority=3)
    agent.create_schedule("TR-303", "North Junction", "West Yard", now + timedelta(minutes=50), 40, priority=2)
    agent.create_schedule("TR-404", "Central Station", "West Yard", now + timedelta(minutes=20), 70, priority=2)

    agent.run()
