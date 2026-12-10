"""Transport Coordination Agent — Synchronizes Buses, Trains, and Metro across Multi-Modal Hubs."""
from __future__ import annotations

import copy
import json
import sqlite3
import time
from contextlib import closing
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "coord_state.db"


@dataclass
class HubSpec:
    id: str
    name: str
    modes: List[str]
    x: float
    y: float
    walk_min: float  # base interchange walk time


HUBS: Dict[str, HubSpec] = {
    "majestic": HubSpec("majestic", "Majestic / KSR Rail Hub", ["rail", "metro", "bus"], 0.28, 0.52, 4.5),
    "yeshwanthpur": HubSpec("yeshwanthpur", "Yeshwanthpur Junction", ["rail", "metro", "bus"], 0.24, 0.20, 4.0),
    "baiyappanahalli": HubSpec("baiyappanahalli", "Baiyappanahalli / SMVT", ["rail", "metro", "bus"], 0.78, 0.26, 4.2),
    "silk_board": HubSpec("silk_board", "Silk Board / RV Road", ["metro", "bus"], 0.72, 0.80, 3.8),
}


def _default_transfers() -> List[Dict[str, Any]]:
    return [
        {
            "id": "TX-101",
            "hub_id": "majestic",
            "from_mode": "rail",
            "from_line": "KSR Express R101",
            "to_mode": "metro",
            "to_line": "Namma Metro Purple",
            "inbound_arr_min": 10.0,
            "outbound_dep_min": 14.0,
            "passengers": 165,
            "delay_min": 0.0,
            "hold_applied_min": 0.0,
            "bay_swap": False,
        },
        {
            "id": "TX-102",
            "hub_id": "majestic",
            "from_mode": "metro",
            "from_line": "Namma Metro Green",
            "to_mode": "bus",
            "to_line": "BMTC 225C Trunk",
            "inbound_arr_min": 12.0,
            "outbound_dep_min": 16.0,
            "passengers": 110,
            "delay_min": 0.0,
            "hold_applied_min": 0.0,
            "bay_swap": False,
        },
        {
            "id": "TX-103",
            "hub_id": "baiyappanahalli",
            "from_mode": "rail",
            "from_line": "SMVT Intercity R204",
            "to_mode": "metro",
            "to_line": "Namma Metro Purple",
            "inbound_arr_min": 15.0,
            "outbound_dep_min": 18.5,
            "passengers": 140,
            "delay_min": 0.0,
            "hold_applied_min": 0.0,
            "bay_swap": False,
        },
        {
            "id": "TX-104",
            "hub_id": "baiyappanahalli",
            "from_mode": "metro",
            "from_line": "Namma Metro Purple",
            "to_mode": "bus",
            "to_line": "BMTC 500D ORR",
            "inbound_arr_min": 18.0,
            "outbound_dep_min": 21.5,
            "passengers": 135,
            "delay_min": 0.0,
            "hold_applied_min": 0.0,
            "bay_swap": False,
        },
        {
            "id": "TX-105",
            "hub_id": "yeshwanthpur",
            "from_mode": "rail",
            "from_line": "Tumakuru Memu R308",
            "to_mode": "bus",
            "to_line": "BMTC 401K Ring",
            "inbound_arr_min": 8.0,
            "outbound_dep_min": 11.5,
            "passengers": 95,
            "delay_min": 0.0,
            "hold_applied_min": 0.0,
            "bay_swap": False,
        },
        {
            "id": "TX-106",
            "hub_id": "silk_board",
            "from_mode": "metro",
            "from_line": "Namma Metro Yellow",
            "to_mode": "bus",
            "to_line": "BMTC 356CW Feeder",
            "inbound_arr_min": 14.0,
            "outbound_dep_min": 17.5,
            "passengers": 125,
            "delay_min": 0.0,
            "hold_applied_min": 0.0,
            "bay_swap": False,
        },
    ]


class TransportCoordinationAgent:
    """Coordinates Buses, Trains, and Metro with Real-Time Transfer Synchronization & Holding."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = Path(db_path)
        self.auto_sync = True
        self.sim_minute = 0
        self.scenario = "morning_pulse"
        self.transfers: List[Dict[str, Any]] = []
        self.controls: Dict[str, Any] = {}
        self.passenger_minutes_saved = 0.0
        self._init_db()
        self.apply_scenario("morning_pulse")

    def _init_db(self) -> None:
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS coord_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    sim_min INTEGER NOT NULL,
                    kind TEXT NOT NULL,
                    message TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _log(self, kind: str, message: str) -> None:
        ts = time.strftime("%H:%M:%S")
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.execute(
                "INSERT INTO coord_log(ts, sim_min, kind, message) VALUES(?, ?, ?, ?)",
                (ts, self.sim_minute, kind, message),
            )
            conn.commit()

    def recent_logs(self, limit: int = 20) -> List[Dict[str, Any]]:
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, ts, sim_min, kind, message FROM coord_log ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def apply_scenario(self, scenario: str) -> Dict[str, Any]:
        self.scenario = scenario
        self.sim_minute = 0
        self.passenger_minutes_saved = 0.0
        self.transfers = _default_transfers()
        self.controls = {
            "phase_sync_active": False,
            "bus_bridge_active": False,
            "express_bay_swap": False,
            "max_hold_min": 4.0,
        }

        if scenario == "rail_delay_cascade":
            for tx in self.transfers:
                if tx["from_mode"] == "rail":
                    tx["delay_min"] = 5.0 if tx["id"] == "TX-101" else 4.0
            self._log("DISRUPTION", "KSR & SMVT inbound trains delayed (+4 to +5m); cascading Metro/Bus misses threatened.")
        elif scenario == "metro_signal_fault":
            for tx in self.transfers:
                if tx["from_mode"] == "metro":
                    tx["delay_min"] = 5.5
                    tx["passengers"] = int(tx["passengers"] * 1.25)
            self._log("DISRUPTION", "Purple/Green Metro signal delay (+5.5m); feeder bus synchronization at risk.")
        elif scenario == "stadium_interchange":
            for tx in self.transfers:
                tx["passengers"] = int(tx["passengers"] * 1.45)
                if tx["to_mode"] == "bus":
                    tx["delay_min"] = 3.5
            self._log("DISRUPTION", "Evening event interchange surge (+45% transfer demand across Rail, Metro & Bus).")
        else:
            self.scenario = "morning_pulse"
            # Minor realistic jitter on morning pulse
            self.transfers[0]["delay_min"] = 1.8
            self.transfers[3]["delay_min"] = 2.2
            self._log("SCENARIO", "Loaded Morning Peak Multi-Modal Pulse across 4 Bengaluru hubs.")

        return self.snapshot()

    def _eval_transfer(self, tx: Dict[str, Any], controls: Dict[str, Any]) -> Dict[str, Any]:
        hub = HUBS[tx["hub_id"]]
        walk = hub.walk_min - (1.8 if (controls.get("express_bay_swap") or tx.get("bay_swap")) else 0.0)
        eff_arr = tx["inbound_arr_min"] + tx["delay_min"]
        phase_shift = 2.0 if (controls.get("phase_sync_active") and tx["to_mode"] == "bus") else 0.0
        eff_dep = tx["outbound_dep_min"] + tx.get("hold_applied_min", 0.0) + phase_shift
        slack = eff_dep - (eff_arr + walk)

        # If bus bridge is active during metro delays, passengers have a 2-min fallback bridge
        if controls.get("bus_bridge_active") and tx["to_mode"] == "bus" and slack < 0:
            status = "BRIDGED"
            wait_min = 3.5
        elif slack < 0:
            status = "MISSED"
            wait_min = 15.0 + abs(slack)  # next vehicle headway penalty
        elif slack < 1.5:
            status = "TIGHT"
            wait_min = walk + slack
        elif tx.get("hold_applied_min", 0.0) > 0:
            status = "SYNCED_HOLD"
            wait_min = walk + slack
        else:
            status = "SYNCED"
            wait_min = walk + slack

        return {
            **tx,
            "hub_name": hub.name,
            "walk_min": round(walk, 1),
            "effective_arr_min": round(eff_arr, 1),
            "effective_dep_min": round(eff_dep, 1),
            "slack_min": round(slack, 1),
            "expected_wait_min": round(wait_min, 1),
            "status": status,
        }

    def _metrics(self, evaluated: List[Dict[str, Any]]) -> Dict[str, Any]:
        total_pax = sum(t["passengers"] for t in evaluated)
        missed = [t for t in evaluated if t["status"] == "MISSED"]
        tight = [t for t in evaluated if t["status"] == "TIGHT"]
        avg_wait = sum(t["expected_wait_min"] * t["passengers"] for t in evaluated) / max(1, total_pax)
        missed_pct = round(sum(t["passengers"] for t in missed) / max(1, total_pax) * 100, 1)
        sync_score = max(0, round(100 - missed_pct * 0.9 - len(tight) * 4 - max(0, avg_wait - 5) * 2.5))
        return {
            "total_transfer_pax": total_pax,
            "missed_connections": len(missed),
            "tight_connections": len(tight),
            "missed_pax_pct": missed_pct,
            "avg_transfer_wait_min": round(avg_wait, 2),
            "sync_score": min(100, sync_score),
        }

    def optimize_step(self) -> Dict[str, Any]:
        """Compute & apply optimal Bus/Train/Metro synchronization actions."""
        before_eval = [self._eval_transfer(tx, self.controls) for tx in self.transfers]
        before_m = self._metrics(before_eval)
        actions = []

        # 1. Enable express bay swap if any tight/missed connection exists
        if (before_m["missed_connections"] > 0 or before_m["tight_connections"] > 0) and not self.controls["express_bay_swap"]:
            self.controls["express_bay_swap"] = True
            actions.append("EXPRESS_BAY_SWAP: Moved feeder buses to priority rail/metro link bays (-1.8m walk)")

        # 2. Hold outbound Metro or Bus up to max_hold_min when incoming Rail/Metro is delayed
        max_hold = float(self.controls.get("max_hold_min", 4.0))
        for tx in self.transfers:
            ev = self._eval_transfer(tx, self.controls)
            if ev["slack_min"] < 1.0:
                needed_hold = min(max_hold, round(1.5 - ev["slack_min"], 1))
                if needed_hold > tx.get("hold_applied_min", 0.0):
                    tx["hold_applied_min"] = needed_hold
                    actions.append(
                        f"HOLD_{tx['to_mode'].upper()} ({tx['id']}): Held {tx['to_line']} by +{needed_hold}m for {tx['passengers']} pax from {tx['from_line']}"
                    )

        # 3. Phase-shift bus departures if any bus connection remains missed
        mid_eval = [self._eval_transfer(tx, self.controls) for tx in self.transfers]
        if any(t["status"] == "MISSED" and t["to_mode"] == "bus" for t in mid_eval) and not self.controls["phase_sync_active"]:
            self.controls["phase_sync_active"] = True
            actions.append("PHASE_SYNC: Shifted BMTC feeder timetable +2.0m to match Metro/Rail pulse")

        # 4. Deploy standby Bus Bridge if severe delay still threatens missed bus transfers
        mid2_eval = [self._eval_transfer(tx, self.controls) for tx in self.transfers]
        if any(t["status"] == "MISSED" and t["to_mode"] == "bus" for t in mid2_eval) and not self.controls["bus_bridge_active"]:
            self.controls["bus_bridge_active"] = True
            actions.append("BUS_BRIDGE: Deployed standby express shuttle bridge for overflow transfers")

        after_eval = [self._eval_transfer(tx, self.controls) for tx in self.transfers]
        after_m = self._metrics(after_eval)
        saved_min = max(0.0, (before_m["avg_transfer_wait_min"] - after_m["avg_transfer_wait_min"]) * after_m["total_transfer_pax"])
        self.passenger_minutes_saved += round(saved_min, 1)

        if actions:
            self._log(
                "AI_SYNC",
                f"Executed {len(actions)} sync action(s): sync score {before_m['sync_score']}% -> {after_m['sync_score']}%, saved {round(saved_min, 1)} pax-min",
            )
        return {
            "actions": actions,
            "before": before_m,
            "after": after_m,
            "saved_pax_min": round(saved_min, 1),
        }

    def step(self, dt_min: float = 1.0) -> Dict[str, Any]:
        self.sim_minute += int(round(dt_min))
        opt = None
        if self.auto_sync:
            opt = self.optimize_step()
        snap = self.snapshot()
        snap["last_optimization"] = opt
        return snap

    def toggle_control(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        for k, v in patch.items():
            if k in self.controls:
                self.controls[k] = v
            elif k == "auto_sync":
                self.auto_sync = bool(v)
        if patch.get("reset_holds"):
            for tx in self.transfers:
                tx["hold_applied_min"] = 0.0
        self._log("OPERATOR", f"Updated coordination controls: {json.dumps(patch)}")
        return self.snapshot()

    def inject_delay(self, transfer_id: str, extra_delay_min: float = 4.0) -> Dict[str, Any]:
        for tx in self.transfers:
            if tx["id"] == transfer_id:
                tx["delay_min"] = round(tx["delay_min"] + extra_delay_min, 1)
                self._log("DELAY", f"Injected +{extra_delay_min}m delay on {tx['from_line']} ({transfer_id})")
                break
        return self.snapshot()

    def snapshot(self) -> Dict[str, Any]:
        evaluated = [self._eval_transfer(tx, self.controls) for tx in self.transfers]
        metrics = self._metrics(evaluated)
        hubs_out = []
        for hid, h in HUBS.items():
            htx = [t for t in evaluated if t["hub_id"] == hid]
            missed = sum(1 for t in htx if t["status"] == "MISSED")
            tight = sum(1 for t in htx if t["status"] == "TIGHT")
            status = "DISRUPTED" if missed > 0 else "TIGHT" if tight > 0 else "SYNCED"
            hubs_out.append({
                "id": hid,
                "name": h.name,
                "modes": h.modes,
                "x": h.x,
                "y": h.y,
                "walk_min": h.walk_min,
                "status": status,
                "transfers_count": len(htx),
                "total_pax": sum(t["passengers"] for t in htx),
            })

        return {
            "sim_minute": self.sim_minute,
            "scenario": self.scenario,
            "auto_sync": self.auto_sync,
            "passenger_minutes_saved": round(self.passenger_minutes_saved, 1),
            "controls": dict(self.controls),
            "metrics": metrics,
            "hubs": hubs_out,
            "transfers": evaluated,
            "logs": self.recent_logs(20),
        }
