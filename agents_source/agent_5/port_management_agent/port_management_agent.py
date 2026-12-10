#!/usr/bin/env python3
"""
PORT MANAGEMENT AI AGENT
A standalone, dependency-free port operations planning and decision-support agent.

Capabilities
------------
1. Vessel call scheduling: assigns berth windows using vessel ETA, service time,
   berth compatibility, berth length/draft limits, and berth availability.
2. Berth planning: selects a feasible berth and avoids overlapping occupancy.
3. Yard capacity planning: checks storage capacity and allocates cargo blocks.
4. Equipment planning: allocates available cranes, RTGs, reach stackers, and
   other equipment against vessel and yard tasks.
5. Truck gate planning: schedules truck appointments against gate capacity.
6. Operational KPI reporting: berth utilization, vessel waiting time, equipment
   utilization, yard utilization, and late/unscheduled work.
7. Exception reporting: explains infeasible calls and suggests practical actions.

This is a planning heuristic, not a live Port Community System, terminal
operating system, navigational system, or safety-certified decision engine.
It does not connect to AIS, VTS, customs, shipping lines, or live port systems.
All timestamps must be ISO-8601 strings, preferably with UTC offset, e.g.
2026-12-10T08:00:00+00:00. Keep all times in the same timezone.

Run:
    python port_management_agent.py
    python port_management_agent.py --demo
    python port_management_agent.py --input port_data.json --output port_plan.json

Input JSON structure:
{
  "port": {
    "name": "Example Port",
    "planning_start": "2026-12-10T00:00:00+00:00",
    "planning_end": "2026-12-11T00:00:00+00:00",
    "yard_capacity_teu": 10000,
    "gate_trucks_per_hour": 30
  },
  "berths": [
    {"id":"B1","length_m":350,"max_draft_m":14,"cranes":3,
     "allowed_types":["container"],"available_from":"2026-12-10T00:00:00+00:00",
     "available_until":"2026-12-11T00:00:00+00:00"}
  ],
  "equipment": [
    {"id":"QC-1","type":"quay_crane","count":1,"available":true}
  ],
  "vessels": [
    {"id":"V-001","name":"Example Vessel","type":"container",
     "eta":"2026-12-10T04:00:00+00:00","length_m":300,"draft_m":12,
     "service_hours":8,"cranes_required":2,"priority":4,
     "cargo_teu":500,"yard_block":"A","trucks":80}
  ]
}

Fields not supplied use documented defaults. Dimensions are metres, time is
hours, yard capacity is TEU, and truck demand is number of trucks.
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Sequence, Tuple


def parse_time(value: str, field: str) -> datetime:
    if not value:
        raise ValueError(f"{field} is required.")
    try:
        result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field} must be an ISO-8601 timestamp: {value}") from exc
    if result.tzinfo is None:
        raise ValueError(f"{field} must include a timezone offset, e.g. +00:00.")
    return result


def hours_between(start: datetime, end: datetime) -> float:
    return (end - start).total_seconds() / 3600.0


@dataclass
class Port:
    name: str
    planning_start: datetime
    planning_end: datetime
    yard_capacity_teu: float
    gate_trucks_per_hour: float

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Port":
        start = parse_time(d.get("planning_start", ""), "port.planning_start")
        end = parse_time(d.get("planning_end", ""), "port.planning_end")
        if end <= start:
            raise ValueError("port.planning_end must be after planning_start.")
        capacity = float(d.get("yard_capacity_teu", 0))
        gate_rate = float(d.get("gate_trucks_per_hour", 0))
        if capacity <= 0 or gate_rate <= 0:
            raise ValueError("yard_capacity_teu and gate_trucks_per_hour must be positive.")
        return cls(str(d.get("name", "Port")), start, end, capacity, gate_rate)


@dataclass
class Berth:
    id: str
    length_m: float
    max_draft_m: float
    cranes: int
    allowed_types: Tuple[str, ...]
    available_from: datetime
    available_until: datetime

    @classmethod
    def from_dict(cls, d: Dict[str, Any], port: Port) -> "Berth":
        start = parse_time(d.get("available_from", port.planning_start.isoformat()),
                           f"berth {d.get('id', '?')} available_from")
        end = parse_time(d.get("available_until", port.planning_end.isoformat()),
                         f"berth {d.get('id', '?')} available_until")
        obj = cls(
            str(d["id"]), float(d["length_m"]), float(d["max_draft_m"]),
            int(d.get("cranes", 0)),
            tuple(str(x).lower() for x in d.get("allowed_types", [])),
            start, end
        )
        if min(obj.length_m, obj.max_draft_m) <= 0 or obj.cranes < 0 or end <= start:
            raise ValueError(f"Invalid berth definition: {obj.id}")
        return obj


@dataclass
class Equipment:
    id: str
    type: str
    count: int
    available: bool

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Equipment":
        count = int(d.get("count", 1))
        if count < 0:
            raise ValueError(f"Equipment {d.get('id', '?')} count cannot be negative.")
        return cls(str(d["id"]), str(d["type"]).lower(), count,
                   bool(d.get("available", True)))


@dataclass
class Vessel:
    id: str
    name: str
    type: str
    eta: datetime
    length_m: float
    draft_m: float
    service_hours: float
    cranes_required: int
    priority: int
    cargo_teu: float
    yard_block: str
    trucks: int

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "Vessel":
        obj = cls(
            str(d["id"]), str(d.get("name", d["id"])),
            str(d.get("type", "general")).lower(),
            parse_time(d.get("eta", ""), f"vessel {d.get('id', '?')} eta"),
            float(d["length_m"]), float(d["draft_m"]),
            float(d.get("service_hours", 6)), int(d.get("cranes_required", 0)),
            int(d.get("priority", 3)), float(d.get("cargo_teu", 0)),
            str(d.get("yard_block", "UNASSIGNED")), int(d.get("trucks", 0))
        )
        if min(obj.length_m, obj.draft_m, obj.service_hours) <= 0:
            raise ValueError(f"Vessel {obj.id}: length, draft and service_hours must be positive.")
        if obj.cranes_required < 0 or obj.cargo_teu < 0 or obj.trucks < 0:
            raise ValueError(f"Vessel {obj.id}: crane, cargo and truck quantities cannot be negative.")
        return obj


class PortManagementAgent:
    """Port call, berth, yard, equipment and gate planning agent."""

    def __init__(self, port: Port, berths: Sequence[Berth],
                 equipment: Sequence[Equipment]):
        self.port = port
        self.berths = list(berths)
        self.equipment = list(equipment)
        self.berth_bookings: Dict[str, List[Dict[str, Any]]] = {
            b.id: [] for b in self.berths
        }

    def _berth_compatibility(self, vessel: Vessel, berth: Berth) -> Tuple[bool, str]:
        if vessel.length_m > berth.length_m:
            return False, "vessel exceeds berth maximum length"
        if vessel.draft_m > berth.max_draft_m:
            return False, "vessel draft exceeds berth limit"
        if berth.allowed_types and vessel.type not in berth.allowed_types:
            return False, "vessel type is not permitted at this berth"
        if vessel.cranes_required > berth.cranes:
            return False, "berth does not have enough crane capacity"
        return True, "compatible"

    def _earliest_slot(self, vessel: Vessel, berth: Berth) -> Optional[Tuple[datetime, datetime]]:
        start = max(vessel.eta, self.port.planning_start, berth.available_from)
        latest_end = min(self.port.planning_end, berth.available_until)
        duration = timedelta(hours=vessel.service_hours)
        bookings = sorted(self.berth_bookings[berth.id], key=lambda x: x["start"])
        for booking in bookings:
            if start + duration <= booking["start"]:
                break
            if start < booking["end"] and start + duration > booking["start"]:
                start = booking["end"]
        end = start + duration
        if end > latest_end:
            return None
        return start, end

    def _equipment_capacity(self, equipment_type: str) -> int:
        return sum(e.count for e in self.equipment
                   if e.type == equipment_type and e.available)

    def _equipment_check(self, vessel: Vessel) -> Tuple[bool, str]:
        # Berth crane count is checked separately. Additional terminal resources
        # are treated as optional pools if present in the input.
        required = {
            "yard_equipment": 1 if vessel.cargo_teu > 0 else 0,
            "tug": 1,
        }
        for kind, amount in required.items():
            configured = [e for e in self.equipment if e.type == kind]
            if configured and self._equipment_capacity(kind) < amount:
                return False, f"insufficient available {kind} equipment"
        return True, "equipment screening passed"

    def _yard_plan(self, vessels: Sequence[Vessel]) -> Dict[str, Any]:
        total = sum(v.cargo_teu for v in vessels)
        capacity = self.port.yard_capacity_teu
        # Allocate blocks as workload labels. Capacity is a total planning
        # ceiling; detailed slot-level yard stacking is outside this model.
        allocations = []
        remaining = capacity
        for v in sorted(vessels, key=lambda x: (-x.priority, x.eta)):
            accepted = min(v.cargo_teu, max(0.0, remaining))
            remaining -= accepted
            allocations.append({
                "vessel_id": v.id,
                "yard_block": v.yard_block,
                "requested_teu": v.cargo_teu,
                "planned_teu": accepted,
                "unallocated_teu": max(0.0, v.cargo_teu - accepted),
                "status": "allocated" if accepted >= v.cargo_teu else "capacity_limited",
            })
        return {
            "capacity_teu": capacity,
            "planned_teu": min(total, capacity),
            "utilization_percent": round(min(total, capacity) / capacity * 100, 2),
            "remaining_teu": max(0.0, capacity - total),
            "allocations": allocations,
        }

    def _gate_plan(self, vessels: Sequence[Vessel]) -> Dict[str, Any]:
        rate = self.port.gate_trucks_per_hour
        result = []
        for v in vessels:
            hours_needed = v.trucks / rate
            result.append({
                "vessel_id": v.id,
                "trucks": v.trucks,
                "gate_capacity_per_hour": rate,
                "estimated_gate_processing_hours": round(hours_needed, 2),
                "screening": "within one-hour capacity" if v.trucks <= rate else
                             "requires appointment spreading across multiple hours",
            })
        return {"gate_trucks_per_hour": rate, "vessel_gate_plans": result}

    def plan(self, vessels: Sequence[Vessel]) -> Dict[str, Any]:
        if not vessels:
            raise ValueError("At least one vessel is required.")
        # Priority first, then ETA. Priority is 1-5; 5 is highest.
        ordered = sorted(vessels, key=lambda v: (-v.priority, v.eta))
        schedules: List[Dict[str, Any]] = []
        exceptions: List[Dict[str, Any]] = []
        for vessel in ordered:
            candidates = []
            reasons = []
            for berth in self.berths:
                compatible, reason = self._berth_compatibility(vessel, berth)
                if not compatible:
                    reasons.append(f"{berth.id}: {reason}")
                    continue
                slot = self._earliest_slot(vessel, berth)
                if slot is None:
                    reasons.append(f"{berth.id}: no free window within planning horizon")
                    continue
                start, end = slot
                # Prefer earlier service completion, then lower crane surplus
                # (avoid tying up an unnecessarily large berth).
                score = (end, berth.cranes - vessel.cranes_required, berth.length_m)
                candidates.append((score, berth, start, end))
            equipment_ok, equipment_reason = self._equipment_check(vessel)
            if not candidates:
                exceptions.append({
                    "vessel_id": vessel.id,
                    "status": "unscheduled",
                    "reason": "; ".join(reasons) if reasons else "no compatible berth configured",
                    "recommendation": "Review berth compatibility, planning horizon, vessel ETA, or service duration.",
                })
                continue
            if not equipment_ok:
                exceptions.append({
                    "vessel_id": vessel.id,
                    "status": "equipment_constraint",
                    "reason": equipment_reason,
                    "recommendation": "Reassign or add the required equipment before confirming the call.",
                })
                continue
            _, berth, start, end = min(candidates, key=lambda x: x[0])
            self.berth_bookings[berth.id].append({
                "vessel_id": vessel.id, "start": start, "end": end
            })
            waiting = max(0.0, hours_between(vessel.eta, start))
            schedules.append({
                "vessel_id": vessel.id,
                "vessel_name": vessel.name,
                "vessel_type": vessel.type,
                "berth_id": berth.id,
                "eta": vessel.eta.isoformat(),
                "berth_start": start.isoformat(),
                "berth_end": end.isoformat(),
                "service_hours": vessel.service_hours,
                "waiting_hours": round(waiting, 2),
                "cranes_assigned": vessel.cranes_required,
                "cargo_teu": vessel.cargo_teu,
                "priority": vessel.priority,
                "equipment_status": equipment_reason,
            })

        yard = self._yard_plan(vessels)
        gate = self._gate_plan(vessels)
        total_service = sum(x["service_hours"] for x in schedules)
        total_wait = sum(x["waiting_hours"] for x in schedules)
        occupied = sum(
            hours_between(b["start"], b["end"])
            for bookings in self.berth_bookings.values() for b in bookings
        )
        horizon = hours_between(self.port.planning_start, self.port.planning_end)
        berth_hours = horizon * max(1, len(self.berths))
        return {
            "agent": "Port Management AI Agent",
            "port": {
                "name": self.port.name,
                "planning_start": self.port.planning_start.isoformat(),
                "planning_end": self.port.planning_end.isoformat(),
            },
            "status": "complete" if not exceptions and yard["remaining_teu"] >= 0
                      and all(a["unallocated_teu"] == 0 for a in yard["allocations"])
                      else "partial",
            "vessel_schedule": sorted(schedules, key=lambda x: x["berth_start"]),
            "berth_plan": {
                berth_id: [
                    {"vessel_id": b["vessel_id"], "start": b["start"].isoformat(),
                     "end": b["end"].isoformat()}
                    for b in sorted(bookings, key=lambda x: x["start"])
                ]
                for berth_id, bookings in self.berth_bookings.items()
            },
            "yard_plan": yard,
            "gate_plan": gate,
            "equipment_inventory": [asdict(e) for e in self.equipment],
            "kpis": {
                "vessels_scheduled": len(schedules),
                "vessels_unscheduled_or_constrained": len(exceptions),
                "total_service_hours": round(total_service, 2),
                "total_vessel_waiting_hours": round(total_wait, 2),
                "average_waiting_hours": round(total_wait / len(schedules), 2) if schedules else 0,
                "berth_occupancy_percent": round(occupied / berth_hours * 100, 2)
                    if berth_hours > 0 else 0,
                "yard_utilization_percent": yard["utilization_percent"],
            },
            "exceptions": exceptions,
            "operational_recommendations": self._recommendations(schedules, exceptions, yard, gate),
            "limitations": [
                "Heuristic schedule; confirm against live traffic, pilotage, tides, weather and port rules.",
                "No live AIS, VTS, customs, shipping-line, terminal or Port Community System integration.",
                "Yard planning is aggregate TEU capacity allocation, not a physical slot or stack plan.",
                "Equipment checks are simplified resource screens, not time-phased dispatch optimization.",
                "Gate calculations are capacity estimates; use appointments and actual arrival profiles.",
                "Validate all safety, labor, environmental, security and regulatory constraints with port authorities.",
            ],
        }

    @staticmethod
    def _recommendations(schedules: List[Dict[str, Any]],
                         exceptions: List[Dict[str, Any]],
                         yard: Dict[str, Any],
                         gate: Dict[str, Any]) -> List[str]:
        tips = []
        if schedules:
            avg_wait = sum(x["waiting_hours"] for x in schedules) / len(schedules)
            if avg_wait > 2:
                tips.append("High vessel waiting time: review berth sequencing, service durations and ETA reliability.")
            else:
                tips.append("Vessel waiting time is within the planning heuristic's low-wait range.")
        if exceptions:
            tips.append("Resolve unscheduled vessel calls before publishing the berth window plan.")
        if any(a["unallocated_teu"] > 0 for a in yard["allocations"]):
            tips.append("Yard demand exceeds available capacity: arrange off-dock storage, evacuation, or revised discharge sequencing.")
        if any("multiple hours" in x["screening"] for x in gate["vessel_gate_plans"]):
            tips.append("Spread truck appointments across time slots to avoid gate surges.")
        if not tips:
            tips.append("No major planning exceptions were identified in the supplied data.")
        return tips


def demo_data() -> Tuple[Port, List[Berth], List[Equipment], List[Vessel]]:
    port = Port.from_dict({
        "name": "Demo International Port",
        "planning_start": "2026-12-10T00:00:00+00:00",
        "planning_end": "2026-12-12T00:00:00+00:00",
        "yard_capacity_teu": 6000,
        "gate_trucks_per_hour": 35,
    })
    berths = [
        Berth.from_dict({
            "id": "B1", "length_m": 360, "max_draft_m": 15,
            "cranes": 4, "allowed_types": ["container"]
        }, port),
        Berth.from_dict({
            "id": "B2", "length_m": 280, "max_draft_m": 11,
            "cranes": 2, "allowed_types": ["container", "general"]
        }, port),
        Berth.from_dict({
            "id": "B3", "length_m": 220, "max_draft_m": 9,
            "cranes": 0, "allowed_types": ["bulk", "general"]
        }, port),
    ]
    equipment = [
        Equipment("TUG-01", "tug", 2, True),
        Equipment("YARD-01", "yard_equipment", 4, True),
        Equipment("RTG-01", "rtg", 3, True),
        Equipment("QC-POOL", "quay_crane", 6, True),
    ]
    vessels = [
        Vessel.from_dict({
            "id": "VESSEL-101", "name": "Pacific Trader", "type": "container",
            "eta": "2026-12-10T03:00:00+00:00", "length_m": 330, "draft_m": 13,
            "service_hours": 10, "cranes_required": 3, "priority": 5,
            "cargo_teu": 1800, "yard_block": "A1", "trucks": 420
        }),
        Vessel.from_dict({
            "id": "VESSEL-102", "name": "Coastal Express", "type": "container",
            "eta": "2026-12-10T06:00:00+00:00", "length_m": 250, "draft_m": 10,
            "service_hours": 7, "cranes_required": 2, "priority": 4,
            "cargo_teu": 900, "yard_block": "B2", "trucks": 180
        }),
        Vessel.from_dict({
            "id": "VESSEL-103", "name": "Bulk Horizon", "type": "bulk",
            "eta": "2026-12-10T08:00:00+00:00", "length_m": 200, "draft_m": 8,
            "service_hours": 12, "cranes_required": 0, "priority": 3,
            "cargo_teu": 0, "yard_block": "BULK", "trucks": 0
        }),
    ]
    return port, berths, equipment, vessels


def load_input(path: str) -> Tuple[Port, List[Berth], List[Equipment], List[Vessel]]:
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    port = Port.from_dict(data["port"])
    berths = [Berth.from_dict(x, port) for x in data.get("berths", [])]
    equipment = [Equipment.from_dict(x) for x in data.get("equipment", [])]
    vessels = [Vessel.from_dict(x) for x in data.get("vessels", [])]
    if not berths:
        raise ValueError("Input must define at least one berth.")
    if not vessels:
        raise ValueError("Input must define at least one vessel.")
    return port, berths, equipment, vessels


def print_report(report: Dict[str, Any]) -> None:
    print("\n" + "=" * 72)
    print("PORT MANAGEMENT AI AGENT — OPERATIONS PLAN")
    print("=" * 72)
    print(f"Port       : {report['port']['name']}")
    print(f"Status     : {report['status'].upper()}")
    k = report["kpis"]
    print(f"Scheduled  : {k['vessels_scheduled']}")
    print(f"Exceptions : {k['vessels_unscheduled_or_constrained']}")
    print(f"Avg wait   : {k['average_waiting_hours']} hours")
    print(f"Berth use  : {k['berth_occupancy_percent']}%")
    print(f"Yard use   : {k['yard_utilization_percent']}%")
    print("\nVESSEL SCHEDULE")
    print("-" * 72)
    for x in report["vessel_schedule"]:
        print(f"{x['vessel_id']} | {x['berth_id']} | {x['berth_start']} -> {x['berth_end']} "
              f"| wait {x['waiting_hours']}h | cranes {x['cranes_assigned']}")
    if report["exceptions"]:
        print("\nEXCEPTIONS")
        for x in report["exceptions"]:
            print(f"{x['vessel_id']}: {x['status']} — {x['reason']}")
            print(f"  Action: {x['recommendation']}")
    print("\nRECOMMENDATIONS")
    for item in report["operational_recommendations"]:
        print(f"- {item}")
    print("\nLIMITATIONS")
    for item in report["limitations"]:
        print(f"- {item}")
    print("=" * 72 + "\n")


def interactive() -> None:
    print("Port Management AI Agent")
    print("Type 'demo' to run a sample port operations plan, or 'exit' to quit.")
    while True:
        try:
            command = input("\n port-agent> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            return
        if command in ("exit", "quit"):
            return
        if command == "demo":
            port, berths, equipment, vessels = demo_data()
            report = PortManagementAgent(port, berths, equipment).plan(vessels)
            print_report(report)
        elif command:
            print("Use --demo or --input port_data.json. Type 'demo' for a sample.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Plan port and terminal operations.")
    parser.add_argument("--input", help="Path to port operations JSON input.")
    parser.add_argument("--output", help="Optional path to save plan JSON.")
    parser.add_argument("--demo", action="store_true", help="Run sample port plan.")
    args = parser.parse_args()
    if not args.input and not args.demo:
        interactive()
        return 0
    try:
        if args.demo:
            port, berths, equipment, vessels = demo_data()
        else:
            port, berths, equipment, vessels = load_input(args.input)
        report = PortManagementAgent(port, berths, equipment).plan(vessels)
        print_report(report)
        if args.output:
            with open(args.output, "w", encoding="utf-8") as f:
                json.dump(report, f, indent=2)
            print(f"JSON plan saved to: {args.output}")
        return 0
    except (ValueError, KeyError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
