"""Layer 4: LangGraph Multi-Agent Orchestrator for NammaRelay."""

import asyncio
import math
import time
import uuid
from typing import Any, AsyncIterator, TypedDict

from langgraph.graph import END, START, StateGraph

from .config import settings
from .gateway import GatewayUsage, nim_json_completion, nim_translate_summary
from .guardrails import run_input_guardrails
from .mcp_server import (
    audit_osm_station_walkability,
    check_live_disruption_feed,
    compute_google_transit_and_traffic,
    query_bengaluru_transit_memory,
    resolve_bengaluru_place,
    simulate_transfer_survival_sandbox,
)
from .rag import store
from .schemas import (
    A2AMessage,
    CoordinateRequest,
    CoordinationPlan,
    DispatcherRecommendation,
    GeoPoint,
    GuardrailReport,
    OSMAuditResult,
    SandboxSimulationResult,
    TraceStep,
    TransitLeg,
)


class AgentState(TypedDict, total=False):
    run_id: str
    request: CoordinateRequest
    cleaned_prompt: str
    guardrail_report: GuardrailReport
    parsed_origin_text: str
    parsed_dest_text: str
    parsed_disruption: str
    estimated_riders: int
    origin: GeoPoint
    destination: GeoPoint
    rag_hits: list[dict[str, str]]
    transit_data: dict[str, Any]
    osm_audits: list[OSMAuditResult]
    disruption_analysis: dict[str, Any]
    sandbox_metrics: SandboxSimulationResult
    a2a_messages: list[A2AMessage]
    trace_steps: list[TraceStep]
    plan: CoordinationPlan
    usage: GatewayUsage
    start_ts: float
    events: list[dict[str, Any]]


def _haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    r = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng / 2) ** 2
    )
    return 2 * r * math.asin(math.sqrt(a))


def _record_langfuse_trace(plan: CoordinationPlan) -> None:
    """Optionally forward run telemetry to Langfuse when keys are configured."""
    if not (settings.langfuse_public_key and settings.langfuse_secret_key):
        return
    try:
        from langfuse import Langfuse  # noqa: PLC0415

        lf = Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
        trace = lf.trace(
            id=plan.run_id,
            name="nammarelay-coordination",
            session_id=plan.session_id,
            metadata={
                "role": plan.role,
                "origin": plan.origin.name,
                "destination": plan.destination.name,
                "survival_score": plan.transfer_survival_score,
                "brain_model": plan.brain_model_used,
            },
        )
        for st in plan.trace_steps:
            trace.span(
                name=st.step,
                metadata={"agent": st.agent, "duration_ms": st.duration_ms, "tokens": st.tokens},
                output=st.detail,
            )
        lf.flush()
    except Exception:
        pass


def _build_legs_from_google_route(
    route: dict[str, Any],
    origin: GeoPoint,
    destination: GeoPoint,
    risk_band: str,
) -> list[TransitLeg]:
    legs: list[TransitLeg] = []
    raw_steps = route.get("steps") or []
    for idx, st in enumerate(raw_steps):
        f_lat = st.get("from_lat") or origin.lat
        f_lng = st.get("from_lng") or origin.lng
        t_lat = st.get("to_lat") or destination.lat
        t_lng = st.get("to_lng") or destination.lng
        mode = st.get("mode", "WALK")
        if mode not in ("TRAIN", "METRO", "BUS", "WALK", "AUTO_OR_FEEDER"):
            mode = "BUS"

        risk_level: str = "LOW"
        if risk_band == "CRITICAL" and mode in ("BUS", "WALK"):
            risk_level = "HIGH"
        elif risk_band == "WATCH" and mode == "BUS":
            risk_level = "MODERATE"

        legs.append(
            TransitLeg(
                leg_index=idx + 1,
                mode=mode,  # type: ignore[arg-type]
                line_or_route=str(st.get("line") or mode),
                from_stop=str(st.get("from_stop") or origin.name),
                to_stop=str(st.get("to_stop") or destination.name),
                from_coords=GeoPoint(lat=f_lat, lng=f_lng, name=str(st.get("from_stop") or origin.name)),
                to_coords=GeoPoint(lat=t_lat, lng=t_lng, name=str(st.get("to_stop") or destination.name)),
                duration_minutes=max(1, int(st.get("duration_min") or 5)),
                distance_meters=int(st.get("distance_meters") or 0),
                polyline=st.get("polyline"),
                gate_or_bay_advice="",
                risk_level=risk_level,  # type: ignore[arg-type]
                notes=str(st.get("agency") or ""),
            )
        )
    return legs


def _synthesize_fallback_legs(
    origin: GeoPoint,
    destination: GeoPoint,
    is_plan_b: bool = False,
) -> list[TransitLeg]:
    """Create structured multi-modal fallback legs when Google Transit has sparse rural/suburban gaps."""
    dist_km = max(1.5, _haversine_km(origin.lat, origin.lng, destination.lat, destination.lng))
    mid_lat = (origin.lat + destination.lat) / 2
    mid_lng = (origin.lng + destination.lng) / 2
    hub_name = "Nearest Metro / Rail Interchange Hub"
    if not is_plan_b:
        return [
            TransitLeg(
                leg_index=1,
                mode="BUS",
                line_or_route="BMTC Feeder / Trunk Connector",
                from_stop=origin.name,
                to_stop=hub_name,
                from_coords=origin,
                to_coords=GeoPoint(lat=mid_lat, lng=mid_lng, name=hub_name),
                duration_minutes=max(8, round(dist_km * 1.4)),
                distance_meters=int(dist_km * 400),
                gate_or_bay_advice="Board at verified roadside bus bay near origin.",
                risk_level="MODERATE",
                notes="First-mile BMTC leg",
            ),
            TransitLeg(
                leg_index=2,
                mode="METRO",
                line_or_route="Namma Metro Rapid Spine",
                from_stop=hub_name,
                to_stop=destination.name,
                from_coords=GeoPoint(lat=mid_lat, lng=mid_lng, name=hub_name),
                to_coords=destination,
                duration_minutes=max(10, round(dist_km * 1.6)),
                distance_meters=int(dist_km * 600),
                gate_or_bay_advice="Use covered concourse / skywalk exit toward feeder bay.",
                risk_level="LOW",
                notes="High-reliability rail spine",
            ),
        ]
    return [
        TransitLeg(
            leg_index=1,
            mode="TRAIN",
            line_or_route="Suburban Rail / Metro Parallel Bypass",
            from_stop=origin.name,
            to_stop=hub_name,
            from_coords=origin,
            to_coords=GeoPoint(lat=mid_lat, lng=mid_lng, name=hub_name),
            duration_minutes=max(10, round(dist_km * 1.3)),
            distance_meters=int(dist_km * 550),
            gate_or_bay_advice="Enter via Foot-Over-Bridge concourse to skip surface junction choke.",
            risk_level="LOW",
            notes="Weather-resilient rail bypass",
        ),
        TransitLeg(
            leg_index=2,
            mode="AUTO_OR_FEEDER",
            line_or_route="BMTC MF-Series / Pooled Feeder Shuttle",
            from_stop=hub_name,
            to_stop=destination.name,
            from_coords=GeoPoint(lat=mid_lat, lng=mid_lng, name=hub_name),
            to_coords=destination,
            duration_minutes=max(8, round(dist_km * 1.1)),
            distance_meters=int(dist_km * 450),
            gate_or_bay_advice="Exit at designated feeder bay gate instead of crossing main arterial road.",
            risk_level="LOW",
            notes="Protected last-mile relay",
        ),
    ]


async def node_guardrail_intake(state: AgentState) -> dict[str, Any]:
    req = state["request"]
    usage = state["usage"]
    t0 = time.perf_counter()

    cleaned_prompt, report = await run_input_guardrails(
        prompt=req.prompt,
        origin_text=req.origin_text,
        destination_text=req.destination_text,
    )
    dur_ms = int((time.perf_counter() - t0) * 1000)

    trace = list(state.get("trace_steps") or [])
    trace.append(
        TraceStep(
            step="guardrail_intake",
            agent="NVIDIA NemoGuard & Safety Layer",
            detail=(
                f"Topic={report.topic_status}, Safety={report.safety_status}, "
                f"PII_Redacted={report.pii_redacted}. {report.reason}"
            ),
            duration_ms=dur_ms,
            model=settings.guard_topic_model,
        )
    )

    if not report.allowed:
        fallback_pt = GeoPoint(lat=12.9716, lng=77.5946, name="Bengaluru Central")
        blocked_plan = CoordinationPlan(
            run_id=state["run_id"],
            session_id=req.session_id,
            role=req.role,
            origin=req.origin_coords or fallback_pt,
            destination=req.destination_coords or fallback_pt,
            headline="Request Blocked by Safety & Topic Guardrails",
            plain_summary=report.reason,
            target_language=req.target_language,
            transfer_survival_score=0,
            risk_band="CRITICAL",
            guardrail_report=report,
            sandbox_metrics=SandboxSimulationResult(
                survival_score_pct=0,
                primary_failure_risk="Guardrail block",
                weakest_handoff="N/A",
                plan_b_survival_pct=0,
            ),
            trace_steps=trace,
            total_latency_ms=dur_ms,
            brain_model_used=settings.guard_topic_model,
        )
        return {
            "cleaned_prompt": cleaned_prompt,
            "guardrail_report": report,
            "trace_steps": trace,
            "plan": blocked_plan,
        }

    # Parse origin/destination/disruption cleanly from prompt if user didn't pick explicit fields
    parsed_origin = (req.origin_text or "").strip()
    parsed_dest = (req.destination_text or "").strip()
    parsed_disruption = (req.disruption_signal or "").strip()
    estimated_riders = 95

    if not parsed_origin or not parsed_dest:
        t1 = time.perf_counter()
        sys_p = (
            "Extract Bengaluru transit trip fields from the user request. "
            "Return strict JSON: "
            '{"origin": string, "destination": string, "disruption": string, "estimated_riders": integer}. '
            "If origin or destination is vague, pick realistic Bengaluru station/area names implied by the text "
            "(never invent outside Bengaluru; if completely missing, use 'Majestic Bengaluru' / 'MG Road Bengaluru')."
        )
        parsed_json, res_meta = await nim_json_completion(
            system_prompt=sys_p,
            user_prompt=f"Prompt: {cleaned_prompt}\nExplicit origin: {parsed_origin}\nExplicit destination: {parsed_dest}\nDisruption: {parsed_disruption}",
            model=settings.worker_model,
            max_tokens=450,
            usage_tracker=usage,
        )
        if parsed_json:
            parsed_origin = parsed_origin or str(parsed_json.get("origin") or "Majestic Bengaluru")
            parsed_dest = parsed_dest or str(parsed_json.get("destination") or "Indiranagar Bengaluru")
            parsed_disruption = parsed_disruption or str(parsed_json.get("disruption") or "")
            estimated_riders = int(parsed_json.get("estimated_riders") or 95)
        trace.append(
            TraceStep(
                step="intent_extraction",
                agent="Intent Parser Worker",
                detail=f"Extracted trip '{parsed_origin}' -> '{parsed_dest}' (disruption='{parsed_disruption or 'none'}').",
                duration_ms=int((time.perf_counter() - t1) * 1000),
                tokens=res_meta.get("tokens", 0),
                model=res_meta.get("model"),
            )
        )

    return {
        "cleaned_prompt": cleaned_prompt,
        "guardrail_report": report,
        "parsed_origin_text": parsed_origin or "Majestic Bengaluru",
        "parsed_dest_text": parsed_dest or "Indiranagar Bengaluru",
        "parsed_disruption": parsed_disruption,
        "estimated_riders": estimated_riders,
        "trace_steps": trace,
    }


def _route_after_guardrail(state: AgentState) -> str:
    if not state["guardrail_report"].allowed:
        return "end_blocked"
    return "resolve_and_rag"


async def node_resolve_and_rag(state: AgentState) -> dict[str, Any]:
    req = state["request"]
    t0 = time.perf_counter()
    trace = list(state["trace_steps"])

    origin_task = (
        asyncio.sleep(0, result=req.origin_coords.model_dump())
        if req.origin_coords
        else resolve_bengaluru_place(state["parsed_origin_text"])
    )
    dest_task = (
        asyncio.sleep(0, result=req.destination_coords.model_dump())
        if req.destination_coords
        else resolve_bengaluru_place(state["parsed_dest_text"])
    )
    rag_task = query_bengaluru_transit_memory(
        f"{state['cleaned_prompt']} {state['parsed_origin_text']} {state['parsed_dest_text']} {state['parsed_disruption']}",
        top_k=3,
    )

    origin_res, dest_res, rag_hits = await asyncio.gather(origin_task, dest_task, rag_task)

    origin = (
        GeoPoint(**origin_res)
        if isinstance(origin_res, dict) and "lat" in origin_res
        else GeoPoint(lat=12.9767, lng=77.5713, name=state["parsed_origin_text"])
    )
    destination = (
        GeoPoint(**dest_res)
        if isinstance(dest_res, dict) and "lat" in dest_res
        else GeoPoint(lat=12.9716, lng=77.5946, name=state["parsed_dest_text"])
    )

    dur_ms = int((time.perf_counter() - t0) * 1000)
    trace.append(
        TraceStep(
            step="resolve_and_rag",
            agent="Places API (New) & Chroma RAG",
            detail=(
                f"Resolved {origin.name} ({origin.lat:.4f},{origin.lng:.4f}) -> "
                f"{destination.name} ({destination.lat:.4f},{destination.lng:.4f}); "
                f"retrieved {len(rag_hits)} Chroma operational docs via {settings.embed_model}."
            ),
            duration_ms=dur_ms,
            model=settings.embed_model,
        )
    )
    return {
        "origin": origin,
        "destination": destination,
        "rag_hits": rag_hits,
        "trace_steps": trace,
    }


async def node_parallel_specialists(state: AgentState) -> dict[str, Any]:
    origin = state["origin"]
    destination = state["destination"]
    usage = state["usage"]
    trace = list(state["trace_steps"])
    a2a_msgs = list(state.get("a2a_messages") or [])

    t0 = time.perf_counter()

    # A2A Agent 1: Google Routes TRANSIT + DRIVE Traffic Ratio
    transit_coro = compute_google_transit_and_traffic(
        origin_lat=origin.lat,
        origin_lng=origin.lng,
        origin_name=origin.name,
        dest_lat=destination.lat,
        dest_lng=destination.lng,
        dest_name=destination.name,
    )
    # A2A Agent 3: Live disruption lookup + LLM severity assessment
    tavily_coro = check_live_disruption_feed(f"{origin.name} {destination.name}")

    transit_data, live_feed_note = await asyncio.gather(transit_coro, tavily_coro)

    # Identify transfer coordinates from Google Routes steps for OSM Walkway & Gate audit
    audit_targets: list[tuple[float, float, str]] = []
    routes = transit_data.get("transit_routes") or []
    if routes:
        for st in routes[0].get("steps") or []:
            if st.get("mode") in ("METRO", "TRAIN", "BUS") and st.get("to_lat") and st.get("to_lng"):
                name = str(st.get("to_stop") or "Transfer Hub")
                if not any(t[2] == name for t in audit_targets):
                    audit_targets.append((float(st["to_lat"]), float(st["to_lng"]), name))
            if len(audit_targets) >= 2:
                break
    if not audit_targets:
        mid_lat = (origin.lat + destination.lat) / 2
        mid_lng = (origin.lng + destination.lng) / 2
        audit_targets = [(mid_lat, mid_lng, f"{origin.name} / Mid-Corridor Interchange")]

    osm_tasks = [audit_osm_station_walkability(lat, lng, name) for lat, lng, name in audit_targets]

    # Fast worker LLM scores disruption shock & operational risks
    disruption_prompt = (
        f"Trip: {origin.name} -> {destination.name}\n"
        f"User prompt: {state['cleaned_prompt']}\n"
        f"Injected disruption signal: {state['parsed_disruption'] or 'Normal peak Bengaluru conditions'}\n"
        f"Google DRIVE congestion ratio (live/static): {transit_data.get('congestion_ratio', 1.35)}x\n"
        f"Transit routes found: {len(routes)}\n"
        f"Live feed snippet: {live_feed_note}\n"
        "Return strict JSON: "
        '{"disruption_severity": float_0_to_1, "base_buffer_minutes": float_1_to_15, '
        '"summary": string, "recommended_pivot_hint": string}'
    )
    pulse_coro = nim_json_completion(
        system_prompt="You are the Bengaluru Rail & Metro Pulse Analyst. Assess disruption severity accurately.",
        user_prompt=disruption_prompt,
        model=settings.worker_model,
        max_tokens=500,
        usage_tracker=usage,
    )

    *osm_raw_results, (pulse_json, pulse_meta) = await asyncio.gather(*osm_tasks, pulse_coro)
    osm_audits = [OSMAuditResult(**r) for r in osm_raw_results]

    congestion = float(transit_data.get("congestion_ratio") or 1.35)
    combined_signal = (state["cleaned_prompt"] + " " + state["parsed_disruption"]).lower()
    has_disruption_words = any(
        w in combined_signal
        for w in ("delay", "late", "fault", "rain", "waterlog", "jam", "stuck", "miss", "cancel", "halt", "surge")
    )
    llm_sev = float((pulse_json or {}).get("disruption_severity") or (0.68 if has_disruption_words else 0.22))
    llm_buf = float((pulse_json or {}).get("base_buffer_minutes") or (4.5 if has_disruption_words else 8.0))
    if has_disruption_words:
        llm_sev = max(0.62, llm_sev)
        llm_buf = min(5.0, llm_buf)

    disruption_analysis = {
        "disruption_severity": round(min(1.0, llm_sev), 2),
        "base_buffer_minutes": round(max(1.5, llm_buf), 1),
        "summary": str((pulse_json or {}).get("summary") or f"Congestion ratio {congestion}x; transfer buffer requires active monitoring."),
        "recommended_pivot_hint": str((pulse_json or {}).get("recommended_pivot_hint") or "Use high-reliability Metro/Suburban Rail spine with verified feeder gate."),
        "live_feed_note": live_feed_note,
    }

    a2a_msgs.extend(
        [
            A2AMessage(
                sender="bmtc-routes-watcher",
                recipient="nammarelay-brain-orchestrator",
                intent="TRANSIT_TELEMETRY_REPORT",
                summary=f"Found {len(routes)} Google Transit routes; road congestion ratio is {congestion}x.",
                data={"routes_count": len(routes), "congestion_ratio": congestion},
            ),
            A2AMessage(
                sender="osm-gate-auditor",
                recipient="nammarelay-brain-orchestrator",
                intent="WALKABILITY_GATE_AUDIT",
                summary="; ".join(f"{a.hub_name}: {a.recommended_exit}" for a in osm_audits),
                data={"audits": [a.model_dump() for a in osm_audits]},
            ),
            A2AMessage(
                sender="rail-metro-pulse-analyst",
                recipient="nammarelay-brain-orchestrator",
                intent="DISRUPTION_PULSE_ASSESSMENT",
                summary=disruption_analysis["summary"],
                data=disruption_analysis,
            ),
        ]
    )

    dur_ms = int((time.perf_counter() - t0) * 1000)
    trace.append(
        TraceStep(
            step="parallel_a2a_specialists",
            agent="A2A Parallel Fan-Out (Routes + OSM + Pulse)",
            detail=(
                f"Routes={len(routes)}, Congestion={congestion}x, "
                f"OSM Hubs={len(osm_audits)}, Severity={disruption_analysis['disruption_severity']:.2f}"
            ),
            duration_ms=dur_ms,
            tokens=pulse_meta.get("tokens", 0),
            model=pulse_meta.get("model"),
        )
    )
    return {
        "transit_data": transit_data,
        "osm_audits": osm_audits,
        "disruption_analysis": disruption_analysis,
        "a2a_messages": a2a_msgs,
        "trace_steps": trace,
    }


async def node_sandbox_simulation(state: AgentState) -> dict[str, Any]:
    t0 = time.perf_counter()
    trace = list(state["trace_steps"])
    a2a_msgs = list(state["a2a_messages"])

    routes = state["transit_data"].get("transit_routes") or []
    if routes:
        transit_steps = [
            st for st in (routes[0].get("steps") or []) if st.get("mode") in ("METRO", "TRAIN", "BUS")
        ]
        leg_count = max(1, len(transit_steps))
    else:
        leg_count = 2
    raw_crossings = sum(a.crossings_count for a in state["osm_audits"])
    effective_crossings = min(5, max(1, round(raw_crossings / 4))) if raw_crossings > 0 else 1
    congestion = float(state["transit_data"].get("congestion_ratio") or 1.35)
    sev = float(state["disruption_analysis"].get("disruption_severity") or 0.4)
    buf = float(state["disruption_analysis"].get("base_buffer_minutes") or 6.0)

    sim_dict = simulate_transfer_survival_sandbox(
        leg_count=leg_count,
        congestion_ratio=congestion,
        disruption_severity=sev,
        walk_crossings=effective_crossings,
        base_buffer_minutes=buf,
        estimated_arriving_riders=state.get("estimated_riders", 95),
    )
    sim = SandboxSimulationResult(**sim_dict)

    a2a_msgs.append(
        A2AMessage(
            sender="sandbox-risk-simulator",
            recipient="nammarelay-brain-orchestrator",
            intent="SANDBOX_RISK_RESULT",
            summary=(
                f"Survival={sim.survival_score_pct}%, PlanB={sim.plan_b_survival_pct}%, "
                f"Hold={sim.recommended_hold_minutes}m saves ~{sim.passengers_saved_estimate} riders."
            ),
            data=sim.model_dump(),
        )
    )
    dur_ms = int((time.perf_counter() - t0) * 1000)
    trace.append(
        TraceStep(
            step="sandbox_simulation",
            agent="Restricted Python Sandbox (-I)",
            detail=(
                f"Monte Carlo 600 trials (hash={sim.script_hash}): "
                f"Survival={sim.survival_score_pct}%, Plan-B={sim.plan_b_survival_pct}%"
            ),
            duration_ms=dur_ms,
            model=sim.sandbox_runtime,
        )
    )
    return {
        "sandbox_metrics": sim,
        "a2a_messages": a2a_msgs,
        "trace_steps": trace,
    }


async def node_brain_synthesis(state: AgentState) -> dict[str, Any]:
    req = state["request"]
    usage = state["usage"]
    origin = state["origin"]
    destination = state["destination"]
    sim = state["sandbox_metrics"]
    routes = state["transit_data"].get("transit_routes") or []
    osm_audits = state["osm_audits"]
    rag_hits = state["rag_hits"]
    trace = list(state["trace_steps"])

    t0 = time.perf_counter()
    survival = sim.survival_score_pct
    risk_band: str = "SAFE" if survival >= 72 else ("WATCH" if survival >= 48 else "CRITICAL")
    auto_pivot = survival < 72

    primary_legs = (
        _build_legs_from_google_route(routes[0], origin, destination, risk_band)
        if routes
        else _synthesize_fallback_legs(origin, destination, is_plan_b=False)
    )
    if len(routes) > 1:
        plan_b_legs = _build_legs_from_google_route(routes[1], origin, destination, "SAFE")
    else:
        plan_b_legs = _synthesize_fallback_legs(origin, destination, is_plan_b=True)

    # Inject real OSM exit guidance onto walking/transfer legs
    osm_advice_list = [f"{a.hub_name}: {a.recommended_exit} ({a.safety_note})" for a in osm_audits]
    for leg in primary_legs:
        if not leg.gate_or_bay_advice and osm_audits:
            leg.gate_or_bay_advice = osm_audits[0].recommended_exit

    # Ask Chief Coordination Brain (Nemotron Ultra 550B -> Super VL 120B fallback) to synthesize plain-English strategy
    compact_legs = [
        f"Leg {l.leg_index}: {l.mode} ({l.line_or_route}) {l.from_stop} -> {l.to_stop} ({l.duration_minutes} min)"
        for l in primary_legs
    ]
    compact_rag = [f"- {h['title']}: {h['content'][:180]}" for h in rag_hits]

    brain_sys = (
        "You are NammaRelay, Bengaluru's Multi-Modal Transport Coordination AI Brain coordinating Buses (BMTC), "
        "Namma Metro, and Trains/Suburban Rail. Write in VERY SIMPLE, clear everyday English so any commuter or "
        "transit dispatcher understands the situation in 5 seconds. "
        "Return strict JSON only: "
        '{"headline": string, "plain_summary": string, "plan_b_headline": string, '
        '"gate_tips": [string, ...], "dispatcher_headline": string, "dispatcher_rationale": string, '
        '"dispatcher_action_type": "HOLD_FEEDER_BUS"|"DISPATCH_CONTINGENCY_SHUTTLE"|"SYNC_PLATFORM_DISPLAY"}'
    )
    brain_user = (
        f"Role: {req.role}\n"
        f"User Query: {state['cleaned_prompt']}\n"
        f"Origin: {origin.name} | Destination: {destination.name}\n"
        f"Transfer Survival Score: {survival}% ({risk_band}) | Plan-B Survival: {sim.plan_b_survival_pct}%\n"
        f"Weakest Handoff: {sim.weakest_handoff}\n"
        f"Disruption Assessment: {state['disruption_analysis']['summary']}\n"
        f"Pivot Hint: {state['disruption_analysis']['recommended_pivot_hint']}\n"
        f"Primary Route Legs:\n" + "\n".join(compact_legs) + "\n"
        f"OSM Gate Audits:\n" + "\n".join(osm_advice_list) + "\n"
        f"Bengaluru Memory (RAG):\n" + "\n".join(compact_rag) + "\n"
        f"Sandbox Feeder Hold Estimate: Hold {sim.recommended_hold_minutes} min saves ~{sim.passengers_saved_estimate} riders "
        f"(downstream delay {sim.downstream_delay_penalty_min} min)."
    )

    brain_json, brain_meta = await nim_json_completion(
        system_prompt=brain_sys,
        user_prompt=brain_user,
        model=settings.brain_model,
        max_tokens=1600,
        usage_tracker=usage,
    )

    headline = (brain_json or {}).get("headline") or (
        f"{'Pivot Recommended' if auto_pivot else 'Transfer On Track'}: {origin.name} to {destination.name} ({survival}% survival)"
    )
    plain_summary = (brain_json or {}).get("plain_summary") or (
        f"Your current Train/Metro/Bus chain has a {survival}% chance of connecting smoothly because of "
        f"{state['disruption_analysis']['summary']} "
        f"{'Switch to the backup relay below to lift reliability to ' + str(sim.plan_b_survival_pct) + '%.' if auto_pivot else 'Proceed with the primary legs and verified exit gate.'}"
    )
    plan_b_headline = (brain_json or {}).get("plan_b_headline") or (
        f"Protected Plan-B Relay ({sim.plan_b_survival_pct}% survival) avoiding {sim.weakest_handoff}"
    )

    gate_tips = (brain_json or {}).get("gate_tips")
    if not isinstance(gate_tips, list) or not gate_tips:
        gate_tips = osm_advice_list

    # Translator step if user requested Kannada or Hindi
    translated_summary = None
    if req.target_language in ("kn", "hi"):
        translated_summary = await nim_translate_summary(
            plain_summary,
            target_language=req.target_language,
            usage_tracker=usage,
        )

    dispatcher_rec: DispatcherRecommendation | None = None
    if req.role == "dispatcher" or sim.recommended_hold_minutes > 0 or auto_pivot:
        action_type = (brain_json or {}).get("dispatcher_action_type") or (
            "HOLD_FEEDER_BUS" if sim.recommended_hold_minutes > 0 else "DISPATCH_CONTINGENCY_SHUTTLE"
        )
        if action_type not in ("HOLD_FEEDER_BUS", "DISPATCH_CONTINGENCY_SHUTTLE", "SYNC_PLATFORM_DISPLAY"):
            action_type = "HOLD_FEEDER_BUS"
        dispatcher_rec = DispatcherRecommendation(
            recommendation_id=f"rec-{uuid.uuid4().hex[:8]}",
            action_type=action_type,  # type: ignore[arg-type]
            headline=str(
                (brain_json or {}).get("dispatcher_headline")
                or f"Hold outgoing feeder bus {max(2, sim.recommended_hold_minutes)} mins for arriving riders"
            ),
            rationale=str(
                (brain_json or {}).get("dispatcher_rationale")
                or f"Sandbox simulation estimates holding {max(2, sim.recommended_hold_minutes)} mins rescues ~{max(35, sim.passengers_saved_estimate)} transferring commuters with only {sim.downstream_delay_penalty_min} min downstream impact."
            ),
            hold_minutes=max(2, sim.recommended_hold_minutes),
            estimated_riders_helped=max(35, sim.passengers_saved_estimate),
            requires_human_approval=True,
            approval_status="PENDING",
        )

    dur_ms = int((time.perf_counter() - t0) * 1000)
    trace.append(
        TraceStep(
            step="brain_synthesis",
            agent="Chief Coordinator Brain",
            detail=f"Synthesized {len(primary_legs)} primary legs, Plan-B relay, and {'HITL dispatch card' if dispatcher_rec else 'commuter brief'}.",
            duration_ms=dur_ms,
            tokens=brain_meta.get("tokens", 0),
            model=brain_meta.get("model"),
        )
    )

    total_latency_ms = int((time.perf_counter() - state["start_ts"]) * 1000)
    plan = CoordinationPlan(
        run_id=state["run_id"],
        session_id=req.session_id,
        role=req.role,
        origin=origin,
        destination=destination,
        headline=headline,
        plain_summary=plain_summary,
        translated_summary=translated_summary,
        target_language=req.target_language,
        transfer_survival_score=survival,
        risk_band=risk_band,  # type: ignore[arg-type]
        auto_pivot_triggered=auto_pivot,
        primary_legs=primary_legs,
        plan_b_headline=plan_b_headline,
        plan_b_legs=plan_b_legs,
        gate_and_walkway_advice=[str(g) for g in gate_tips],
        osm_audits=osm_audits,
        sandbox_metrics=sim,
        dispatcher_recommendation=dispatcher_rec,
        guardrail_report=state["guardrail_report"],
        a2a_messages=state["a2a_messages"],
        rag_sources=[h["title"] for h in rag_hits],
        trace_steps=trace,
        total_latency_ms=total_latency_ms,
        total_tokens=usage.total_tokens,
        brain_model_used=brain_meta.get("model") or settings.brain_model,
    )
    return {"plan": plan, "trace_steps": trace}


async def node_persist_and_observe(state: AgentState) -> dict[str, Any]:
    plan = state["plan"]
    store.save_run(plan.model_dump(), state["cleaned_prompt"])
    _record_langfuse_trace(plan)
    return {}


def build_coordination_graph():
    builder = StateGraph(AgentState)
    builder.add_node("guardrail_intake", node_guardrail_intake)
    builder.add_node("resolve_and_rag", node_resolve_and_rag)
    builder.add_node("parallel_specialists", node_parallel_specialists)
    builder.add_node("sandbox_simulation", node_sandbox_simulation)
    builder.add_node("brain_synthesis", node_brain_synthesis)
    builder.add_node("persist_and_observe", node_persist_and_observe)

    builder.add_edge(START, "guardrail_intake")
    builder.add_conditional_edges(
        "guardrail_intake",
        _route_after_guardrail,
        {
            "end_blocked": "persist_and_observe",
            "resolve_and_rag": "resolve_and_rag",
        },
    )
    builder.add_edge("resolve_and_rag", "parallel_specialists")
    builder.add_edge("parallel_specialists", "sandbox_simulation")
    builder.add_edge("sandbox_simulation", "brain_synthesis")
    builder.add_edge("brain_synthesis", "persist_and_observe")
    builder.add_edge("persist_and_observe", END)
    return builder.compile()


coordination_graph = build_coordination_graph()


async def run_coordination_pipeline(req: CoordinateRequest) -> CoordinationPlan:
    """Run the full LangGraph coordination pipeline and return the final plan."""
    initial_state: AgentState = {
        "run_id": f"nr-{uuid.uuid4().hex[:10]}",
        "request": req,
        "usage": GatewayUsage(),
        "start_ts": time.perf_counter(),
        "a2a_messages": [],
        "trace_steps": [],
    }
    final_state = await coordination_graph.ainvoke(initial_state)
    return final_state["plan"]


async def stream_coordination_pipeline(req: CoordinateRequest) -> AsyncIterator[dict[str, Any]]:
    """Stream step-by-step LangGraph progress events for the live UI Brain Trace."""
    initial_state: AgentState = {
        "run_id": f"nr-{uuid.uuid4().hex[:10]}",
        "request": req,
        "usage": GatewayUsage(),
        "start_ts": time.perf_counter(),
        "a2a_messages": [],
        "trace_steps": [],
    }
    yield {
        "event": "status",
        "data": {"step": "started", "run_id": initial_state["run_id"], "message": "Initializing NammaRelay Guardrails & NVIDIA NIM Brain..."},
    }

    final_plan: CoordinationPlan | None = None
    emitted_trace_count = 0
    async for chunk in coordination_graph.astream(initial_state, stream_mode="updates"):
        for _node_name, node_output in chunk.items():
            if not isinstance(node_output, dict):
                continue
            if "trace_steps" in node_output and node_output["trace_steps"]:
                steps = node_output["trace_steps"]
                for step_item in steps[emitted_trace_count:]:
                    yield {
                        "event": "trace",
                        "data": step_item.model_dump(),
                    }
                emitted_trace_count = len(steps)
            if "a2a_messages" in node_output and node_output["a2a_messages"]:
                yield {
                    "event": "a2a",
                    "data": [m.model_dump() for m in node_output["a2a_messages"][-3:]],
                }
            if "plan" in node_output and node_output["plan"] is not None:
                final_plan = node_output["plan"]

    if final_plan is not None:
        yield {
            "event": "plan",
            "data": final_plan.model_dump(),
        }
    yield {"event": "done", "data": {"status": "completed"}}
