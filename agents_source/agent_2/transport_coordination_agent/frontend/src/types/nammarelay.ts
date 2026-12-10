export interface GeoPoint {
  lat: number;
  lng: number;
  name: string;
  address?: string | null;
  place_id?: string | null;
}

export interface TransitLeg {
  leg_index: number;
  mode: "TRAIN" | "METRO" | "BUS" | "WALK" | "AUTO_OR_FEEDER";
  line_or_route: string;
  from_stop: string;
  to_stop: string;
  from_coords?: GeoPoint | null;
  to_coords?: GeoPoint | null;
  duration_minutes: number;
  distance_meters: number;
  polyline?: string | null;
  gate_or_bay_advice: string;
  risk_level: "LOW" | "MODERATE" | "HIGH";
  notes: string;
}

export interface SandboxSimulationResult {
  survival_score_pct: number;
  primary_failure_risk: string;
  weakest_handoff: string;
  recommended_hold_minutes: number;
  passengers_saved_estimate: number;
  downstream_delay_penalty_min: number;
  plan_b_survival_pct: number;
  sandbox_runtime: string;
  script_hash: string;
}

export interface OSMAuditResult {
  hub_name: string;
  lat: number;
  lng: number;
  walkways_count: number;
  crossings_count: number;
  bus_stops_count: number;
  metro_entrances_count: number;
  recommended_exit: string;
  safety_note: string;
  source: string;
}

export interface DispatcherRecommendation {
  recommendation_id: string;
  action_type: "HOLD_FEEDER_BUS" | "DISPATCH_CONTINGENCY_SHUTTLE" | "SYNC_PLATFORM_DISPLAY" | "NONE";
  headline: string;
  rationale: string;
  hold_minutes: number;
  estimated_riders_helped: number;
  requires_human_approval: boolean;
  approval_status: "PENDING" | "APPROVED" | "REJECTED" | "NOT_REQUIRED";
  decided_by?: string | null;
  decision_note?: string | null;
}

export interface GuardrailReport {
  allowed: boolean;
  pii_redacted: boolean;
  redacted_fields: string[];
  topic_status: string;
  safety_status: string;
  reason: string;
}

export interface A2AMessage {
  sender: string;
  recipient: string;
  intent: string;
  summary: string;
  data: Record<string, unknown>;
}

export interface TraceStep {
  step: string;
  agent: string;
  detail: string;
  duration_ms: number;
  tokens: number;
  model?: string | null;
}

export interface CoordinationPlan {
  run_id: string;
  session_id: string;
  role: "commuter" | "dispatcher";
  origin: GeoPoint;
  destination: GeoPoint;
  headline: string;
  plain_summary: string;
  translated_summary?: string | null;
  target_language: "en" | "kn" | "hi";
  transfer_survival_score: number;
  risk_band: "SAFE" | "WATCH" | "CRITICAL";
  auto_pivot_triggered: boolean;
  primary_legs: TransitLeg[];
  plan_b_headline: string;
  plan_b_legs: TransitLeg[];
  gate_and_walkway_advice: string[];
  osm_audits: OSMAuditResult[];
  sandbox_metrics: SandboxSimulationResult;
  dispatcher_recommendation?: DispatcherRecommendation | null;
  guardrail_report: GuardrailReport;
  a2a_messages: A2AMessage[];
  rag_sources: string[];
  trace_steps: TraceStep[];
  total_latency_ms: number;
  total_tokens: number;
  brain_model_used: string;
}

export interface ObservabilityMetrics {
  total_runs: number;
  avg_latency_ms: number;
  total_tokens: number;
  avg_survival_score: number;
  total_pivots: number;
  guardrail_blocks: number;
  dispatcher_decisions: {
    approved: number;
    rejected: number;
    pending: number;
  };
  chroma_knowledge_docs: number;
  recent_runs: Array<{
    run_id: string;
    created_at: string;
    role: string;
    origin_name: string;
    destination_name: string;
    survival_score: number;
    risk_band: string;
    auto_pivot: number;
    total_latency_ms: number;
    total_tokens: number;
    brain_model: string;
  }>;
}

export interface EvalSuiteResult {
  total: number;
  passed: number;
  pass_rate_pct: number;
  total_duration_ms: number;
  cases: Array<{
    id: string;
    name: string;
    passed: boolean;
    checks: Record<string, boolean>;
    survival_score_pct: number;
    latency_ms: number;
    tokens: number;
    model: string;
  }>;
}
