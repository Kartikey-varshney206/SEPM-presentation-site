#!/usr/bin/env python3
"""
AI Agent in Aviation: Flight Scheduling Optimization Agent
==========================================================
Agent Name    : Flight Scheduling Agent
Main Function : Optimizes flight schedules (aircraft assignment, crew pairing,
                departure slot allocation, and real-time disruption recovery)

Zero external dependencies (Python 3.10+ standard library only).

Usage:
    python3 flight_scheduling_agent.py          # Run optimization & disruption demo
    python3 flight_scheduling_agent.py --test   # Run automated verification suite
"""

from __future__ import annotations

import argparse
import math
import random
from collections import defaultdict
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple


# ---------------------------------------------------------------------------
# Time & Utility Helpers
# ---------------------------------------------------------------------------

def format_time(minutes: int) -> str:
    """Format minutes since 00:00 as HH:MM (or +Nd HH:MM if past midnight)."""
    if minutes < 0:
        raise ValueError(f"Time in minutes cannot be negative: {minutes}")
    days, rem = divmod(minutes, 1440)
    hours, mins = divmod(rem, 60)
    if days > 0:
        return f"+{days}d {hours:02d}:{mins:02d}"
    return f"{hours:02d}:{mins:02d}"


def parse_time(hhmm: str) -> int:
    """Parse 'HH:MM' into minutes since 00:00."""
    parts = hhmm.strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"Invalid time format '{hhmm}', expected HH:MM")
    hours, mins = int(parts[0]), int(parts[1])
    if not (0 <= hours <= 47 and 0 <= mins <= 59):
        raise ValueError(f"Time out of valid range: '{hhmm}'")
    return hours * 60 + mins


# ---------------------------------------------------------------------------
# Domain Models (Aviation Environment)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Airport:
    code: str
    name: str
    max_ops_per_hour: int = 12       # Combined departures + arrivals per hour
    min_turnaround_min: int = 45     # Minimum ground turnaround time (minutes)


@dataclass(frozen=True)
class Aircraft:
    tail_number: str
    model: str
    seat_capacity: int
    max_range_km: int
    base_airport: str
    available_from: int              # Minutes since 00:00
    operating_cost_per_hour: float   # USD per block hour
    is_grounded: bool = False


@dataclass(frozen=True)
class Crew:
    crew_id: str
    qualified_models: Tuple[str, ...]
    base_airport: str
    available_from: int              # Minutes since 00:00
    max_duty_minutes: int = 600      # 10-hour maximum flight duty period (FDP)
    min_turnaround_min: int = 35     # Minimum crew connection buffer


@dataclass(frozen=True)
class FlightRequest:
    flight_id: str
    origin: str
    destination: str
    scheduled_dep: int               # Planned departure (minutes since 00:00)
    duration_min: int                # Block time in minutes
    distance_km: int
    passenger_demand: int
    priority: int = 1                # 1 = standard, 2 = high, 3 = critical/hub


@dataclass(frozen=True)
class Disruption:
    """Represents a real-time operational disruption."""
    kind: str                        # "aircraft_grounded" | "airport_delay" | "slot_reduction"
    target: str                      # tail_number or airport code
    start_time: int = 0
    end_time: int = 1440
    delay_minutes: int = 0
    new_max_ops_per_hour: Optional[int] = None
    description: str = ""


@dataclass
class ScheduledFlight:
    flight: FlightRequest
    aircraft_id: str
    crew_id: str
    actual_dep: int
    actual_arr: int
    delay_min: int
    operating_cost: float
    ferry_required: bool = False
    ferry_cost: float = 0.0
    unmet_passengers: int = 0


@dataclass
class ScheduleSolution:
    assignments: List[ScheduledFlight]
    unassigned: List[Tuple[FlightRequest, str]]
    objective_score: float
    total_delay_min: int
    total_cost: float
    on_time_rate: float
    ferry_legs: int
    unmet_passengers: int


@dataclass
class OptimizationWeights:
    """Multi-objective cost weights used by the agent's objective function."""
    delay_per_min: float = 45.0           # Weighted by flight priority
    passenger_delay_per_min: float = 0.35
    operating_cost_weight: float = 1.0
    ferry_penalty: float = 2500.0
    unmet_passenger_penalty: float = 180.0
    unassigned_flight_penalty: float = 500_000.0


# ---------------------------------------------------------------------------
# Flight Scheduling AI Agent
# ---------------------------------------------------------------------------

class FlightSchedulingAgent:
    """
    Autonomous AI Agent for Aviation Flight Scheduling.

    Architecture (Sense -> Reason/Optimize -> Act -> Verify):
      1. perceive()          : Ingests fleet, crew, airport, flight, and disruption state.
      2. optimize_schedule() : Main function — constructs and iteratively improves a
                               constraint-feasible schedule via Guided Simulated Annealing.
      3. handle_disruption() : Reacts to real-time disruptions and re-optimizes the network.
      4. validate_schedule() : Independently audits every aviation hard constraint.
    """

    def __init__(
        self,
        airports: List[Airport],
        fleet: List[Aircraft],
        crews: List[Crew],
        flights: List[FlightRequest],
        route_durations: Optional[Dict[Tuple[str, str], int]] = None,
        weights: Optional[OptimizationWeights] = None,
        seed: int = 42,
    ) -> None:
        self.airports: Dict[str, Airport] = {a.code: a for a in airports}
        self.fleet: Dict[str, Aircraft] = {ac.tail_number: ac for ac in fleet}
        self.crews: Dict[str, Crew] = {c.crew_id: c for c in crews}
        self.flights: List[FlightRequest] = list(flights)
        self.weights: OptimizationWeights = weights or OptimizationWeights()
        self.seed: int = seed
        self.active_disruptions: List[Disruption] = []
        self.current_schedule: Optional[ScheduleSolution] = None

        # Precompute symmetric route durations (for ferry / deadhead estimation)
        self.route_durations: Dict[Tuple[str, str], int] = dict(route_durations or {})
        for fl in self.flights:
            self.route_durations.setdefault((fl.origin, fl.destination), fl.duration_min)
            self.route_durations.setdefault((fl.destination, fl.origin), fl.duration_min)

        self._validate_inputs()

    def _validate_inputs(self) -> None:
        """Sanity-check domain references before optimization starts."""
        for fl in self.flights:
            if fl.origin not in self.airports:
                raise ValueError(f"Unknown origin airport '{fl.origin}' for flight {fl.flight_id}")
            if fl.destination not in self.airports:
                raise ValueError(f"Unknown destination airport '{fl.destination}' for flight {fl.flight_id}")
            if fl.duration_min <= 0:
                raise ValueError(f"Flight {fl.flight_id} must have positive duration")
            if fl.distance_km <= 0:
                raise ValueError(f"Flight {fl.flight_id} must have positive distance")

        for ac in self.fleet.values():
            if ac.base_airport not in self.airports:
                raise ValueError(f"Unknown base airport '{ac.base_airport}' for aircraft {ac.tail_number}")

        for cr in self.crews.values():
            if cr.base_airport not in self.airports:
                raise ValueError(f"Unknown base airport '{cr.base_airport}' for crew {cr.crew_id}")

    # ------------------------------------------------------------------
    # 1. PERCEIVE
    # ------------------------------------------------------------------

    def perceive(self) -> Dict[str, object]:
        """Inspect the current operational environment and summarize state."""
        available_aircraft = [ac.tail_number for ac in self.fleet.values() if not ac.is_grounded]
        grounded_aircraft = [ac.tail_number for ac in self.fleet.values() if ac.is_grounded]
        return {
            "airports": len(self.airports),
            "total_flights": len(self.flights),
            "available_aircraft": available_aircraft,
            "grounded_aircraft": grounded_aircraft,
            "total_crews": len(self.crews),
            "active_disruptions": len(self.active_disruptions),
        }

    # ------------------------------------------------------------------
    # Internal Operational Helpers
    # ------------------------------------------------------------------

    def _ferry_duration(self, origin: str, destination: str) -> int:
        if origin == destination:
            return 0
        return self.route_durations.get((origin, destination), 90)

    def _effective_slot_limit(self, airport_code: str, hour_bucket: int) -> int:
        limit = self.airports[airport_code].max_ops_per_hour
        bucket_start = hour_bucket * 60
        bucket_end = bucket_start + 60
        for d in self.active_disruptions:
            if (
                d.kind == "slot_reduction"
                and d.target == airport_code
                and d.new_max_ops_per_hour is not None
                and not (bucket_end <= d.start_time or bucket_start >= d.end_time)
            ):
                limit = min(limit, d.new_max_ops_per_hour)
        return max(1, limit)

    def _airport_disruption_delay(self, airport_code: str, dep_time: int) -> int:
        extra_delay = 0
        for d in self.active_disruptions:
            if (
                d.kind == "airport_delay"
                and d.target == airport_code
                and d.start_time <= dep_time < d.end_time
            ):
                extra_delay = max(extra_delay, d.delay_minutes)
        return extra_delay

    def _find_next_available_slot(
        self,
        origin: str,
        destination: str,
        earliest_dep: int,
        duration_min: int,
        slot_usage: Dict[Tuple[str, int], int],
    ) -> Optional[int]:
        """
        Find the earliest departure time >= earliest_dep where both origin
        departure and destination arrival hourly slot capacities are respected.
        Returns None if no valid slot exists within 24 hours.
        """
        dep = earliest_dep + self._airport_disruption_delay(origin, earliest_dep)
        max_dep = earliest_dep + 1440

        while dep <= max_dep:
            arr = dep + duration_min
            dep_hour = dep // 60
            arr_hour = arr // 60

            dep_used = slot_usage[(origin, dep_hour)]
            arr_used = slot_usage[(destination, arr_hour)]

            dep_limit = self._effective_slot_limit(origin, dep_hour)
            arr_limit = self._effective_slot_limit(destination, arr_hour)

            if origin == destination and dep_hour == arr_hour:
                if dep_used + 2 <= dep_limit:
                    return dep
            else:
                if dep_used + 1 <= dep_limit and arr_used + 1 <= arr_limit:
                    return dep

            dep += 5
        return None

    # ------------------------------------------------------------------
    # Constraint-Feasible Schedule Decoder
    # ------------------------------------------------------------------

    def _decode_schedule(
        self,
        flight_order: List[int],
        preferred_aircraft: Optional[Dict[str, str]] = None,
    ) -> ScheduleSolution:
        """
        Deterministically construct a 100% hard-constraint-feasible schedule
        given a flight priority ordering and optional aircraft hints.
        """
        preferred_aircraft = preferred_aircraft or {}

        ac_state: Dict[str, Dict[str, object]] = {
            ac_id: {
                "location": ac.base_airport,
                "ready_time": ac.available_from,
                "flights_assigned": 0,
            }
            for ac_id, ac in self.fleet.items()
        }

        crew_state: Dict[str, Dict[str, object]] = {
            c_id: {
                "location": cr.base_airport,
                "ready_time": cr.available_from,
                "duty_start": None,
                "flights_assigned": 0,
            }
            for c_id, cr in self.crews.items()
        }

        slot_usage: Dict[Tuple[str, int], int] = defaultdict(int)

        assignments: List[ScheduledFlight] = []
        unassigned: List[Tuple[FlightRequest, str]] = []

        w = self.weights

        for idx in flight_order:
            fl = self.flights[idx]
            origin_turnaround = self.airports[fl.origin].min_turnaround_min
            best_choice: Optional[Tuple[float, ScheduledFlight, Dict[str, object], Dict[str, object]]] = None
            pref_ac = preferred_aircraft.get(fl.flight_id)

            for ac_id, ac in self.fleet.items():
                if ac.is_grounded or ac.max_range_km < fl.distance_km:
                    continue

                a_st = ac_state[ac_id]
                a_loc = str(a_st["location"])
                a_ready = int(a_st["ready_time"])
                a_count = int(a_st["flights_assigned"])

                ferry_required = a_loc != fl.origin
                ferry_time = self._ferry_duration(a_loc, fl.origin) if ferry_required else 0
                ac_turnaround = origin_turnaround if (a_count > 0 or ferry_required) else 0
                ac_earliest = a_ready + ferry_time + ac_turnaround

                for c_id, cr in self.crews.items():
                    if ac.model not in cr.qualified_models:
                        continue

                    c_st = crew_state[c_id]
                    c_loc = str(c_st["location"])
                    c_ready = int(c_st["ready_time"])
                    c_count = int(c_st["flights_assigned"])
                    c_duty_start = c_st["duty_start"]

                    deadhead_time = self._ferry_duration(c_loc, fl.origin) if c_loc != fl.origin else 0
                    c_turnaround = cr.min_turnaround_min if (c_count > 0 or deadhead_time > 0) else 0
                    crew_earliest = c_ready + deadhead_time + c_turnaround

                    earliest_dep = max(fl.scheduled_dep, ac_earliest, crew_earliest)
                    actual_dep = self._find_next_available_slot(
                        fl.origin, fl.destination, earliest_dep, fl.duration_min, slot_usage
                    )
                    if actual_dep is None:
                        continue
                    actual_arr = actual_dep + fl.duration_min

                    # Enforce crew maximum flight duty period (FDP)
                    effective_duty_start = (
                        actual_dep - deadhead_time if c_duty_start is None else int(c_duty_start)
                    )
                    if actual_arr - effective_duty_start > cr.max_duty_minutes:
                        continue

                    delay_min = max(0, actual_dep - fl.scheduled_dep)
                    block_cost = (fl.duration_min / 60.0) * ac.operating_cost_per_hour
                    ferry_cost = (
                        (ferry_time / 60.0) * ac.operating_cost_per_hour if ferry_required else 0.0
                    )
                    unmet_pax = max(0, fl.passenger_demand - ac.seat_capacity)

                    local_score = (
                        delay_min * w.delay_per_min * fl.priority
                        + delay_min * fl.passenger_demand * w.passenger_delay_per_min
                        + (block_cost + ferry_cost) * w.operating_cost_weight
                        + (w.ferry_penalty if ferry_required else 0.0)
                        + unmet_pax * w.unmet_passenger_penalty
                        + (deadhead_time * 8.0)
                    )

                    if pref_ac is not None and ac_id == pref_ac:
                        local_score *= 0.92

                    if best_choice is None or local_score < best_choice[0]:
                        sf = ScheduledFlight(
                            flight=fl,
                            aircraft_id=ac_id,
                            crew_id=c_id,
                            actual_dep=actual_dep,
                            actual_arr=actual_arr,
                            delay_min=delay_min,
                            operating_cost=round(block_cost + ferry_cost, 2),
                            ferry_required=ferry_required,
                            ferry_cost=round(ferry_cost, 2),
                            unmet_passengers=unmet_pax,
                        )
                        next_ac = {
                            "location": fl.destination,
                            "ready_time": actual_arr,
                            "flights_assigned": a_count + 1,
                        }
                        next_cr = {
                            "location": fl.destination,
                            "ready_time": actual_arr,
                            "duty_start": effective_duty_start,
                            "flights_assigned": c_count + 1,
                        }
                        best_choice = (local_score, sf, next_ac, next_cr)

            if best_choice is None:
                unassigned.append((fl, "No feasible aircraft/crew/slot within range & duty limits"))
            else:
                _, sf, next_ac, next_cr = best_choice
                assignments.append(sf)
                ac_state[sf.aircraft_id] = next_ac
                crew_state[sf.crew_id] = next_cr
                slot_usage[(fl.origin, sf.actual_dep // 60)] += 1
                slot_usage[(fl.destination, sf.actual_arr // 60)] += 1

        return self._evaluate_solution(assignments, unassigned)

    def _evaluate_solution(
        self,
        assignments: List[ScheduledFlight],
        unassigned: List[Tuple[FlightRequest, str]],
    ) -> ScheduleSolution:
        """Compute global multi-objective score and operational KPIs."""
        w = self.weights
        total_delay = sum(sf.delay_min for sf in assignments)
        total_cost = round(sum(sf.operating_cost for sf in assignments), 2)
        ferry_legs = sum(1 for sf in assignments if sf.ferry_required)
        unmet_pax = sum(sf.unmet_passengers for sf in assignments)

        on_time_count = sum(1 for sf in assignments if sf.delay_min <= 15)
        total_flights = len(assignments) + len(unassigned)
        otp = (on_time_count / total_flights * 100.0) if total_flights > 0 else 100.0

        objective = 0.0
        for sf in assignments:
            objective += (
                sf.delay_min * w.delay_per_min * sf.flight.priority
                + sf.delay_min * sf.flight.passenger_demand * w.passenger_delay_per_min
                + sf.operating_cost * w.operating_cost_weight
                + (w.ferry_penalty if sf.ferry_required else 0.0)
                + sf.unmet_passengers * w.unmet_passenger_penalty
            )
        objective += len(unassigned) * w.unassigned_flight_penalty

        assignments_sorted = sorted(assignments, key=lambda x: (x.actual_dep, x.flight.flight_id))

        return ScheduleSolution(
            assignments=assignments_sorted,
            unassigned=unassigned,
            objective_score=round(objective, 2),
            total_delay_min=total_delay,
            total_cost=total_cost,
            on_time_rate=round(otp, 1),
            ferry_legs=ferry_legs,
            unmet_passengers=unmet_pax,
        )

    # ------------------------------------------------------------------
    # 2. REASON / OPTIMIZE (Main Agent Function)
    # ------------------------------------------------------------------

    def optimize_schedule(
        self,
        iterations: int = 800,
        initial_temp: float = 2500.0,
        cooling_rate: float = 0.992,
    ) -> ScheduleSolution:
        """
        Main Function: Optimizes flight schedules using Guided Simulated Annealing
        over a constraint-feasible schedule decoder.

        Returns a validated ScheduleSolution minimizing weighted delays,
        operating costs, ferry legs, and passenger spill while strictly
        enforcing all aviation safety and capacity constraints.
        """
        rng = random.Random(self.seed)
        n = len(self.flights)
        if n == 0:
            empty = self._evaluate_solution([], [])
            self.current_schedule = empty
            return empty

        base_order = sorted(
            range(n),
            key=lambda i: (self.flights[i].scheduled_dep, -self.flights[i].priority, self.flights[i].flight_id),
        )
        eligible_aircraft = [ac_id for ac_id, ac in self.fleet.items() if not ac.is_grounded]

        current_order = list(base_order)
        current_hints: Dict[str, str] = {}
        current_sol = self._decode_schedule(current_order, current_hints)

        best_sol = current_sol
        temp = initial_temp

        for _ in range(iterations):
            cand_order = list(current_order)
            cand_hints = dict(current_hints)

            move_type = rng.random()
            if move_type < 0.50 and n >= 2:
                i, j = rng.sample(range(n), 2)
                cand_order[i], cand_order[j] = cand_order[j], cand_order[i]
            elif move_type < 0.85 and eligible_aircraft:
                fl = self.flights[rng.randrange(n)]
                valid_acs = [
                    ac_id for ac_id in eligible_aircraft
                    if self.fleet[ac_id].max_range_km >= fl.distance_km
                ]
                if valid_acs:
                    cand_hints[fl.flight_id] = rng.choice(valid_acs)
            else:
                if cand_hints:
                    del cand_hints[rng.choice(list(cand_hints.keys()))]

            cand_sol = self._decode_schedule(cand_order, cand_hints)
            delta = cand_sol.objective_score - current_sol.objective_score

            if delta < 0 or (temp > 1e-6 and rng.random() < math.exp(-delta / temp)):
                current_order = cand_order
                current_hints = cand_hints
                current_sol = cand_sol

                if current_sol.objective_score < best_sol.objective_score:
                    best_sol = current_sol

            temp *= cooling_rate

        violations = self.validate_schedule(best_sol)
        if violations:
            raise RuntimeError(f"Schedule validation failed with violations: {violations}")

        self.current_schedule = best_sol
        return best_sol

    # ------------------------------------------------------------------
    # 3. ACT / REAL-TIME DISRUPTION RECOVERY
    # ------------------------------------------------------------------

    def handle_disruption(
        self,
        disruption: Disruption,
        iterations: int = 800,
    ) -> ScheduleSolution:
        """
        Apply a real-time disruption (e.g., aircraft AOG, weather delay,
        runway slot reduction) and re-optimize the flight schedule.
        """
        self.active_disruptions.append(disruption)

        if disruption.kind == "aircraft_grounded":
            if disruption.target not in self.fleet:
                raise ValueError(f"Unknown aircraft tail number: {disruption.target}")
            ac = self.fleet[disruption.target]
            self.fleet[disruption.target] = Aircraft(
                tail_number=ac.tail_number,
                model=ac.model,
                seat_capacity=ac.seat_capacity,
                max_range_km=ac.max_range_km,
                base_airport=ac.base_airport,
                available_from=ac.available_from,
                operating_cost_per_hour=ac.operating_cost_per_hour,
                is_grounded=True,
            )
        elif disruption.kind in ("airport_delay", "slot_reduction"):
            if disruption.target not in self.airports:
                raise ValueError(f"Unknown airport code: {disruption.target}")
        else:
            raise ValueError(f"Unsupported disruption kind: {disruption.kind}")

        return self.optimize_schedule(iterations=iterations)

    # ------------------------------------------------------------------
    # 4. VERIFY (Independent Hard-Constraint Auditor)
    # ------------------------------------------------------------------

    def validate_schedule(self, solution: ScheduleSolution) -> List[str]:
        """
        Independently verify every aviation hard constraint on a schedule.
        Returns a list of violation descriptions (empty list == 100% valid).
        """
        violations: List[str] = []
        ac_legs: Dict[str, List[ScheduledFlight]] = defaultdict(list)
        crew_legs: Dict[str, List[ScheduledFlight]] = defaultdict(list)
        slot_counts: Dict[Tuple[str, int], int] = defaultdict(int)

        seen_flights = set()
        for sf in solution.assignments:
            fl = sf.flight
            if fl.flight_id in seen_flights:
                violations.append(f"Duplicate assignment for flight {fl.flight_id}")
            seen_flights.add(fl.flight_id)

            ac = self.fleet[sf.aircraft_id]
            cr = self.crews[sf.crew_id]

            if ac.is_grounded:
                violations.append(f"Grounded aircraft {ac.tail_number} assigned to {fl.flight_id}")
            if ac.max_range_km < fl.distance_km:
                violations.append(
                    f"Range violation: {ac.tail_number} ({ac.max_range_km} km) on {fl.flight_id} ({fl.distance_km} km)"
                )
            if ac.model not in cr.qualified_models:
                violations.append(
                    f"Crew qualification violation: {cr.crew_id} not qualified for {ac.model} on {fl.flight_id}"
                )
            if sf.actual_dep < fl.scheduled_dep:
                violations.append(f"Early departure violation on {fl.flight_id}")
            if sf.actual_arr != sf.actual_dep + fl.duration_min:
                violations.append(f"Duration mismatch on {fl.flight_id}")

            ac_legs[sf.aircraft_id].append(sf)
            crew_legs[sf.crew_id].append(sf)
            slot_counts[(fl.origin, sf.actual_dep // 60)] += 1
            slot_counts[(fl.destination, sf.actual_arr // 60)] += 1

        for ac_id, legs in ac_legs.items():
            ac = self.fleet[ac_id]
            legs.sort(key=lambda x: x.actual_dep)
            prev_loc = ac.base_airport
            prev_arr = ac.available_from
            for i, sf in enumerate(legs):
                ferry = self._ferry_duration(prev_loc, sf.flight.origin) if prev_loc != sf.flight.origin else 0
                turn = self.airports[sf.flight.origin].min_turnaround_min if (i > 0 or ferry > 0) else 0
                min_dep = prev_arr + ferry + turn
                if sf.actual_dep < min_dep:
                    violations.append(
                        f"Aircraft {ac_id} turnaround/overlap violation before {sf.flight.flight_id}: "
                        f"dep {sf.actual_dep} < min {min_dep}"
                    )
                prev_loc = sf.flight.destination
                prev_arr = sf.actual_arr

        for c_id, legs in crew_legs.items():
            cr = self.crews[c_id]
            legs.sort(key=lambda x: x.actual_dep)
            prev_loc = cr.base_airport
            prev_arr = cr.available_from
            duty_start: Optional[int] = None
            for i, sf in enumerate(legs):
                dh = self._ferry_duration(prev_loc, sf.flight.origin) if prev_loc != sf.flight.origin else 0
                turn = cr.min_turnaround_min if (i > 0 or dh > 0) else 0
                min_dep = prev_arr + dh + turn
                if sf.actual_dep < min_dep:
                    violations.append(
                        f"Crew {c_id} rest/overlap violation before {sf.flight.flight_id}: "
                        f"dep {sf.actual_dep} < min {min_dep}"
                    )
                if duty_start is None:
                    duty_start = sf.actual_dep - dh
                if sf.actual_arr - duty_start > cr.max_duty_minutes:
                    violations.append(
                        f"Crew {c_id} max duty violation on {sf.flight.flight_id}: "
                        f"{sf.actual_arr - duty_start} > {cr.max_duty_minutes} min"
                    )
                prev_loc = sf.flight.destination
                prev_arr = sf.actual_arr

        for (airport_code, hour_bucket), count in slot_counts.items():
            limit = self._effective_slot_limit(airport_code, hour_bucket)
            if count > limit:
                violations.append(
                    f"Airport slot violation at {airport_code} hour {hour_bucket:02d}:00 ({count} > {limit})"
                )

        return violations


# ---------------------------------------------------------------------------
# Reporting Utility
# ---------------------------------------------------------------------------

def print_schedule_report(title: str, solution: ScheduleSolution) -> None:
    print(f"\n{'=' * 92}")
    print(f" {title}")
    print(f"{'=' * 92}")
    header = (
        f"{'Flight':<8} {'Route':<9} {'Sched':<7} {'Actual':<7} {'Arr':<7} "
        f"{'Delay':>6} {'Aircraft':<9} {'Crew':<8} {'Cost ($)':>9} {'Notes'}"
    )
    print(header)
    print("-" * 92)

    for sf in solution.assignments:
        fl = sf.flight
        notes = []
        if sf.ferry_required:
            notes.append("Ferry")
        if sf.unmet_passengers > 0:
            notes.append(f"Spill:{sf.unmet_passengers}pax")
        note_str = ", ".join(notes) if notes else "OK"

        print(
            f"{fl.flight_id:<8} {fl.origin}->{fl.destination:<4} "
            f"{format_time(fl.scheduled_dep):<7} {format_time(sf.actual_dep):<7} "
            f"{format_time(sf.actual_arr):<7} {sf.delay_min:>5}m "
            f"{sf.aircraft_id:<9} {sf.crew_id:<8} {sf.operating_cost:>9.2f} {note_str}"
        )

    if solution.unassigned:
        print("\nUNASSIGNED FLIGHTS:")
        for fl, reason in solution.unassigned:
            print(f"  - {fl.flight_id} ({fl.origin}->{fl.destination}): {reason}")

    print("-" * 92)
    print(
        f"KPIs | Assigned: {len(solution.assignments)}/{len(solution.assignments) + len(solution.unassigned)} | "
        f"On-Time (<=15m): {solution.on_time_rate:.1f}% | "
        f"Total Delay: {solution.total_delay_min} min | "
        f"Total Cost: ${solution.total_cost:,.2f} | "
        f"Ferry Legs: {solution.ferry_legs} | "
        f"Objective: {solution.objective_score:,.2f}"
    )


# ---------------------------------------------------------------------------
# Sample Aviation Network & Demo
# ---------------------------------------------------------------------------

def build_sample_scenario() -> Tuple[List[Airport], List[Aircraft], List[Crew], List[FlightRequest]]:
    airports = [
        Airport("BLR", "Bengaluru Kempegowda", max_ops_per_hour=6, min_turnaround_min=45),
        Airport("DEL", "Delhi Indira Gandhi", max_ops_per_hour=6, min_turnaround_min=45),
        Airport("BOM", "Mumbai Chhatrapati Shivaji", max_ops_per_hour=5, min_turnaround_min=45),
        Airport("HYD", "Hyderabad Rajiv Gandhi", max_ops_per_hour=5, min_turnaround_min=40),
    ]

    fleet = [
        Aircraft("VT-A320A", "A320neo", 180, 6300, "BLR", parse_time("05:30"), 3200.0),
        Aircraft("VT-A320B", "A320neo", 180, 6300, "DEL", parse_time("05:30"), 3250.0),
        Aircraft("VT-B737A", "B737-800", 186, 5400, "BOM", parse_time("06:00"), 3400.0),
        Aircraft("VT-ATR72", "ATR-72", 72, 1500, "BLR", parse_time("06:00"), 1450.0),
    ]

    crews = [
        Crew("CREW-01", ("A320neo",), "BLR", parse_time("05:30"), max_duty_minutes=660),
        Crew("CREW-02", ("A320neo",), "DEL", parse_time("05:30"), max_duty_minutes=660),
        Crew("CREW-03", ("B737-800", "A320neo"), "BOM", parse_time("06:00"), max_duty_minutes=660),
        Crew("CREW-04", ("ATR-72",), "BLR", parse_time("06:00"), max_duty_minutes=600),
        Crew("CREW-05", ("A320neo", "B737-800"), "HYD", parse_time("07:00"), max_duty_minutes=660),
    ]

    flights = [
        FlightRequest("AI-101", "BLR", "DEL", parse_time("06:00"), 165, 1740, 170, priority=3),
        FlightRequest("AI-102", "BLR", "HYD", parse_time("06:30"), 75, 500, 68, priority=2),
        FlightRequest("AI-103", "DEL", "BOM", parse_time("06:15"), 130, 1150, 175, priority=3),
        FlightRequest("AI-104", "BOM", "BLR", parse_time("06:45"), 105, 840, 160, priority=2),
        FlightRequest("AI-105", "HYD", "BLR", parse_time("08:30"), 75, 500, 65, priority=1),
        FlightRequest("AI-106", "BOM", "HYD", parse_time("09:15"), 85, 620, 145, priority=2),
        FlightRequest("AI-107", "DEL", "BLR", parse_time("09:45"), 165, 1740, 165, priority=3),
        FlightRequest("AI-108", "BLR", "BOM", parse_time("10:00"), 105, 840, 172, priority=2),
        FlightRequest("AI-109", "HYD", "DEL", parse_time("11:30"), 135, 1260, 155, priority=2),
        FlightRequest("AI-110", "BOM", "DEL", parse_time("13:00"), 130, 1150, 178, priority=3),
    ]
    return airports, fleet, crews, flights


def run_demo() -> None:
    airports, fleet, crews, flights = build_sample_scenario()
    agent = FlightSchedulingAgent(airports, fleet, crews, flights, seed=42)

    print("Environment Perceived:", agent.perceive())
    initial_solution = agent.optimize_schedule(iterations=800)
    print_schedule_report("1. INITIAL OPTIMIZED FLIGHT SCHEDULE", initial_solution)

    disruption = Disruption(
        kind="aircraft_grounded",
        target="VT-B737A",
        description="Hydraulic sensor fault at BOM — aircraft AOG",
    )
    print(f"\n[DISRUPTION ALERT] {disruption.target}: {disruption.description}")
    recovered_solution = agent.handle_disruption(disruption, iterations=800)
    print_schedule_report("2. RE-OPTIMIZED SCHEDULE AFTER AIRCRAFT GROUNDING", recovered_solution)


# ---------------------------------------------------------------------------
# Automated Verification Suite (--test)
# ---------------------------------------------------------------------------

def run_self_tests() -> None:
    """Verify correctness, hard constraints, and edge cases."""
    airports, fleet, crews, flights = build_sample_scenario()
    agent = FlightSchedulingAgent(airports, fleet, crews, flights, seed=42)
    sol = agent.optimize_schedule(iterations=500)
    assert len(sol.unassigned) == 0, f"Expected all flights assigned, got {len(sol.unassigned)} unassigned"
    assert agent.validate_schedule(sol) == [], "Initial schedule has constraint violations"

    for sf in sol.assignments:
        if sf.flight.flight_id in ("AI-101", "AI-107"):
            assert sf.aircraft_id != "VT-ATR72", "ATR-72 assigned beyond its range!"

    rec = agent.handle_disruption(Disruption(kind="aircraft_grounded", target="VT-B737A"), iterations=500)
    assert agent.validate_schedule(rec) == [], "Recovered schedule has constraint violations"
    assert all(sf.aircraft_id != "VT-B737A" for sf in rec.assignments), "Grounded aircraft was assigned!"

    agent2 = FlightSchedulingAgent(*build_sample_scenario(), seed=7)
    d_weather = Disruption(
        kind="airport_delay",
        target="BLR",
        start_time=parse_time("06:00"),
        end_time=parse_time("07:30"),
        delay_minutes=45,
        description="Dense morning fog at BLR",
    )
    sol2 = agent2.handle_disruption(d_weather, iterations=400)
    assert agent2.validate_schedule(sol2) == [], "Weather-disrupted schedule has violations"
    blr_morning = [sf for sf in sol2.assignments if sf.flight.flight_id == "AI-101"][0]
    assert blr_morning.actual_dep >= parse_time("06:45"), "Weather delay was not enforced!"

    tight_airports = [
        Airport("AAA", "Alpha", max_ops_per_hour=1, min_turnaround_min=30),
        Airport("BBB", "Beta", max_ops_per_hour=1, min_turnaround_min=30),
    ]
    tight_fleet = [
        Aircraft("AC-1", "A320", 150, 3000, "AAA", parse_time("08:00"), 3000.0),
        Aircraft("AC-2", "A320", 150, 3000, "AAA", parse_time("08:00"), 3000.0),
    ]
    tight_crews = [
        Crew("C-1", ("A320",), "AAA", parse_time("08:00")),
        Crew("C-2", ("A320",), "AAA", parse_time("08:00")),
    ]
    tight_flights = [
        FlightRequest("F-1", "AAA", "BBB", parse_time("08:00"), 60, 500, 100),
        FlightRequest("F-2", "AAA", "BBB", parse_time("08:05"), 60, 500, 100),
    ]
    agent3 = FlightSchedulingAgent(tight_airports, tight_fleet, tight_crews, tight_flights, seed=1)
    sol3 = agent3.optimize_schedule(iterations=100)
    assert agent3.validate_schedule(sol3) == [], "Slot capacity constraint violated"
    dep_hours = [sf.actual_dep // 60 for sf in sol3.assignments]
    assert len(set(dep_hours)) == 2, f"Expected staggered departure hours, got {dep_hours}"

    agent_empty = FlightSchedulingAgent(tight_airports, tight_fleet, tight_crews, [])
    sol_empty = agent_empty.optimize_schedule()
    assert sol_empty.on_time_rate == 100.0 and len(sol_empty.assignments) == 0

    print("ALL 6 AUTOMATED TESTS PASSED WITH ZERO ERRORS.")


def main() -> None:
    parser = argparse.ArgumentParser(description="AI Flight Scheduling Optimization Agent")
    parser.add_argument("--test", action="store_true", help="Run automated verification suite")
    args = parser.parse_args()

    if args.test:
        run_self_tests()
    else:
        run_demo()


if __name__ == "__main__":
    main()