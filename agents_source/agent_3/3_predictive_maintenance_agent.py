"""
Predictive Maintenance Agent
Main Function: Predicts equipment failures
AI Agent for Railway Transportation
"""

from datetime import datetime, timedelta
from typing import List, Dict, Optional
import random
import math


class PredictiveMaintenanceAgent:
    """
    AI Agent that predicts failures of railway equipment
    (locomotives, bogies, brakes, signals, etc.) using
    sensor trends and simple predictive models.
    """

    EQUIPMENT_TYPES = [
        "Locomotive Engine",
        "Bogie Assembly",
        "Brake System",
        "Wheelset",
        "Pantograph",
        "Traction Motor",
        "Air Compressor",
        "Door Mechanism"
    ]

    def __init__(self, agent_id: str = "PMA-001"):
        self.agent_id = agent_id
        self.name = "Predictive Maintenance Agent"
        self.equipment_registry: Dict[str, Dict] = {}
        self.predictions: List[Dict] = []
        self.maintenance_orders: List[Dict] = []
        self.status = "initialized"
        print(f"[{self.name}] Agent {self.agent_id} initialized.")

    def register_equipment(self, equipment_id: str, eq_type: str, install_date: datetime,
                           health_score: float = 100.0) -> None:
        """Register a piece of equipment for monitoring."""
        self.equipment_registry[equipment_id] = {
            "id": equipment_id,
            "type": eq_type,
            "install_date": install_date,
            "health_score": health_score,          # 0-100
            "operating_hours": 0,
            "last_maintenance": install_date,
            "failure_probability": 0.0,
            "status": "healthy"
        }
        print(f"[{self.name}] Registered: {equipment_id} ({eq_type})")

    def update_sensor_reading(self, equipment_id: str, operating_hours_delta: float,
                              vibration: float, temperature: float, current_draw: float) -> None:
        """
        Ingest new sensor readings and update health score.
        Simple degradation model.
        """
        if equipment_id not in self.equipment_registry:
            print(f"[{self.name}] Unknown equipment: {equipment_id}")
            return

        eq = self.equipment_registry[equipment_id]
        eq["operating_hours"] += operating_hours_delta

        # Simple health degradation formula
        age_factor = eq["operating_hours"] / 10000.0
        vib_penalty = max(0, (vibration - 2.0) * 5)
        temp_penalty = max(0, (temperature - 60) * 0.8)
        current_penalty = max(0, (current_draw - 100) * 0.3)

        degradation = age_factor * 10 + vib_penalty + temp_penalty + current_penalty
        eq["health_score"] = max(0.0, min(100.0, 100.0 - degradation))

        # Failure probability (sigmoid-like)
        eq["failure_probability"] = 1 / (1 + math.exp(-(50 - eq["health_score"]) / 8))

        if eq["health_score"] < 40:
            eq["status"] = "critical"
        elif eq["health_score"] < 65:
            eq["status"] = "warning"
        else:
            eq["status"] = "healthy"

    def predict_failure(self, equipment_id: str) -> Optional[Dict]:
        """Generate a failure prediction for the given equipment."""
        if equipment_id not in self.equipment_registry:
            return None

        eq = self.equipment_registry[equipment_id]
        remaining_days = max(1, int((eq["health_score"] / 100) * 90))  # rough estimate
        predicted_date = datetime.now() + timedelta(days=remaining_days)

        prediction = {
            "equipment_id": equipment_id,
            "type": eq["type"],
            "health_score": round(eq["health_score"], 1),
            "failure_probability": round(eq["failure_probability"], 3),
            "predicted_failure_date": predicted_date,
            "recommended_action": self._recommend_action(eq),
            "generated_at": datetime.now()
        }
        self.predictions.append(prediction)
        return prediction

    def _recommend_action(self, eq: Dict) -> str:
        if eq["health_score"] < 40:
            return "IMMEDIATE maintenance required – take out of service"
        elif eq["health_score"] < 65:
            return "Schedule maintenance within 7 days"
        elif eq["health_score"] < 80:
            return "Plan maintenance within next 30 days"
        else:
            return "Continue monitoring – no immediate action"

    def create_maintenance_order(self, equipment_id: str, priority: str = "medium") -> Dict:
        """Create a maintenance work order."""
        order = {
            "order_id": f"MO-{len(self.maintenance_orders) + 1:04d}",
            "equipment_id": equipment_id,
            "priority": priority,
            "created_at": datetime.now(),
            "status": "open"
        }
        self.maintenance_orders.append(order)
        print(f"[{self.name}] Maintenance order created: {order['order_id']} "
              f"for {equipment_id} (priority: {priority})")
        return order

    def run_prediction_cycle(self) -> None:
        """Run predictions for all registered equipment."""
        print(f"\n[{self.name}] Running predictive analysis...")
        for eq_id in self.equipment_registry:
            pred = self.predict_failure(eq_id)
            eq = self.equipment_registry[eq_id]
            print(f"  {eq_id} ({eq['type']}): Health={pred['health_score']}% | "
                  f"FailProb={pred['failure_probability']:.1%} | "
                  f"Action: {pred['recommended_action']}")

            if pred["failure_probability"] > 0.6:
                self.create_maintenance_order(eq_id, priority="high")
            elif pred["failure_probability"] > 0.35:
                self.create_maintenance_order(eq_id, priority="medium")

    def generate_report(self) -> None:
        """Print summary report."""
        print(f"\n[{self.name}] === Predictive Maintenance Report ===")
        print(f"  Equipment monitored : {len(self.equipment_registry)}")
        print(f"  Predictions made    : {len(self.predictions)}")
        print(f"  Open work orders    : {len([o for o in self.maintenance_orders if o['status']=='open'])}")
        critical = [e for e in self.equipment_registry.values() if e["status"] == "critical"]
        if critical:
            print("  CRITICAL assets:")
            for e in critical:
                print(f"    • {e['id']} ({e['type']}) – Health: {e['health_score']:.1f}%")

    def run(self) -> None:
        """Demo execution."""
        self.status = "running"
        # Register sample equipment
        base_date = datetime.now() - timedelta(days=400)
        samples = [
            ("LOC-8801", "Locomotive Engine", 78),
            ("BOG-4412", "Bogie Assembly", 55),
            ("BRK-2290", "Brake System", 42),
            ("WHS-1103", "Wheelset", 88),
            ("PAN-0771", "Pantograph", 61),
        ]
        for eq_id, eq_type, health in samples:
            self.register_equipment(eq_id, eq_type, base_date, health_score=health)
            # Simulate recent sensor updates
            self.update_sensor_reading(
                eq_id,
                operating_hours_delta=random.uniform(50, 200),
                vibration=random.uniform(1.0, 4.5),
                temperature=random.uniform(40, 85),
                current_draw=random.uniform(80, 140)
            )

        self.run_prediction_cycle()
        self.generate_report()
        self.status = "idle"
        print(f"[{self.name}] Cycle complete. Status: {self.status}")


# -------------------- Demo / Test --------------------
if __name__ == "__main__":
    agent = PredictiveMaintenanceAgent()
    agent.run()
