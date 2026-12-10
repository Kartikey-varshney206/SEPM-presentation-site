"""Crowd Management System Agent — Digital Twin, ML Surge Predictor, Verified Action Engine & SQLite Memory."""
from __future__ import annotations

import copy
import json
import math
import sqlite3
import time
from contextlib import closing
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import joblib
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "crowd_state.db"
MODEL_PATH = BASE_DIR / "crowd_forecaster.joblib"


@dataclass
class ZoneSpec:
    id: str
    name: str
    area_sqm: float
    capacity: int
    x: float
    y: float
    kind: str  # gate | concourse | platform | bay | exit


ZONES: Dict[str, ZoneSpec] = {
    "north_gate": ZoneSpec("north_gate", "North Entry Gates", 180.0, 260, 0.22, 0.18, "gate"),
    "concourse": ZoneSpec("concourse", "Main Concourse", 420.0, 620, 0.50, 0.45, "concourse"),
    "metro_p1": ZoneSpec("metro_p1", "Metro Platform 1", 210.0, 310, 0.24, 0.78, "platform"),
    "metro_p2": ZoneSpec("metro_p2", "Metro Platform 2", 210.0, 310, 0.76, 0.78, "platform"),
    "bus_bay": ZoneSpec("bus_bay", "Bus Interchange Bay", 260.0, 360, 0.78, 0.22, "bay"),
    "south_exit": ZoneSpec("south_exit", "South Bypass Exit", 160.0, 240, 0.50, 0.88, "exit"),
}

# Directed walkway capacities (passengers / minute at nominal flow)
CORRIDORS: List[Tuple[str, str, float]] = [
    ("north_gate", "concourse", 140.0),
    ("concourse", "metro_p1", 110.0),
    ("concourse", "metro_p2", 110.0),
    ("concourse", "bus_bay", 95.0),
    ("metro_p1", "south_exit", 75.0),
    ("metro_p2", "south_exit", 75.0),
    ("bus_bay", "south_exit", 65.0),
]


def fruin_los(density_pax_sqm: float) -> Tuple[str, str]:
    """Return Fruin Level-of-Service grade (A-F) and risk tag from pax/m^2."""
    if density_pax_sqm < 0.31:
        return "A", "LOW"
    if density_pax_sqm < 0.43:
        return "B", "LOW"
    if density_pax_sqm < 0.72:
        return "C", "MODERATE"
    if density_pax_sqm < 1.08:
        return "D", "ELEVATED"
    if density_pax_sqm < 2.17:
        return "E", "HIGH"
    return "F", "CRITICAL"


def train_or_load_forecaster() -> HistGradientBoostingRegressor:
    """Train a fast, deterministic ML surge forecaster (15-min density delta) if not cached."""
    if MODEL_PATH.exists():
        try:
            return joblib.load(MODEL_PATH)
        except Exception:
            pass

    rng = np.random.default_rng(42)
    rows_x = []
    rows_y = []
    # Features: [current_density, inflow_rate, outflow_rate, train_delay_flag, event_flag, hour_sin, hour_cos]
    for _ in range(1800):
        dens = rng.uniform(0.05, 2.2)
        inflow = rng.uniform(5.0, 180.0)
        outflow = rng.uniform(5.0, 150.0)
        delay = float(rng.random() < 0.22)
        event = float(rng.random() < 0.15)
        hour = rng.uniform(0, 24)
        h_sin = math.sin(2 * math.pi * hour / 24.0)
        h_cos = math.cos(2 * math.pi * hour / 24.0)

        net_pressure = (inflow - outflow) / 220.0
        surge = 0.35 * delay + 0.42 * event + 0.08 * max(0.0, h_sin)
        damping = -0.18 * max(0.0, dens - 1.2)
        future_dens = max(0.02, min(2.8, dens + 0.55 * net_pressure + surge + damping + rng.normal(0, 0.04)))

        rows_x.append([dens, inflow, outflow, delay, event, h_sin, h_cos])
        rows_y.append(future_dens)

    model = HistGradientBoostingRegressor(max_depth=5, max_iter=80, random_state=42)
    model.fit(np.array(rows_x), np.array(rows_y))
    joblib.dump(model, MODEL_PATH)
    return model


class CrowdManagementAgent:
    """Stateful Perceive -> Forecast -> Verify -> Act -> Remember Crowd Digital Twin Agent."""

    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = Path(db_path)
        self.model = train_or_load_forecaster()
        self.autopilot = True
        self.sim_minute = 0
        self.scenario = "normal_peak"
        self.counts: Dict[str, float] = {}
        self.controls: Dict[str, Any] = {}
        self.active_events: Dict[str, Any] = {}
        self.last_risks: Dict[str, str] = {}
        self._init_db()
        self.apply_scenario("normal_peak")

    def _init_db(self) -> None:
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    sim_min INTEGER NOT NULL,
                    kind TEXT NOT NULL,
                    zone_id TEXT,
                    message TEXT NOT NULL
                )
                """
            )
            conn.commit()

    def _log(self, kind: str, message: str, zone_id: str | None = None) -> None:
        ts = time.strftime("%H:%M:%S")
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.execute(
                "INSERT INTO audit_log(ts, sim_min, kind, zone_id, message) VALUES(?, ?, ?, ?, ?)",
                (ts, self.sim_minute, kind, zone_id, message),
            )
            conn.commit()

    def recent_logs(self, limit: int = 25) -> List[Dict[str, Any]]:
        with closing(sqlite3.connect(self.db_path)) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute(
                "SELECT id, ts, sim_min, kind, zone_id, message FROM audit_log ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [dict(r) for r in rows]

    def apply_scenario(self, scenario: str) -> Dict[str, Any]:
        self.scenario = scenario
        self.sim_minute = 0
        self.controls = {
            "north_throttle": 1.0,        # 0.4..1.0 gate inflow multiplier
            "south_bypass_open": False,   # opens extra exit throughput
            "express_shuttle_active": False,
            "platform_reroute": False,    # shifts 40% concourse->p1 flow to p2
        }
        self.active_events = {"train_delay": False, "stadium_rush": False, "gate_incident": False}

        if scenario == "train_delay":
            self.counts = {
                "north_gate": 115,
                "concourse": 340,
                "metro_p1": 285,
                "metro_p2": 95,
                "bus_bay": 110,
                "south_exit": 40,
            }
            self.active_events["train_delay"] = True
            self._log("SCENARIO", "Loaded scenario: Metro Platform 1 Train Delay Surge", "metro_p1")
        elif scenario == "stadium_rush":
            self.counts = {
                "north_gate": 230,
                "concourse": 495,
                "metro_p1": 210,
                "metro_p2": 185,
                "bus_bay": 240,
                "south_exit": 95,
            }
            self.active_events["stadium_rush"] = True
            self._log("SCENARIO", "Loaded scenario: Stadium Exit Crowd Surge", "concourse")
        elif scenario == "gate_evacuation":
            self.counts = {
                "north_gate": 85,
                "concourse": 440,
                "metro_p1": 245,
                "metro_p2": 160,
                "bus_bay": 190,
                "south_exit": 140,
            }
            self.active_events["gate_incident"] = True
            self.controls["south_bypass_open"] = True
            self._log("SCENARIO", "Loaded scenario: North Gate Incident & Bypass Evacuation", "north_gate")
        else:
            self.scenario = "normal_peak"
            self.counts = {
                "north_gate": 65,
                "concourse": 190,
                "metro_p1": 105,
                "metro_p2": 90,
                "bus_bay": 85,
                "south_exit": 35,
            }
            self._log("SCENARIO", "Loaded scenario: Normal Morning Peak Commute")

        self.last_risks = {zid: self._zone_risk(zid)[1] for zid in ZONES}
        return self.snapshot()

    def _inflows_and_outflows(
        self, counts: Dict[str, float], controls: Dict[str, Any], events: Dict[str, Any]
    ) -> Tuple[Dict[str, float], Dict[str, float]]:
        inflow = {z: 0.0 for z in ZONES}
        outflow = {z: 0.0 for z in ZONES}

        # External arrivals at North Gate & Platform alightings
        base_arrivals = 125.0 if events.get("stadium_rush") else 58.0
        if events.get("gate_incident"):
            base_arrivals *= 0.45
        inflow["north_gate"] += base_arrivals * controls.get("north_throttle", 1.0)

        # Platform boarding departures (slowed during train delay)
        p1_depart = 28.0 if events.get("train_delay") else 82.0
        p2_depart = 84.0
        bus_depart = 115.0 if controls.get("express_shuttle_active") else 64.0
        exit_depart = 145.0 if controls.get("south_bypass_open") else 65.0

        outflow["metro_p1"] += min(counts["metro_p1"] * 0.45, p1_depart)
        outflow["metro_p2"] += min(counts["metro_p2"] * 0.45, p2_depart)
        outflow["bus_bay"] += min(counts["bus_bay"] * 0.45, bus_depart)
        outflow["south_exit"] += min(counts["south_exit"] * 0.6, exit_depart)

        # Internal corridor transfers
        for src, dst, cap in CORRIDORS:
            occ_ratio = min(1.4, counts[src] / max(1, ZONES[src].capacity))
            flow = cap * min(1.0, occ_ratio * 0.85)

            if src == "concourse" and dst == "metro_p1" and controls.get("platform_reroute"):
                flow *= 0.45
            if src == "concourse" and dst == "metro_p2" and controls.get("platform_reroute"):
                flow *= 1.45
            if dst == "south_exit" and controls.get("south_bypass_open"):
                flow *= 1.65

            # Back-pressure slowdown when destination is already congested
            dst_ratio = counts[dst] / max(1, ZONES[dst].capacity)
            if dst_ratio > 0.95:
                flow *= 0.45

            flow = min(flow, counts[src] * 0.35)
            outflow[src] += flow
            inflow[dst] += flow

        return inflow, outflow

    def _simulate_step(
        self, counts: Dict[str, float], controls: Dict[str, Any], events: Dict[str, Any], dt_min: float = 1.0
    ) -> Dict[str, float]:
        inflow, outflow = self._inflows_and_outflows(counts, controls, events)
        nxt = {}
        for zid, spec in ZONES.items():
            val = counts[zid] + (inflow[zid] - outflow[zid]) * dt_min
            nxt[zid] = max(0.0, min(spec.capacity * 1.45, val))
        return nxt

    def _zone_risk(self, zid: str, count_override: float | None = None) -> Tuple[str, str, float]:
        c = count_override if count_override is not None else self.counts[zid]
        dens = c / ZONES[zid].area_sqm
        los, risk = fruin_los(dens)
        return los, risk, dens

    def forecast_zones(self, horizon_steps: int = 15) -> Dict[str, Dict[str, Any]]:
        inflow, outflow = self._inflows_and_outflows(self.counts, self.controls, self.active_events)
        delay_f = float(self.active_events.get("train_delay", False))
        event_f = float(self.active_events.get("stadium_rush", False))
        hour = (8.5 + self.sim_minute / 60.0) % 24.0
        h_sin = math.sin(2 * math.pi * hour / 24.0)
        h_cos = math.cos(2 * math.pi * hour / 24.0)

        out = {}
        for zid, spec in ZONES.items():
            cur_dens = self.counts[zid] / spec.area_sqm
            X = np.array([[cur_dens, inflow[zid], outflow[zid], delay_f, event_f, h_sin, h_cos]])
            pred_dens = float(self.model.predict(X)[0])
            pred_los, pred_risk = fruin_los(pred_dens)
            out[zid] = {
                "current_density": round(cur_dens, 3),
                "predicted_15m_density": round(pred_dens, 3),
                "predicted_los": pred_los,
                "predicted_risk": pred_risk,
            }
        return out

    def verify_and_pick_action(self) -> Optional[Dict[str, Any]]:
        """Simulate candidate interventions for 8 minutes and pick the best verified reduction."""
        def peak_density(cnts: Dict[str, float]) -> float:
            return max(cnts[z] / ZONES[z].area_sqm for z in ZONES)

        def rollout(ctrl_patch: Dict[str, Any]) -> float:
            sim_c = dict(self.counts)
            sim_ctrl = {**self.controls, **ctrl_patch}
            for _ in range(8):
                sim_c = self._simulate_step(sim_c, sim_ctrl, self.active_events, dt_min=1.0)
            return peak_density(sim_c)

        baseline_peak = rollout({})
        if baseline_peak < 0.78:
            return None

        candidates = [
            (
                "OPEN_SOUTH_BYPASS",
                {"south_bypass_open": True},
                "Open South Bypass Exit gates (+65% egress capacity)",
            ),
            (
                "THROTTLE_NORTH_GATES",
                {"north_throttle": 0.55},
                "Throttle North Entry turnstiles to 55% inflow",
            ),
            (
                "DISPATCH_EXPRESS_SHUTTLE",
                {"express_shuttle_active": True},
                "Dispatch Express Shuttle Buses (+80% bus bay clearance)",
            ),
            (
                "REROUTE_PLATFORM_2",
                {"platform_reroute": True},
                "Redirect 55% of Metro Platform 1 passengers to Platform 2",
            ),
            (
                "COMBINED_SURGE_PROTOCOL",
                {"south_bypass_open": True, "north_throttle": 0.6, "express_shuttle_active": True, "platform_reroute": True},
                "Activate Combined Surge Protocol (bypass + turnstile throttle + shuttle + platform reroute)",
            ),
        ]

        best = None
        for code, patch, desc in candidates:
            # Skip already-active single actions
            if all(self.controls.get(k) == v for k, v in patch.items()):
                continue
            projected_peak = rollout(patch)
            improvement = baseline_peak - projected_peak
            if improvement > 0.03 and (best is None or projected_peak < best["projected_peak"]):
                best = {
                    "action": code,
                    "patch": patch,
                    "description": desc,
                    "baseline_peak": round(baseline_peak, 3),
                    "projected_peak": round(projected_peak, 3),
                    "reduction_pct": round((improvement / max(0.01, baseline_peak)) * 100, 1),
                }
        return best

    def step(self, dt_min: float = 1.0) -> Dict[str, Any]:
        self.sim_minute += int(round(dt_min))
        self.counts = self._simulate_step(self.counts, self.controls, self.active_events, dt_min=dt_min)

        # Memory check: detect risk escalations between ticks
        for zid in ZONES:
            _, cur_risk, dens = self._zone_risk(zid)
            prev_risk = self.last_risks.get(zid, "LOW")
            order = ["LOW", "MODERATE", "ELEVATED", "HIGH", "CRITICAL"]
            if order.index(cur_risk) > order.index(prev_risk) and cur_risk in ("ELEVATED", "HIGH", "CRITICAL"):
                self._log("ESCALATION", f"{ZONES[zid].name} escalated {prev_risk} -> {cur_risk} ({dens:.2f} pax/m2)", zid)
            self.last_risks[zid] = cur_risk

        # Autopilot: verify and execute optimal intervention if overcrowding predicted
        chosen = None
        if self.autopilot:
            chosen = self.verify_and_pick_action()
            if chosen:
                self.controls.update(chosen["patch"])
                self._log(
                    "VERIFIED_ACTION",
                    f"[{chosen['action']}] {chosen['description']} (verified peak {chosen['baseline_peak']} -> {chosen['projected_peak']} pax/m2, -{chosen['reduction_pct']}%)",
                )

        snap = self.snapshot()
        snap["last_action"] = chosen
        return snap

    def inject_vision_count(self, zone_id: str, detected_people: int) -> Dict[str, Any]:
        if zone_id not in ZONES:
            raise ValueError(f"Unknown zone: {zone_id}")
        # Blend or update zone count with CV-detected headcount scaled to zone area
        self.counts[zone_id] = float(min(ZONES[zone_id].capacity * 1.45, max(0, detected_people)))
        _, risk, dens = self._zone_risk(zone_id)
        self._log("VISION_FEED", f"CV detector updated {ZONES[zone_id].name}: {detected_people} pax ({dens:.2f} pax/m2, {risk})", zone_id)
        return self.snapshot()

    def toggle_control(self, patch: Dict[str, Any]) -> Dict[str, Any]:
        for k, v in patch.items():
            if k in self.controls:
                self.controls[k] = v
            elif k == "autopilot":
                self.autopilot = bool(v)
            elif k in self.active_events:
                self.active_events[k] = bool(v)
        self._log("OPERATOR", f"Updated controls: {json.dumps(patch)}")
        return self.snapshot()

    def snapshot(self) -> Dict[str, Any]:
        forecasts = self.forecast_zones()
        zones_out = []
        total_pax = 0
        max_dens = 0.0
        for zid, spec in ZONES.items():
            cnt = round(self.counts[zid])
            total_pax += cnt
            los, risk, dens = self._zone_risk(zid)
            max_dens = max(max_dens, dens)
            zones_out.append({
                "id": zid,
                "name": spec.name,
                "kind": spec.kind,
                "area_sqm": spec.area_sqm,
                "capacity": spec.capacity,
                "x": spec.x,
                "y": spec.y,
                "count": cnt,
                "occupancy_pct": round(cnt / spec.capacity * 100, 1),
                "density": round(dens, 3),
                "los": los,
                "risk": risk,
                "forecast_15m_density": forecasts[zid]["predicted_15m_density"],
                "forecast_15m_los": forecasts[zid]["predicted_los"],
            })

        overall_los, overall_risk = fruin_los(max_dens)
        return {
            "sim_minute": self.sim_minute,
            "scenario": self.scenario,
            "autopilot": self.autopilot,
            "total_passengers": total_pax,
            "peak_density": round(max_dens, 3),
            "overall_los": overall_los,
            "overall_risk": overall_risk,
            "controls": dict(self.controls),
            "active_events": dict(self.active_events),
            "corridors": [{"from": a, "to": b, "cap": c} for a, b, c in CORRIDORS],
            "zones": zones_out,
            "logs": self.recent_logs(20),
        }
