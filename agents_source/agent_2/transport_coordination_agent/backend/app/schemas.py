"""Strict Pydantic schemas for NammaRelay multi-agent coordination, A2A, MCP, and API responses."""

from typing import Any, Literal
from pydantic import BaseModel, Field


class GeoPoint(BaseModel):
    lat: float
    lng: float
    name: str
    address: str | None = None
    place_id: str | None = None


class CoordinateRequest(BaseModel):
    prompt: str = Field(..., min_length=3, max_length=1500)
    origin_text: str | None = Field(default=None, max_length=250)
    destination_text: str | None = Field(default=None, max_length=250)
    origin_coords: GeoPoint | None = None
    destination_coords: GeoPoint | None = None
    role: Literal["commuter", "dispatcher"] = "commuter"
    target_language: Literal["en", "kn", "hi"] = "en"
    disruption_signal: str | None = Field(
        default=None,
        max_length=240,
        description="Optional disruption scenario injected in demo (e.g., rain, train delay, feeder stall).",
    )
    session_id: str = Field(default="default-session", max_length=120)


class A2AAgentCard(BaseModel):
    agent_id: str
    name: str
    role: str
    model: str
    protocol: str = "A2A/1.0 + MCP"
    capabilities: list[str]


class A2AMessage(BaseModel):
    sender: str
    recipient: str
    intent: str
    summary: str
    data: dict[str, Any] = Field(default_factory=dict)


class TransitLeg(BaseModel):
    leg_index: int
    mode: Literal["TRAIN", "METRO", "BUS", "WALK", "AUTO_OR_FEEDER"]
    line_or_route: str
    from_stop: str
    to_stop: str
    from_coords: GeoPoint | None = None
    to_coords: GeoPoint | None = None
    duration_minutes: int
    distance_meters: int = 0
    polyline: str | None = None
    gate_or_bay_advice: str = ""
    risk_level: Literal["LOW", "MODERATE", "HIGH"] = "LOW"
    notes: str = ""


class SandboxSimulationResult(BaseModel):
    survival_score_pct: int = Field(..., ge=0, le=100)
    primary_failure_risk: str
    weakest_handoff: str
    recommended_hold_minutes: int = 0
    passengers_saved_estimate: int = 0
    downstream_delay_penalty_min: float = 0.0
    plan_b_survival_pct: int = Field(..., ge=0, le=100)
    sandbox_runtime: str = "restricted-python-subprocess"
    script_hash: str = ""


class OSMAuditResult(BaseModel):
    hub_name: str
    lat: float
    lng: float
    walkways_count: int = 0
    crossings_count: int = 0
    bus_stops_count: int = 0
    metro_entrances_count: int = 0
    recommended_exit: str = ""
    safety_note: str = ""
    source: str = "osm-overpass"


class DispatcherRecommendation(BaseModel):
    recommendation_id: str
    action_type: Literal["HOLD_FEEDER_BUS", "DISPATCH_CONTINGENCY_SHUTTLE", "SYNC_PLATFORM_DISPLAY", "NONE"]
    headline: str
    rationale: str
    hold_minutes: int = 0
    estimated_riders_helped: int = 0
    requires_human_approval: bool = True
    approval_status: Literal["PENDING", "APPROVED", "REJECTED", "NOT_REQUIRED"] = "PENDING"
    decided_by: str | None = None
    decision_note: str | None = None


class GuardrailReport(BaseModel):
    allowed: bool = True
    pii_redacted: bool = False
    redacted_fields: list[str] = Field(default_factory=list)
    topic_status: str = "PASS"
    safety_status: str = "PASS"
    reason: str = ""


class TraceStep(BaseModel):
    step: str
    agent: str
    detail: str
    duration_ms: int = 0
    tokens: int = 0
    model: str | None = None


class CoordinationPlan(BaseModel):
    run_id: str
    session_id: str
    role: Literal["commuter", "dispatcher"]
    origin: GeoPoint
    destination: GeoPoint
    headline: str
    plain_summary: str
    translated_summary: str | None = None
    target_language: Literal["en", "kn", "hi"] = "en"
    transfer_survival_score: int = Field(..., ge=0, le=100)
    risk_band: Literal["SAFE", "WATCH", "CRITICAL"]
    auto_pivot_triggered: bool = False
    primary_legs: list[TransitLeg] = Field(default_factory=list)
    plan_b_headline: str = ""
    plan_b_legs: list[TransitLeg] = Field(default_factory=list)
    gate_and_walkway_advice: list[str] = Field(default_factory=list)
    osm_audits: list[OSMAuditResult] = Field(default_factory=list)
    sandbox_metrics: SandboxSimulationResult
    dispatcher_recommendation: DispatcherRecommendation | None = None
    guardrail_report: GuardrailReport
    a2a_messages: list[A2AMessage] = Field(default_factory=list)
    rag_sources: list[str] = Field(default_factory=list)
    trace_steps: list[TraceStep] = Field(default_factory=list)
    total_latency_ms: int = 0
    total_tokens: int = 0
    brain_model_used: str = ""


class DispatcherDecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT"]
    decided_by: str = Field(default="Control Room Coordinator", max_length=100)
    note: str = Field(default="", max_length=300)
