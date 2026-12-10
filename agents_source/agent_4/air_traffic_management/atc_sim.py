"""Deterministic traffic-prediction engine the agent's tools call.

Coordinates are a flat local grid in nautical miles centred on the airport
(x = east, y = north). Headings are degrees true, 0 = north. Aircraft fly
straight lines at constant ground speed and climb or descend toward their
target altitude at their type's typical rate. That is a deliberate
simplification for a training/simulation tool.
"""

from __future__ import annotations

import copy
import math

from atc_data import (
    AIRCRAFT_PERFORMANCE,
    CROSSWIND_CAUTION_KT,
    DEFAULT_APPROACH_SEPARATION_NM,
    MAX_TAILWIND_KT,
    RADAR_SEPARATION_NM_ENROUTE,
    RADAR_SEPARATION_NM_TERMINAL,
    TERMINAL_RADIUS_NM,
    VERTICAL_SEPARATION_FT,
    WAKE_SEPARATION_NM,
)

STEP_S = 10


def perf(ac_type: str) -> dict:
    return AIRCRAFT_PERFORMANCE.get(ac_type.upper(), AIRCRAFT_PERFORMANCE["A320"])


def normalize(ac: dict) -> dict:
    a = dict(ac)
    a["callsign"] = a["callsign"].upper()
    a.setdefault("target_altitude_ft", a["altitude_ft"])
    a.setdefault("phase", "cruise")
    a.setdefault("squawk", "2000")
    return a


def position_at(ac: dict, t_s: float) -> tuple[float, float, float]:
    h = math.radians(ac["heading"])
    dist = ac["speed_kt"] * t_s / 3600.0
    x = ac["x_nm"] + math.sin(h) * dist
    y = ac["y_nm"] + math.cos(h) * dist
    alt, tgt = ac["altitude_ft"], ac["target_altitude_ft"]
    if tgt != alt:
        p = perf(ac["type"])
        rate = p["climb_fpm"] if tgt > alt else p["descent_fpm"]
        change = min(abs(tgt - alt), rate * t_s / 60.0)
        alt = alt + change if tgt > alt else alt - change
    return x, y, alt


def required_horizontal_nm(x1: float, y1: float, x2: float, y2: float) -> float:
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    return RADAR_SEPARATION_NM_TERMINAL if math.hypot(mx, my) <= TERMINAL_RADIUS_NM else RADAR_SEPARATION_NM_ENROUTE


def detect_conflicts(aircraft: list[dict], lookahead_min: float = 10, only: str | None = None) -> list[dict]:
    """Predict losses of separation within the look-ahead window."""
    acs = [normalize(a) for a in aircraft]
    steps = int(lookahead_min * 60 / STEP_S)
    out = []
    for i in range(len(acs)):
        for j in range(i + 1, len(acs)):
            a, b = acs[i], acs[j]
            if only and only.upper() not in (a["callsign"], b["callsign"]):
                continue
            first_los, min_h, v_at_min, t_min = None, float("inf"), None, 0
            for k in range(steps + 1):
                t = k * STEP_S
                ax, ay, aa = position_at(a, t)
                bx, by, ba = position_at(b, t)
                hdist, vdist = math.hypot(ax - bx, ay - by), abs(aa - ba)
                if vdist < VERTICAL_SEPARATION_FT and hdist < min_h:
                    min_h, v_at_min, t_min = hdist, vdist, t
                if first_los is None and vdist < VERTICAL_SEPARATION_FT and \
                        hdist < required_horizontal_nm(ax, ay, bx, by):
                    first_los = t
            if first_los is not None:
                ax, ay, aa = position_at(a, 0)
                bx, by, ba = position_at(b, 0)
                out.append({
                    "pair": [a["callsign"], b["callsign"]],
                    "severity": "IMMINENT" if first_los < 180 else "PREDICTED",
                    "time_to_loss_of_separation_s": first_los,
                    "min_horizontal_nm": round(min_h, 1),
                    "vertical_ft_at_closest": round(v_at_min or 0),
                    "time_of_closest_approach_s": t_min,
                    "current_horizontal_nm": round(math.hypot(ax - bx, ay - by), 1),
                    "current_vertical_ft": round(abs(aa - ba)),
                    "required_nm": required_horizontal_nm(ax, ay, bx, by),
                })
    out.sort(key=lambda c: c["time_to_loss_of_separation_s"])
    return out


def wake_separation_nm(leader_type: str, follower_type: str) -> dict:
    lw, fw = perf(leader_type)["wake"], perf(follower_type)["wake"]
    nm = WAKE_SEPARATION_NM.get((lw, fw), DEFAULT_APPROACH_SEPARATION_NM)
    return {"leader_wake": lw, "follower_wake": fw, "required_nm": nm}


def arrival_sequence(aircraft: list[dict]) -> list[dict]:
    """First-come-first-served by ETA, then pushed back to meet wake spacing."""
    arrivals = [normalize(a) for a in aircraft if a.get("phase") == "arrival"]
    for a in arrivals:
        a["_dist"] = math.hypot(a["x_nm"], a["y_nm"])
        a["_eta_min"] = a["_dist"] / max(a["speed_kt"], 60) * 60
    # Emergencies first, then by ETA.
    arrivals.sort(key=lambda a: (a["squawk"] not in ("7700", "7600"), a["_eta_min"]))
    seq, prev = [], None
    for n, a in enumerate(arrivals, 1):
        slot = a["_eta_min"]
        spacing = None
        if prev is not None:
            spacing = wake_separation_nm(prev["type"], a["type"])
            gap_min = spacing["required_nm"] / perf(a["type"])["approach_kt"] * 60
            slot = max(slot, prev["_slot"] + gap_min)
        a["_slot"] = slot
        delay = slot - a["_eta_min"]
        seq.append({
            "number": n,
            "callsign": a["callsign"],
            "type": a["type"],
            "wake": perf(a["type"])["wake"],
            "distance_nm": round(a["_dist"], 1),
            "eta_min": round(a["_eta_min"], 1),
            "landing_slot_min": round(slot, 1),
            "delay_min": round(delay, 1),
            "spacing_behind_previous_nm": spacing["required_nm"] if spacing else None,
            "suggested_absorption": ("none" if delay < 1 else
                                     "speed reduction" if delay < 4 else
                                     "vectoring / path stretch" if delay < 8 else "holding"),
            "emergency": a["squawk"] in ("7700", "7600"),
        })
        prev = a
    return seq


def runway_wind(runways: list[dict], weather: dict) -> list[dict]:
    wd, ws = weather.get("wind_dir", 0), weather.get("wind_kt", 0)
    gust = weather.get("gust_kt", ws) or ws
    out = []
    for r in runways:
        ang = math.radians(wd - r["heading"])
        head = ws * math.cos(ang)
        cross = abs(ws * math.sin(ang))
        gust_cross = abs(gust * math.sin(ang))
        if r.get("status", "open") != "open":
            status = f"CLOSED ({r.get('status')})"
        elif head < -MAX_TAILWIND_KT:
            status = "UNUSABLE - tailwind"
        elif gust_cross > CROSSWIND_CAUTION_KT:
            status = "CAUTION - strong crosswind (check each type's limit)"
        else:
            status = "OK"
        out.append({
            "runway": r["id"], "heading": r["heading"],
            "headwind_kt": round(head, 1), "crosswind_kt": round(cross, 1),
            "gust_crosswind_kt": round(gust_cross, 1), "status": status,
        })
    out.sort(key=lambda r: (not r["status"].startswith("OK"), -r["headwind_kt"]))
    return out


def apply_instruction(ac: dict, kind: str, value: float) -> dict:
    a = copy.deepcopy(normalize(ac))
    kind = kind.lower()
    if kind == "altitude":
        a["target_altitude_ft"] = float(value)
    elif kind == "heading":
        a["heading"] = float(value) % 360
    elif kind == "speed":
        a["speed_kt"] = float(value)
    elif kind == "hold":
        # Holding approximated as near-zero ground progress for the look-ahead.
        a["speed_kt"] = 1.0
    else:
        raise ValueError("kind must be altitude, heading, speed or hold")
    return a
