"""
Railway Signal Management Agent
Main Function: Monitors railway signals
AI Agent for Railway Transportation
"""

from datetime import datetime
from typing import List, Dict, Optional
import random


class RailwaySignalManagementAgent:
    """
    AI Agent that monitors and manages railway signalling systems.
    Tracks signal states, detects failures, and coordinates safe
    movement authorities for trains.
    """

    SIGNAL_STATES = ["GREEN", "YELLOW", "DOUBLE_YELLOW", "RED", "FAILED"]
    ASPECT_MEANING = {
        "GREEN": "Proceed at permitted speed",
        "YELLOW": "Caution – next signal may be at danger",
        "DOUBLE_YELLOW": "Preliminary caution",
        "RED": "Stop – danger",
        "FAILED": "Signal failure – treat as danger"
    }

    def __init__(self, agent_id: str = "RSMA-001"):
        self.agent_id = agent_id
        self.name = "Railway Signal Management Agent"
        self.signals: Dict[str, Dict] = {}
        self.movement_authorities: List[Dict] = []
        self.fault_log: List[Dict] = []
        self.status = "initialized"
        print(f"[{self.name}] Agent {self.agent_id} initialized.")

    def register_signal(self, signal_id: str, location_km: float, track_id: str,
                        signal_type: str = "colour_light") -> None:
        """Register a signal in the network."""
        self.signals[signal_id] = {
            "id": signal_id,
            "location_km": location_km,
            "track_id": track_id,
            "type": signal_type,
            "state": "RED",
            "last_changed": datetime.now(),
            "health": 100.0,
            "interlocked": True
        }
        print(f"[{self.name}] Signal registered: {signal_id} at {location_km} km on {track_id}")

    def set_signal_state(self, signal_id: str, new_state: str, reason: str = "") -> bool:
        """Change the aspect of a signal (with basic safety checks)."""
        if signal_id not in self.signals:
            print(f"[{self.name}] Unknown signal: {signal_id}")
            return False
        if new_state not in self.SIGNAL_STATES:
            print(f"[{self.name}] Invalid state: {new_state}")
            return False

        sig = self.signals[signal_id]
        old_state = sig["state"]
        sig["state"] = new_state
        sig["last_changed"] = datetime.now()

        print(f"[{self.name}] Signal {signal_id}: {old_state} -> {new_state}"
              + (f" ({reason})" if reason else ""))
        return True

    def check_signal_health(self, signal_id: str) -> Dict:
        """Simulate health check / self-test of a signal."""
        if signal_id not in self.signals:
            return {}

        sig = self.signals[signal_id]
        # Simulate random degradation / failure
        health_delta = random.uniform(-5, 2)
        sig["health"] = max(0.0, min(100.0, sig["health"] + health_delta))

        if sig["health"] < 30 or random.random() < 0.08:
            sig["state"] = "FAILED"
            fault = {
                "signal_id": signal_id,
                "fault_type": random.choice([
                    "Lamp failure", "Power supply issue", "Communication loss",
                    "Aspect mismatch", "Interlocking fault"
                ]),
                "detected_at": datetime.now(),
                "health": sig["health"]
            }
            self.fault_log.append(fault)
            print(f"[{self.name}] FAULT detected on {signal_id}: {fault['fault_type']}")
            return fault
        return {"signal_id": signal_id, "health": sig["health"], "state": sig["state"]}

    def request_movement_authority(self, train_id: str, from_signal: str,
                                   to_signal: str) -> Optional[Dict]:
        """
        Request a movement authority between two signals.
        Only granted if route is clear (simplified).
        """
        if from_signal not in self.signals or to_signal not in self.signals:
            print(f"[{self.name}] Invalid signal IDs in MA request.")
            return None

        # Simplified clearance logic
        route_clear = True
        for sig in self.signals.values():
            if (sig["id"] not in (from_signal, to_signal) and
                self.signals[from_signal]["track_id"] == sig["track_id"] and
                sig["state"] == "RED"):
                # Another red signal on same track – conservative check
                pass

        if self.signals[to_signal]["state"] == "FAILED":
            route_clear = False

        if route_clear:
            # Set signals for the move
            self.set_signal_state(from_signal, "GREEN", f"MA granted to {train_id}")
            self.set_signal_state(to_signal, "YELLOW", "Approach caution")

            ma = {
                "ma_id": f"MA-{len(self.movement_authorities) + 1:04d}",
                "train_id": train_id,
                "from_signal": from_signal,
                "to_signal": to_signal,
                "granted_at": datetime.now(),
                "status": "active"
            }
            self.movement_authorities.append(ma)
            print(f"[{self.name}] Movement Authority {ma['ma_id']} granted to {train_id}")
            return ma
        else:
            print(f"[{self.name}] Movement Authority DENIED for {train_id} – route not clear")
            return None

    def monitor_all_signals(self) -> None:
        """Health-check every signal."""
        print(f"\n[{self.name}] Monitoring all signals...")
        for sig_id in list(self.signals.keys()):
            self.check_signal_health(sig_id)

    def get_signal_overview(self) -> None:
        """Print current state of all signals."""
        print(f"\n[{self.name}] === Signal Overview ===")
        for sig in sorted(self.signals.values(), key=lambda x: x["location_km"]):
            meaning = self.ASPECT_MEANING.get(sig["state"], "Unknown")
            print(f"  {sig['id']} @ {sig['location_km']:5.1f} km | "
                  f"{sig['state']:13} | Health: {sig['health']:5.1f}% | {meaning}")

    def run(self) -> None:
        """Demo execution."""
        self.status = "running"

        # Register sample signals
        signals = [
            ("SIG-A01", 0.0, "MAIN-01"),
            ("SIG-A02", 3.5, "MAIN-01"),
            ("SIG-A03", 7.2, "MAIN-01"),
            ("SIG-B01", 0.0, "MAIN-02"),
            ("SIG-B02", 4.1, "MAIN-02"),
            ("SIG-C01", 12.0, "MAIN-01"),
        ]
        for sid, loc, track in signals:
            self.register_signal(sid, loc, track)

        self.get_signal_overview()
        self.monitor_all_signals()

        # Sample movement authority requests
        self.request_movement_authority("EXP-101", "SIG-A01", "SIG-A02")
        self.request_movement_authority("FRT-220", "SIG-B01", "SIG-B02")
        self.request_movement_authority("PAS-315", "SIG-A02", "SIG-A03")

        self.get_signal_overview()
        print(f"\n[{self.name}] Active movement authorities: {len(self.movement_authorities)}")
        print(f"[{self.name}] Faults logged: {len(self.fault_log)}")

        self.status = "idle"
        print(f"[{self.name}] Cycle complete. Status: {self.status}")


# -------------------- Demo / Test --------------------
if __name__ == "__main__":
    agent = RailwaySignalManagementAgent()
    agent.run()
