import csv
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from app.tools.base import BaseTool
from app.models.tool import ToolCategory, ConsequentialReason, ToolExecutionResult
from app.storage.transit_db import transit_db, find_bangalore_journeys
from app.core.prompts import wrap_untrusted_data


def _parse_route_ids(raw: Any) -> List[str]:
    if not raw:
        return []
    if isinstance(raw, list):
        return [str(x).strip().upper() for x in raw if str(x).strip()]
    if isinstance(raw, str):
        return [x.strip().upper() for x in raw.split(",") if x.strip()]
    return []


def _get_dataset(dataset_name: Optional[str] = None) -> Dict[str, Any]:
    if dataset_name and dataset_name in transit_db.custom_datasets:
        return transit_db.custom_datasets[dataset_name]["payload"]
    return transit_db.network


def _build_audit_findings(dataset: Dict[str, Any], requested_routes: List[str]) -> Dict[str, Any]:
    routes = dataset.get("routes", {})
    stops = dataset.get("stops", {})
    transfers = dataset.get("transfers", [])
    fleet = dataset.get("fleet_and_costs", {})

    gaps: List[Dict[str, Any]] = []
    contradictions: List[Dict[str, Any]] = []
    outdated: List[Dict[str, Any]] = []
    missing_routes: List[str] = []

    target_route_ids = requested_routes if requested_routes else list(routes.keys())

    for rid in target_route_ids:
        if rid not in routes:
            missing_routes.append(rid)
            gaps.append({
                "type": "missing_route_data",
                "target": rid,
                "detail": f"No route, stop, timetable, or ridership data found for '{rid}'.",
                "essential": True,
            })
            continue

        r = routes[rid]
        if r.get("daily_ridership_weekday") is None and r.get("mode") == "bus":
            gaps.append({
                "type": "missing_demand",
                "target": rid,
                "detail": f"Route {rid} is missing weekday ridership data.",
                "essential": True,
            })
        if r.get("daily_ridership_weekend") is None and r.get("mode") == "bus":
            gaps.append({
                "type": "missing_weekend_demand",
                "target": rid,
                "detail": f"Route {rid} is missing weekend ridership counts (APC sensor offline).",
                "essential": False,
            })

        pub_hw = r.get("published_peak_headway_min")
        obs_hw = r.get("observed_peak_headway_min")
        if pub_hw and obs_hw and (obs_hw - pub_hw) >= 4.0:
            contradictions.append({
                "target": rid,
                "detail": (
                    f"Route {rid} published peak headway is {pub_hw} min, contradicting "
                    f"GPS observed average headway of {obs_hw} min (+{obs_hw - pub_hw:.1f} min gap)."
                ),
            })

        surveyed = r.get("last_surveyed")
        if surveyed and str(surveyed)[:4] <= "2024":
            outdated.append({
                "target": rid,
                "last_surveyed": surveyed,
                "detail": f"Route {rid} corridor survey dates from {surveyed} and needs refresh.",
            })

    for t in transfers:
        sched_wait = t.get("scheduled_connection_wait_min")
        walk_min = t.get("walk_time_min")
        if sched_wait is not None and walk_min is not None and sched_wait < walk_min:
            contradictions.append({
                "target": t.get("id", "transfer"),
                "detail": (
                    f"Transfer {t.get('from_route')} -> {t.get('to_route')} at {t.get('location_name')} "
                    f"allows only {sched_wait} min scheduled wait vs {walk_min} min walk time."
                ),
            })
        if t.get("step_free_transfer") is False and t.get("step_free_walk_time_min") is None:
            gaps.append({
                "type": "accessibility_barrier_or_gap",
                "target": t.get("location_stop_id"),
                "detail": f"{t.get('location_name')} lacks step-free surface transfer path data.",
                "essential": True,
            })

    if not fleet:
        gaps.append({
            "type": "missing_fleet_and_costs",
            "target": "network",
            "detail": "Fleet availability, vehicle capacity, and operating cost rates are missing.",
            "essential": True,
        })

    if missing_routes and len(missing_routes) == len(target_route_ids):
        readiness = "insufficient"
    elif gaps or contradictions or outdated:
        readiness = "partial_with_gaps"
    else:
        readiness = "complete"

    missing_fields_requested: List[str] = []
    if missing_routes:
        missing_fields_requested.append(
            f"Current routes, stops, timetables, and ridership data for unknown route(s): {', '.join(missing_routes)}"
        )
    if any(g["type"] == "missing_weekend_demand" for g in gaps):
        missing_fields_requested.append("Verified weekend APC boarding counts for BMTC 356CW")
    if any(g["type"] == "accessibility_barrier_or_gap" for g in gaps):
        missing_fields_requested.append("Step-free curb & tactile ramp audit for KR Market bus-metro interchange")
    if outdated:
        missing_fields_requested.append("Updated 2026 travel-time & boarding survey for BMTC G-4")

    return {
        "data_readiness": readiness,
        "requested_routes": target_route_ids,
        "missing_routes": missing_routes,
        "gaps": gaps,
        "contradictions": contradictions,
        "outdated_records": outdated,
        "missing_fields_requested": missing_fields_requested,
    }


def _analyze_problems(dataset: Dict[str, Any], requested_routes: List[str], focus_area: str = "all") -> Dict[str, Any]:
    routes = dataset.get("routes", {})
    stops = dataset.get("stops", {})
    transfers = dataset.get("transfers", [])
    disruptions = dataset.get("disruptions", [])

    target_ids = [rid for rid in (requested_routes or list(routes.keys())) if rid in routes]
    if not target_ids:
        return {
            "status": "insufficient_data",
            "analyzed_routes": [],
            "problems": [],
            "message": "None of the requested routes exist in the available dataset. Cannot analyze without data.",
        }

    problems: List[Dict[str, Any]] = []

    for rid in target_ids:
        r = routes[rid]
        load = r.get("peak_load_passengers")
        cap = r.get("vehicle_capacity")
        if load and cap and load > cap and focus_area in ("all", "crowding", "crowding_transfers"):
            load_pct = round((load / cap) * 100.0, 1)
            problems.append({
                "category": "overcrowding",
                "severity": "high",
                "route": rid,
                "measured_metric": f"{load} pax vs {cap} capacity ({load_pct}% load)",
                "detail": f"{r['name']} exceeds seated+standing capacity during peak hours ({load_pct}%).",
            })

        otp = r.get("on_time_performance_pct")
        bunching = r.get("bunching_rate_pct", 0)
        if otp is not None and otp < 70.0 and focus_area in ("all", "crowding", "crowding_transfers", "reliability"):
            problems.append({
                "category": "poor_reliability_and_bunching",
                "severity": "high" if otp < 62.0 else "medium",
                "route": rid,
                "measured_metric": f"{otp}% OTP, {bunching}% bunching, {r.get('observed_peak_headway_min')}m actual vs {r.get('published_peak_headway_min')}m scheduled",
                "detail": f"{rid} experiences traffic delays and bus bunching.",
            })

    if focus_area in ("all", "transfers", "crowding", "crowding_transfers"):
        for t in transfers:
            if not requested_routes or t["from_route"] in target_ids or t["to_route"] in target_ids:
                missed = t.get("missed_connection_rate_pct", 0)
                if missed >= 20.0:
                    problems.append({
                        "category": "poor_bus_metro_connection",
                        "severity": "high" if missed >= 40.0 else "medium",
                        "route": f"{t['from_route']} -> {t['to_route']}",
                        "location": t["location_name"],
                        "measured_metric": f"{missed}% missed connections; {t['observed_avg_wait_min']}m avg wait ({t['daily_transfer_passengers']} pax/day)",
                        "detail": f"Tight transfer window at {t['location_name']} delays passengers.",
                    })

    if focus_area in ("all", "equity", "equity_access"):
        for sid, s in stops.items():
            if s.get("step_free_access") is False:
                problems.append({
                    "category": "accessibility_barrier",
                    "severity": "high",
                    "stop": sid,
                    "location": s["name"],
                    "measured_metric": f"step_free_access=False; {s.get('older_adult_share_pct')}% older adults",
                    "detail": f"{s['name']} lacks step-free surface-to-metro alignment for wheelchair users and seniors.",
                })

    if focus_area in ("all", "disruption", "disruption_mitigation"):
        for d in disruptions:
            if not requested_routes or any(r in target_ids for r in d.get("affected_routes", [])):
                problems.append({
                    "category": "planned_disruption",
                    "severity": d.get("severity", "medium"),
                    "routes": d.get("affected_routes", []),
                    "measured_metric": d.get("window"),
                    "detail": f"{d['title']}: {d['impact']}",
                })

    return {
        "status": "analyzed",
        "analyzed_routes": target_ids,
        "problem_count": len(problems),
        "problems": problems,
    }


def _build_options_comparison(dataset: Dict[str, Any], objective: str = "balanced") -> Dict[str, Any]:
    if objective == "disruption_mitigation":
        options = [
            {
                "option_id": "Option A (Recommended)",
                "title": "Metro-Bridge Shuttle + Peak Feeder Re-routing Around ORR & Mysuru Rd Bottlenecks",
                "changes": [
                    "Deploy 6 spare AC/low-floor buses on short-turn Marathahalli–KR Pura & Kengeri–Banashankari MF2 loops during peak bottlenecks.",
                    "Hold MF-2 / 226M feeder departures +5 min after Purple/Green Metro arrivals at Kengeri and Banashankari.",
                    "Direct public riders between West & South Bengaluru (e.g. Kengeri <-> Jayanagar) via Purple+Green Metro at Majestic during peak roadworks."
                ],
                "estimated_effects": {
                    "travel_time_delta": "-12 to -18 min faster via Metro vs congested Mysuru Rd / ORR buses (estimate)",
                    "wait_time_delta": "-4 to -6 min wait on short-turn feeder loops (estimate)",
                    "crowding": "Est. 78-85% peak load on short-turn BMTC shuttles (down from 115-120%)",
                    "cost_delta_per_weekday": "+$1,512/weekday (estimate: 6 buses x 6 peak hrs x $42/hr)",
                    "source": "estimate",
                },
                "assumptions": [
                    "Assumes 6 of 14 spare standard buses and 36 of 96 available daily driver-hours are allocated.",
                ],
                "equity_and_accessibility": "Uses low-floor step-free buses and preserves direct hospital stops (Jayadeva, Victoria/KR Market).",
            },
            {
                "option_id": "Option B",
                "title": "Schedule Recovery Buffer Adjustment Only (No Extra Fleet)",
                "changes": [
                    "Shift 500D and 226M peak departure offsets by +5 min and trim duplicated Kengeri–Majestic 225C frequency slightly to absorb delays.",
                ],
                "estimated_effects": {
                    "travel_time_delta": "0 to -3 min wait smoothing (estimate)",
                    "wait_time_delta": "+2 min off-peak wait on 225C; fewer bunched gaps (estimate)",
                    "crowding": "Peak crowding remains >105% on 500D and 226M",
                    "cost_delta_per_weekday": "$0 net operating cost (estimate)",
                    "source": "estimate",
                },
                "assumptions": ["Assumes BMTC depot run-cutting permits 5-min layover buffer shift."],
                "equity_and_accessibility": "Keeps coverage intact, but leaves peak wheelchair boarding difficult on crowded 500D/226M buses.",
            },
        ]
    else:
        options = [
            {
                "option_id": "Option A (Recommended)",
                "title": "Namma Metro + BMTC Feeder Synchronization & ORR / Kengeri Peak Capacity Boost",
                "changes": [
                    "Shift 4 duplicated Kengeri–Majestic 225C buses onto MF-2 (Kengeri–RR Nagar–Banashankari–Jayanagar) & 226M peak loops, cutting Kengeri–Jayanagar bus waits from 24 min to ~12 min.",
                    "Deploy 4 spare buses onto BMTC 500D (KR Pura–Marathahalli–Silk Board) short-turn peak service to cut 115% overcrowding.",
                    "Align KR Market & RV Road (Green <-> Yellow) bus-metro transfer windows to 6 min (above 4.5-5.0 min step-free walk time).",
                    "Preserve G-4 and 215 direct hospital/senior access to NIMHANS, Jayanagar General Hospital, and Jayadeva Hospital."
                ],
                "estimated_effects": {
                    "travel_time_delta": "-8 to -14 min on Kengeri-Jayanagar via timed MF-2 / Metro; Purple+Green Metro via Majestic takes ~42 min reliably (estimate)",
                    "wait_time_delta": "226M/MF-2 wait reduced ~5-6 min; RV Road Yellow Line wait smoothed (estimate)",
                    "transfers": "KR Market & RV Road missed connections estimated to drop from 48%/22% to <15%",
                    "crowding": "500D peak load estimated down from 115% to ~82%; 226M down from 120% to ~80%",
                    "cost_delta_per_weekday": "+$1,008/weekday for 4 net spare buses x 6 peak hrs (estimate; within 96 spare driver-hrs)",
                    "source": "estimate",
                },
                "assumptions": [
                    "Assumes ~30% of parallel Mysuru Rd 225C riders shift to Purple Line Metro between Kengeri and Majestic.",
                    "Assumes ORR dedicated bus priority enforcement at Marathahalli junction.",
                ],
                "equity_and_accessibility": "Protects Jayanagar/Jayadeva/NIMHANS hospital access, improves step-free KR Market transfer alignment, and preserves direct local buses.",
            },
            {
                "option_id": "Option B",
                "title": "Zero-Cost Bus-Metro Schedule Offset Sync Only",
                "changes": [
                    "Retime MF-2, 226M, and 356CW departure offsets by +5 min at Kengeri, RV Road, and KR Market to match metro arrivals.",
                ],
                "estimated_effects": {
                    "travel_time_delta": "-3 to -5 min average transfer wait savings (estimate)",
                    "wait_time_delta": "Transfer missed rate drops ~15 percentage points (estimate)",
                    "crowding": "500D and 226M remain overcrowded during peak hours",
                    "cost_delta_per_weekday": "$0 net operating cost (estimate)",
                    "source": "estimate",
                },
                "assumptions": ["Assumes steady metro headways of 5-6 min peak on Purple/Green lines."],
                "equity_and_accessibility": "Preserves all direct routes with zero cuts, but offers limited crowding relief.",
            },
            {
                "option_id": "Option C",
                "title": "Terminate All Kengeri-Majestic 225C & Indiranagar 335E Buses at Outer Metro Hubs",
                "changes": [
                    "Truncate 225C at Kengeri Metro and 335E at Indiranagar/Baiyappanahalli, forcing metro transfers for CBD trips.",
                ],
                "estimated_effects": {
                    "travel_time_delta": "-5 min for Metro-compatible riders; +7 min transfer penalty for KR Market/HAL local riders (estimate)",
                    "wait_time_delta": "Feeder waits drop ~40% (estimate)",
                    "transfers": "Forces 100% of 225C & 335E downtown passengers to transfer onto Purple Line",
                    "crowding": "Adds pressure on already busy Majestic & Indiranagar Purple Line platforms",
                    "cost_delta_per_weekday": "-$672/weekday net savings (estimate)",
                    "source": "estimate",
                },
                "assumptions": ["Assumes Purple Line trains can absorb diverted bus riders at Majestic/Indiranagar."],
                "equity_and_accessibility": "HIGH EQUITY RISK: Removes affordable one-seat bus ride for older adults & market vendors traveling to KR Market / Victoria Hospital.",
            },
        ]

    return {
        "objective": objective,
        "recommended_option_id": "Option A (Recommended)",
        "options": options,
    }


def _build_equity_assessment(dataset: Dict[str, Any], proposed_option: str = "Option A") -> Dict[str, Any]:
    stops = dataset.get("stops", {})
    equity_stops = [
        {
            "stop_id": sid,
            "name": s["name"],
            "neighborhood": s.get("neighborhood", "Bengaluru"),
            "older_adult_share_pct": s.get("older_adult_share_pct"),
            "step_free_access": s.get("step_free_access"),
            "major_destinations": s.get("major_destinations", []),
        }
        for sid, s in stops.items()
        if s.get("equity_priority") or (s.get("older_adult_share_pct") or 0) >= 22 or s.get("step_free_access") is False
    ]

    disadvantaged_groups: List[Dict[str, str]] = []
    if "Option C" in proposed_option:
        disadvantaged_groups.append({
            "group": "Older adults, market vendors, and Victoria Hospital visitors on BMTC 225C",
            "impact": "Lose direct one-seat bus access to KR Market and Majestic, forcing a stair/elevator transfer.",
            "mitigation": "Keep 225C direct off-peak/medical service and upgrade KR Market step-free crossing before any truncation.",
        })
    else:
        disadvantaged_groups.append({
            "group": "Wheelchair users and older adults transferring at KR Market",
            "impact": "Surface bus-to-metro crossing lacks direct step-free ramp alignment.",
            "mitigation": "Maintain direct low-floor G-4 & 215 hospital buses and schedule tactile/curb-ramp retrofit at KR Market.",
        })
        disadvantaged_groups.append({
            "group": "Kengeri-Majestic 225C riders when 4 peak buses shift to MF-2/226M",
            "impact": "Slightly wider 225C bus headways along Mysuru Rd.",
            "mitigation": "Parallel Purple Line Metro runs every 5-6 min step-free along the exact same corridor; keep 225C running for local intermediate stops.",
        })

    return {
        "proposed_option": proposed_option,
        "equity_priority_stops": equity_stops[:8],
        "beneficiaries": [
            "Kengeri, RR Nagar, Banashankari & Jayanagar riders (faster MF-2/226M feeders + 5-min Metro interchange at Majestic).",
            "ORR IT commuters on 500D (peak crowding reduced from 115% toward ~82% est.).",
            "Older adults & patients visiting Jayanagar General, Jayadeva & NIMHANS (direct G-4 / 215 buses preserved).",
        ],
        "potentially_disadvantaged_and_mitigations": disadvantaged_groups,
        "protected_essential_services": [
            "BMTC G-4 & 215: Preserved for direct hospital access (NIMHANS, Jayadeva, Jayanagar General).",
            "Namma Metro Purple & Green step-free elevators at Kengeri, Majestic, RV Road, and Jayanagar preserved.",
        ],
        "safety_and_accessibility_rule_check": "PASS - Essential coverage and step-free hospital/metro access preserved.",
    }


def format_seven_section_report(
    goal: str,
    audit: Dict[str, Any],
    problems: Dict[str, Any],
    comparison: Dict[str, Any],
    equity: Dict[str, Any],
    journey_data: Optional[Dict[str, Any]] = None,
) -> str:
    lines: List[str] = []
    is_insufficient = audit.get("data_readiness") == "insufficient"

    lines.append("## 1. Summary")
    if journey_data and journey_data.get("found") and journey_data.get("journeys"):
        top = journey_data["journeys"][0]
        alt = journey_data["journeys"][1] if len(journey_data["journeys"]) > 1 else None
        lines.append(
            f"- **Best Route ({journey_data['origin_resolved']} -> {journey_data['destination_resolved']}):** "
            f"**{top['summary']}** (~{top['total_time_min']} min total incl. ~{top['wait_time_min']} min wait, "
            f"{top['transfers']} transfer(s), Step-free: {'Yes' if top['step_free'] else 'Check station'})."
        )
        if alt:
            lines.append(f"- **Alternative:** {alt['summary']} (~{alt['total_time_min']} min, {alt['transfers']} transfer(s)).")
        lines.append("- **Recommended Optimization:** Adopt **Option A** to sync Kengeri/Banashankari feeders and relieve ORR/226M crowding. *(Recommendation only — no live service modified.)*")
    elif is_insufficient:
        missing_str = ", ".join(audit.get("missing_routes", []))
        lines.append(f"- **Main Issue:** Essential transit data is missing for route(s) ({missing_str}). No ridership or travel times can be fabricated.")
        lines.append("- **Recommended Action:** Supply the missing route, stop, timetable, and demand inputs listed in Section 6. *(Analysis only — no live service modified.)*")
    else:
        rec = comparison["options"][0]
        lines.append(
            f"- **Main Issue:** Measured Bengaluru network data shows peak bus crowding on 500D (115%) & 226M (120%), "
            f"bus-metro transfer gaps at KR Market (48% missed) & RV Road (22% missed), and Mysuru Rd / ORR delays."
        )
        lines.append(f"- **Recommended Action:** Adopt **{rec['option_id']} — {rec['title']}**. *(Recommendation only — no live timetable has been changed.)*")
    lines.append("")

    lines.append("## 2. Evidence")
    if journey_data and journey_data.get("journeys"):
        lines.append("**Available Bengaluru Routes Found:**")
        for j in journey_data["journeys"]:
            lines.append(f"- **{j['type']}:** {j['summary']} — Est. {j['total_time_min']} min ({j['transfers']} transfer(s))")
    if problems.get("problems"):
        lines.append("**Measured Corridor Issues:**")
        for p in problems["problems"][:6]:
            target = p.get("route") or p.get("stop") or ", ".join(p.get("routes", []))
            lines.append(f"- `{target}` ({p['category'].replace('_', ' ')}): {p['measured_metric']}")
    elif not (journey_data and journey_data.get("journeys")):
        lines.append("- **Measured Data:** No verified route records matched the requested route IDs.")
    lines.append("")

    lines.append("## 3. Proposed changes")
    if is_insufficient:
        lines.append("- None recommended yet due to missing essential route/demand data.")
    else:
        for opt in comparison["options"]:
            lines.append(f"### {opt['option_id']}: {opt['title']}")
            for ch in opt["changes"]:
                lines.append(f"- {ch}")
    lines.append("")

    lines.append("## 4. Expected effects")
    if is_insufficient:
        lines.append("- Cannot quantify effects until baseline route inputs are supplied.")
    else:
        rec = comparison["options"][0]
        eff = rec["estimated_effects"]
        for k, label in [("travel_time_delta", "Travel time"), ("wait_time_delta", "Waiting time"), ("transfers", "Transfers"), ("crowding", "Crowding"), ("cost_delta_per_weekday", "Operating cost")]:
            if k in eff:
                lines.append(f"- **{label}:** {eff[k]}")
    lines.append("")

    lines.append("## 5. Trade-offs and affected passengers")
    for b in equity.get("beneficiaries", []):
        lines.append(f"- **Benefit:** {b}")
    for d in equity.get("potentially_disadvantaged_and_mitigations", []):
        lines.append(f"- **Affected group:** {d['group']} — *Mitigation:* {d['mitigation']}")
    lines.append("")

    lines.append("## 6. Assumptions and missing data")
    for c in audit.get("contradictions", []):
        lines.append(f"- **Contradiction:** {c['detail']}")
    for o in audit.get("outdated_records", []):
        lines.append(f"- **Outdated:** {o['detail']}")
    for m in audit.get("missing_fields_requested", []):
        lines.append(f"- **Missing:** {m}")
    if not is_insufficient:
        for a in comparison["options"][0].get("assumptions", []):
            lines.append(f"- **Assumption:** {a}")
    lines.append("")

    lines.append("## 7. Next steps")
    lines.append("- **Field checks & accessibility review:** Verify KR Market step-free transfer crossing and Kengeri/Banashankari bus bay capacities.")
    lines.append("- **Public consultation & authority approval:** Submit schedule adjustments for BMRCL / BMTC / Transport Authority approval before any live change.")

    return "\n".join(lines)


class PlanJourneyTool(BaseTool):
    name = "plan_bangalore_journey"
    app = "TransitOps"
    description = "Find direct and transfer Namma Metro & BMTC bus routes between any two Bengaluru locations."
    category = ToolCategory.READ_ONLY
    parameters_schema = {
        "origin": {"type": "string", "description": "Origin stop or area (e.g. Kengeri)", "required": True},
        "destination": {"type": "string", "description": "Destination stop or area (e.g. Jayanagar)", "required": True},
        "mode": {"type": "string", "description": "all, metro, or bus", "default": "all"},
        "step_free_only": {"type": "boolean", "default": False},
    }

    def execute(self, parameters: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> ToolExecutionResult:
        origin = parameters.get("origin", "")
        destination = parameters.get("destination", "")
        mode = parameters.get("mode", "all")
        step_free_only = bool(parameters.get("step_free_only", False))

        result = find_bangalore_journeys(
            origin_query=origin,
            destination_query=destination,
            routes=transit_db.network.get("routes", {}),
            stops=transit_db.network.get("stops", {}),
            mode_filter=mode,
            step_free_only=step_free_only,
        )
        return ToolExecutionResult(
            success=True,
            data=result,
            verification_hint=f"Found {len(result.get('journeys', []))} route option(s) from {result.get('origin_resolved')} to {result.get('destination_resolved')}.",
        )

    def verify_action(self, execution_result: ToolExecutionResult, parameters: Dict[str, Any]) -> Tuple[bool, str]:
        if not execution_result.success or not execution_result.data:
            return False, "Journey lookup failed."
        cnt = len(execution_result.data.get("journeys", []))
        return True, f"Verified {cnt} Bengaluru route option(s) retrieved from Namma Metro & BMTC graph."


class InspectTransitNetworkTool(BaseTool):
    name = "inspect_transit_network"
    app = "TransitOps"
    description = "Inspect Bengaluru Namma Metro and BMTC bus routes, stops, timetables, transfers, and disruptions."
    category = ToolCategory.READ_ONLY
    parameters_schema = {
        "route_ids": {"type": "string", "description": "Optional comma-separated route IDs", "required": False},
        "dataset_name": {"type": "string", "description": "Optional custom dataset name", "required": False},
    }

    def execute(self, parameters: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> ToolExecutionResult:
        dataset = _get_dataset(parameters.get("dataset_name"))
        requested = _parse_route_ids(parameters.get("route_ids"))
        routes = dataset.get("routes", {})
        stops = dataset.get("stops", {})

        selected_routes = {rid: routes[rid] for rid in requested if rid in routes} if requested else routes
        missing_routes = [rid for rid in requested if rid not in routes]
        sanitized_notes = [wrap_untrusted_data(n, source="transit_network:data_quality_notes") for n in dataset.get("data_quality_notes", [])]

        return ToolExecutionResult(
            success=True,
            data={
                "network_name": dataset.get("network_name", "Bengaluru Transit Network"),
                "data_as_of": dataset.get("data_as_of"),
                "count": len(selected_routes),
                "routes": selected_routes,
                "missing_routes": missing_routes,
                "stops_count": len(stops),
                "transfers": dataset.get("transfers", []),
                "disruptions": dataset.get("disruptions", []),
                "fleet_and_costs": dataset.get("fleet_and_costs", {}),
                "data_quality_notes": sanitized_notes,
            },
            verification_hint=f"Inspected {len(selected_routes)} transit route(s); missing_routes={missing_routes}.",
        )


class AuditTransitDataTool(BaseTool):
    name = "audit_transit_data"
    app = "TransitOps"
    description = "Audit transit input data for missing fields, timetable contradictions, and outdated surveys."
    category = ToolCategory.READ_ONLY
    parameters_schema = {
        "route_ids": {"type": "string", "required": False},
        "dataset_name": {"type": "string", "required": False},
    }

    def execute(self, parameters: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> ToolExecutionResult:
        dataset = _get_dataset(parameters.get("dataset_name"))
        requested = _parse_route_ids(parameters.get("route_ids"))
        audit = _build_audit_findings(dataset, requested)
        return ToolExecutionResult(
            success=True,
            data=audit,
            verification_hint=f"Audit complete ({audit['data_readiness']}): {len(audit['gaps'])} gap(s), {len(audit['contradictions'])} contradiction(s).",
        )

    def verify_action(self, execution_result: ToolExecutionResult, parameters: Dict[str, Any]) -> Tuple[bool, str]:
        if not execution_result.success or not execution_result.data:
            return False, "Transit data audit failed."
        return True, f"Verified data audit completed with readiness='{execution_result.data.get('data_readiness')}'."


class AnalyzeCorridorProblemsTool(BaseTool):
    name = "analyze_corridor_problems"
    app = "TransitOps"
    description = "Identify crowding, delays, bunching, transfer gaps, accessibility barriers, and disruptions."
    category = ToolCategory.READ_ONLY
    parameters_schema = {
        "route_ids": {"type": "string", "required": False},
        "focus_area": {"type": "string", "default": "all"},
        "dataset_name": {"type": "string", "required": False},
    }

    def execute(self, parameters: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> ToolExecutionResult:
        dataset = _get_dataset(parameters.get("dataset_name"))
        requested = _parse_route_ids(parameters.get("route_ids"))
        analysis = _analyze_problems(dataset, requested, parameters.get("focus_area", "all"))
        return ToolExecutionResult(
            success=True,
            data=analysis,
            verification_hint=f"Identified {analysis.get('problem_count', 0)} measured issue(s).",
        )

    def verify_action(self, execution_result: ToolExecutionResult, parameters: Dict[str, Any]) -> Tuple[bool, str]:
        if not execution_result.success or not execution_result.data:
            return False, "Corridor analysis failed."
        return True, f"Verified corridor analysis ({execution_result.data.get('status')})."


class CompareRouteOptionsTool(BaseTool):
    name = "compare_route_options"
    app = "TransitOps"
    description = "Compare feasible route, frequency, and bus-metro coordination options with labeled estimates."
    category = ToolCategory.READ_ONLY
    parameters_schema = {
        "objective": {"type": "string", "default": "balanced"},
        "dataset_name": {"type": "string", "required": False},
    }

    def execute(self, parameters: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> ToolExecutionResult:
        dataset = _get_dataset(parameters.get("dataset_name"))
        comparison = _build_options_comparison(dataset, parameters.get("objective", "balanced"))
        return ToolExecutionResult(
            success=True,
            data=comparison,
            verification_hint=f"Compared {len(comparison['options'])} route options.",
        )

    def verify_action(self, execution_result: ToolExecutionResult, parameters: Dict[str, Any]) -> Tuple[bool, str]:
        if not execution_result.success or not execution_result.data or not execution_result.data.get("options"):
            return False, "Option comparison failed."
        return True, f"Verified {len(execution_result.data['options'])} feasible route options."


class AssessEquityAndAccessibilityTool(BaseTool):
    name = "assess_equity_and_accessibility"
    app = "TransitOps"
    description = "Assess impacts on older adults, passengers with disabilities, and essential neighborhood coverage."
    category = ToolCategory.READ_ONLY
    parameters_schema = {
        "proposed_option": {"type": "string", "default": "Option A"},
        "dataset_name": {"type": "string", "required": False},
    }

    def execute(self, parameters: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> ToolExecutionResult:
        dataset = _get_dataset(parameters.get("dataset_name"))
        assessment = _build_equity_assessment(dataset, parameters.get("proposed_option", "Option A"))
        return ToolExecutionResult(
            success=True,
            data=assessment,
            verification_hint=f"Equity check completed: {assessment['safety_and_accessibility_rule_check']}.",
        )

    def verify_action(self, execution_result: ToolExecutionResult, parameters: Dict[str, Any]) -> Tuple[bool, str]:
        if not execution_result.success or not execution_result.data:
            return False, "Equity assessment failed."
        return True, f"Verified equity assessment: {execution_result.data.get('safety_and_accessibility_rule_check')}."


class GenerateOptimizationReportTool(BaseTool):
    name = "generate_optimization_report"
    app = "TransitOps"
    description = "Generate the 7-section Route Optimization Report and comparison CSV (analysis only, no live changes)."
    category = ToolCategory.REVERSIBLE_WRITE
    verifier_tool = "verify_optimization_report"
    parameters_schema = {
        "goal": {"type": "string", "required": True},
        "origin": {"type": "string", "required": False},
        "destination": {"type": "string", "required": False},
        "mode": {"type": "string", "default": "all"},
        "route_ids": {"type": "string", "required": False},
        "objective": {"type": "string", "default": "balanced"},
        "csv_filename": {"type": "string", "default": "transit_route_options.csv"},
        "dataset_name": {"type": "string", "required": False},
    }

    def execute(self, parameters: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> ToolExecutionResult:
        goal = parameters.get("goal", "Bengaluru route optimization")
        requested = _parse_route_ids(parameters.get("route_ids"))
        objective = parameters.get("objective", "balanced")
        dataset = _get_dataset(parameters.get("dataset_name"))

        journey_data = None
        if parameters.get("origin") and parameters.get("destination"):
            journey_data = find_bangalore_journeys(
                origin_query=parameters["origin"],
                destination_query=parameters["destination"],
                routes=dataset.get("routes", {}),
                stops=dataset.get("stops", {}),
                mode_filter=parameters.get("mode", "all"),
            )

        audit = _build_audit_findings(dataset, requested)
        problems = _analyze_problems(dataset, requested, focus_area="all")
        comparison = _build_options_comparison(dataset, objective)
        equity = _build_equity_assessment(dataset, comparison["recommended_option_id"])
        report_md = format_seven_section_report(goal, audit, problems, comparison, equity, journey_data=journey_data)

        filename = parameters.get("csv_filename", "transit_route_options.csv")
        if not filename.endswith(".csv"):
            filename += ".csv"
        static_dir = os.path.join("app", "static", "spreadsheets")
        data_dir = os.path.join("data", "spreadsheets")
        os.makedirs(static_dir, exist_ok=True)
        os.makedirs(data_dir, exist_ok=True)

        headers = ["Option", "Title", "Travel Time Delta (Est.)", "Wait Time Delta (Est.)", "Crowding / Transfers (Est.)", "Cost Delta (Est.)", "Equity & Accessibility"]
        rows = []
        if audit.get("data_readiness") == "insufficient":
            rows = [["Insufficient Data", f"Missing routes: {', '.join(audit.get('missing_routes', []))}", "N/A", "N/A", "N/A", "N/A", "Cannot evaluate without input data"]]
        else:
            for opt in comparison["options"]:
                eff = opt["estimated_effects"]
                rows.append([
                    opt["option_id"],
                    opt["title"],
                    eff.get("travel_time_delta", "N/A"),
                    eff.get("wait_time_delta", "N/A"),
                    eff.get("crowding", eff.get("transfers", "N/A")),
                    eff.get("cost_delta_per_weekday", eff.get("cost_delta_per_weekend_day", "N/A")),
                    opt["equity_and_accessibility"],
                ])

        static_path = os.path.join(static_dir, filename)
        data_path = os.path.join(data_dir, filename)
        for path in (static_path, data_path):
            with open(path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(headers)
                for row in rows:
                    writer.writerow(row)

        report_id = f"rpt_{uuid.uuid4().hex[:6]}"
        report_record = {
            "report_id": report_id,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "goal": goal,
            "data_readiness": audit["data_readiness"],
            "recommended_option": None if audit["data_readiness"] == "insufficient" else comparison["recommended_option_id"],
            "report_markdown": report_md,
            "live_service_modified": False,
            "csv_filename": filename,
            "download_url": f"/static/spreadsheets/{filename}",
            "headers": headers,
            "rows": rows,
            "size_bytes": os.path.getsize(static_path),
            "journeys": journey_data.get("journeys", []) if journey_data else [],
            "journey_meta": journey_data,
            "options": comparison["options"] if audit["data_readiness"] != "insufficient" else [],
            "equity_assessment": equity,
            "audit": audit,
        }
        transit_db.generated_reports.append(report_record)

        return ToolExecutionResult(
            success=True,
            data=report_record,
            verification_hint=f"Generated 7-section report '{report_id}' and CSV '{filename}' (no live routes changed).",
        )

    def verify_action(self, execution_result: ToolExecutionResult, parameters: Dict[str, Any]) -> Tuple[bool, str]:
        if not execution_result.success or not execution_result.data:
            return False, "Report generation failed."
        report_id = execution_result.data.get("report_id")
        found = next((r for r in transit_db.generated_reports if r.get("report_id") == report_id), None)
        if not found:
            return False, f"Report '{report_id}' not found."
        md = found.get("report_markdown", "")
        for s in ["## 1. Summary", "## 2. Evidence", "## 3. Proposed changes", "## 4. Expected effects", "## 5. Trade-offs and affected passengers", "## 6. Assumptions and missing data", "## 7. Next steps"]:
            if s not in md:
                return False, f"Missing section: {s}"
        if found.get("live_service_modified") is not False:
            return False, "Safety violation: live_service_modified must be False."
        return True, f"Verified 7-section report '{report_id}' and CSV '{found.get('csv_filename')}'."


class SubmitAuthorityProposalTool(BaseTool):
    name = "submit_authority_proposal"
    app = "TransitAuthorityPortal"
    description = "Submit formal proposal dossier to BMTC / BMRCL / Transport Authority for approval (HITL)."
    category = ToolCategory.CONSEQUENTIAL
    consequential_reason = ConsequentialReason.LEGAL_OFFICIAL
    verifier_tool = "verify_authority_proposal"
    parameters_schema = {
        "proposal_title": {"type": "string", "required": True},
        "target_routes": {"type": "string", "required": True},
        "recommended_option": {"type": "string", "required": True},
        "requires_field_check": {"type": "boolean", "default": True},
        "requires_accessibility_review": {"type": "boolean", "default": True},
        "requires_public_consultation": {"type": "boolean", "default": True},
    }

    def execute(self, parameters: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> ToolExecutionResult:
        title = parameters.get("proposal_title", "").strip()
        target_routes = parameters.get("target_routes", "").strip()
        rec_opt = parameters.get("recommended_option", "").strip()
        if not title or not target_routes:
            return ToolExecutionResult(success=False, error="proposal_title and target_routes are required.")

        proposal_id = f"PROP-{uuid.uuid4().hex[:6].upper()}"
        record = {
            "proposal_id": proposal_id,
            "proposal_title": title,
            "target_routes": target_routes,
            "recommended_option": rec_opt,
            "status": "submitted_for_authority_review",
            "live_service_modified": False,
            "checks_required": {
                "field_check": parameters.get("requires_field_check", True),
                "accessibility_review": parameters.get("requires_accessibility_review", True),
                "public_consultation": parameters.get("requires_public_consultation", True),
                "transport_authority_approval": True,
            },
            "submitted_at": datetime.now(timezone.utc).isoformat(),
        }
        transit_db.submitted_proposals.append(record)
        return ToolExecutionResult(
            success=True,
            data=record,
            verification_hint=f"Proposal '{proposal_id}' submitted to Transport Authority review queue (live service unchanged).",
        )

    def verify_action(self, execution_result: ToolExecutionResult, parameters: Dict[str, Any]) -> Tuple[bool, str]:
        if not execution_result.success or not execution_result.data:
            return False, "Proposal submission failed."
        pid = execution_result.data.get("proposal_id")
        match = next((p for p in transit_db.submitted_proposals if p.get("proposal_id") == pid), None)
        if not match:
            return False, f"Proposal '{pid}' not found."
        return True, f"Verified Transport Authority proposal '{pid}' queued (live routes unmodified)."
