"use client";

import React, { useMemo, useState } from "react";
import { APIProvider } from "@vis.gl/react-google-maps";
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  Bus,
  Check,
  CheckCircle2,
  Cpu,
  Footprints,
  Languages,
  Loader2,
  Network,
  ShieldCheck,
  Sparkles,
  TrainFront,
  TramFront,
  UserCheck,
  X,
} from "lucide-react";
import type {
  A2AMessage,
  CoordinationPlan,
  GeoPoint,
  TraceStep,
  TransitLeg,
} from "@/types/nammarelay";
import { PlacesAutocompleteInput } from "./PlacesAutocompleteInput";
import { TransitMapCanvas } from "./TransitMapCanvas";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "/apps/transport-coordination";
const MAPS_API_KEY = process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY || "";

const DISRUPTION_CHIPS = [
  { label: "Normal Peak", value: "" },
  { label: "Train Delayed 20m", value: "Incoming train is delayed by 20 minutes before interchange." },
  { label: "Heavy Rain + Traffic", value: "Monsoon evening rain causing heavy arterial congestion and bus bunching." },
  { label: "Metro Fault Surge", value: "Temporary Metro technical halt pushing crowd onto surface feeder bays." },
];

function ModeIcon({ mode }: { mode: TransitLeg["mode"] }) {
  switch (mode) {
    case "METRO":
      return <TramFront className="w-4 h-4 text-metroPurple" />;
    case "TRAIN":
      return <TrainFront className="w-4 h-4 text-ink" />;
    case "BUS":
    case "AUTO_OR_FEEDER":
      return <Bus className="w-4 h-4 text-steel" />;
    default:
      return <Footprints className="w-4 h-4 text-safeMint" />;
  }
}

export function LiveDemoStudio({
  onPlanCompleted,
}: {
  onPlanCompleted: () => void;
}) {
  const [originText, setOriginText] = useState("");
  const [destinationText, setDestinationText] = useState("");
  const [originCoords, setOriginCoords] = useState<GeoPoint | null>(null);
  const [destinationCoords, setDestinationCoords] = useState<GeoPoint | null>(null);
  const [prompt, setPrompt] = useState(
    "Check whether my Train -> Metro -> BMTC Bus connection will hold right now, audit safe exit gates, and build a backup relay if risk is high."
  );
  const [role, setRole] = useState<"commuter" | "dispatcher">("commuter");
  const [targetLang, setTargetLang] = useState<"en" | "kn" | "hi">("en");
  const [disruptionSignal, setDisruptionSignal] = useState("");

  const [loading, setLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string>("");
  const [liveTrace, setLiveTrace] = useState<TraceStep[]>([]);
  const [liveA2A, setLiveA2A] = useState<A2AMessage[]>([]);
  const [plan, setPlan] = useState<CoordinationPlan | null>(null);
  const [showPlanB, setShowPlanB] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [decisionLoading, setDecisionLoading] = useState(false);

  const displayedLegs = useMemo(() => {
    if (!plan) return [];
    return showPlanB && plan.plan_b_legs.length > 0 ? plan.plan_b_legs : plan.primary_legs;
  }, [plan, showPlanB]);

  const handleCoordinate = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setLoading(true);
    setLiveTrace([]);
    setLiveA2A([]);
    setPlan(null);
    setShowPlanB(false);
    setStatusMessage("Connecting to NammaRelay LangGraph Orchestrator...");

    const composedPrompt =
      originText.trim() && destinationText.trim()
        ? `${prompt.trim()} (From: ${originText.trim()} To: ${destinationText.trim()})`
        : prompt.trim();

    try {
      const resp = await fetch(`${API_BASE}/api/coordinate/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          prompt: composedPrompt,
          origin_text: originText.trim() || null,
          destination_text: destinationText.trim() || null,
          origin_coords: originCoords,
          destination_coords: destinationCoords,
          role,
          target_language: targetLang,
          disruption_signal: disruptionSignal || null,
          session_id: "web-demo-session",
        }),
      });

      if (!resp.ok || !resp.body) {
        throw new Error(`Backend responded with HTTP ${resp.status}`);
      }

      const reader = resp.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let currentEvent = "message";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });

        const lines = buffer.split(/\r?\n/);
        buffer = lines.pop() ?? "";

        for (const rawLine of lines) {
          const line = rawLine.trim();
          if (!line) {
            currentEvent = "message";
            continue;
          }
          if (line.startsWith("event:")) {
            currentEvent = line.slice(6).trim();
          } else if (line.startsWith("data:")) {
            const rawJson = line.slice(5).trim();
            if (!rawJson) continue;
            try {
              const payload = JSON.parse(rawJson);
              if (currentEvent === "status") {
                setStatusMessage(payload.message || "Coordinating...");
              } else if (currentEvent === "trace") {
                setLiveTrace((prev) => [...prev, payload as TraceStep]);
              } else if (currentEvent === "a2a") {
                setLiveA2A(payload as A2AMessage[]);
              } else if (currentEvent === "plan") {
                const receivedPlan = payload as CoordinationPlan;
                setPlan(receivedPlan);
                setShowPlanB(receivedPlan.auto_pivot_triggered);
                setStatusMessage("Coordination complete.");
                onPlanCompleted();
              }
            } catch {
              // ignore partial frame
            }
          }
        }
      }
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? `${err.message} — ensure the FastAPI backend is running on ${API_BASE}.`
          : "Failed to contact coordination backend."
      );
    } finally {
      setLoading(false);
    }
  };

  const handleDispatcherDecision = async (decision: "APPROVE" | "REJECT") => {
    if (!plan?.dispatcher_recommendation) return;
    setDecisionLoading(true);
    try {
      const resp = await fetch(`${API_BASE}/api/dispatch/${plan.run_id}/decision`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          decision,
          decided_by: "Bengaluru Control Coordinator",
          note:
            decision === "APPROVE"
              ? "Approved feeder hold / shuttle sync via Live Demo Studio."
              : "Rejected fleet action to preserve downstream headway.",
        }),
      });
      if (resp.ok) {
        const body = await resp.json();
        setPlan((prev) =>
          prev ? { ...prev, dispatcher_recommendation: body.recommendation } : prev
        );
        onPlanCompleted();
      }
    } finally {
      setDecisionLoading(false);
    }
  };

  const survivalColor =
    !plan
      ? "text-steel"
      : plan.risk_band === "SAFE"
        ? "text-safeMint"
        : plan.risk_band === "WATCH"
          ? "text-amber-600"
          : "text-red-600";

  return (
    <section
      id="live-demo"
      className="py-20 px-4 sm:px-8 bg-steel text-white relative overflow-hidden"
    >
      <div className="max-w-7xl mx-auto space-y-8 relative z-10">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider bg-white/15 text-white px-3 py-1 rounded-full">
              <Sparkles className="w-3.5 h-3.5" /> Real-Time Agent Studio
            </span>
            <h2 className="mt-3 text-3xl sm:text-4xl font-bold tracking-tight">
              Test NammaRelay Live Anywhere in Bengaluru
            </h2>
            <p className="mt-2 text-blue-100 text-sm sm:text-base">
              Pick any two Bengaluru locations, choose a disruption condition, and watch the
              NVIDIA NIM Brain coordinate Routes API, OpenStreetMap gates, Chroma RAG, and our
              Python Sandbox in real time.
            </p>
          </div>
          <div className="inline-flex rounded-xl bg-white/15 p-1 backdrop-blur-sm self-start">
            <button
              type="button"
              onClick={() => setRole("commuter")}
              className={`px-3.5 py-2 rounded-lg text-xs font-bold transition ${
                role === "commuter"
                  ? "bg-white text-ink shadow"
                  : "text-blue-100 hover:text-white"
              }`}
            >
              Commuter Shield
            </button>
            <button
              type="button"
              onClick={() => setRole("dispatcher")}
              className={`px-3.5 py-2 rounded-lg text-xs font-bold transition ${
                role === "dispatcher"
                  ? "bg-white text-ink shadow"
                  : "text-blue-100 hover:text-white"
              }`}
            >
              Dispatcher Copilot
            </button>
          </div>
        </div>

        <APIProvider apiKey={MAPS_API_KEY} version="beta" region="IN" language="en">
          <div className="grid lg:grid-cols-12 gap-6 items-start">
            {/* LEFT PANEL: Open Bengaluru Inputs & Controls */}
            <form
              onSubmit={handleCoordinate}
              className="lg:col-span-4 bg-white text-ink rounded-3xl p-5 sm:p-6 shadow-xl space-y-4"
            >
              <PlacesAutocompleteInput
                label="Origin (Any Bengaluru Stop / Station)"
                placeholder="Search origin via Google Places..."
                value={originText}
                onChangeText={setOriginText}
                onSelectPoint={setOriginCoords}
                dotColorClass="bg-ink"
              />

              <PlacesAutocompleteInput
                label="Destination (Any Bengaluru Destination)"
                placeholder="Search destination via Google Places..."
                value={destinationText}
                onChangeText={setDestinationText}
                onSelectPoint={setDestinationCoords}
                dotColorClass="bg-safeMint"
              />

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-slatecopy mb-1.5">
                  Simulate Condition (Optional)
                </label>
                <div className="flex flex-wrap gap-1.5">
                  {DISRUPTION_CHIPS.map((chip) => {
                    const active = disruptionSignal === chip.value;
                    return (
                      <button
                        key={chip.label}
                        type="button"
                        onClick={() => setDisruptionSignal(chip.value)}
                        className={`px-2.5 py-1.5 rounded-lg text-xs font-semibold border transition ${
                          active
                            ? "bg-steel text-white border-steel"
                            : "bg-canvas text-slatecopy border-slate-200 hover:border-steel/50"
                        }`}
                      >
                        {chip.label}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold uppercase tracking-wider text-slatecopy mb-1.5">
                  Your Transit Question
                </label>
                <textarea
                  rows={3}
                  value={prompt}
                  onChange={(e) => setPrompt(e.target.value)}
                  placeholder="Describe your train, metro, or bus transfer situation..."
                  className="w-full p-3 text-sm bg-canvas border border-slate-200 rounded-xl text-ink focus:outline-none focus:ring-2 focus:ring-steel/30 focus:border-steel"
                />
              </div>

              <div className="flex items-center justify-between gap-3 pt-1">
                <div className="flex items-center gap-1.5">
                  <Languages className="w-4 h-4 text-steel" />
                  <select
                    aria-label="Output Language"
                    value={targetLang}
                    onChange={(e) => setTargetLang(e.target.value as "en" | "kn" | "hi")}
                    className="text-xs font-semibold bg-canvas border border-slate-200 rounded-lg px-2.5 py-1.5 text-ink"
                  >
                    <option value="en">English</option>
                    <option value="kn">ಕನ್ನಡ (Kannada)</option>
                    <option value="hi">हिन्दी (Hindi)</option>
                  </select>
                </div>

                <button
                  type="submit"
                  disabled={loading}
                  className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-ink text-white text-sm font-bold hover:bg-slate-800 disabled:opacity-60 transition shadow-sm"
                >
                  {loading ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" /> Coordinating...
                    </>
                  ) : (
                    <>
                      Coordinate Now <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              </div>

              {errorMsg && (
                <div className="p-3 rounded-xl bg-red-50 border border-red-200 text-xs text-red-700">
                  {errorMsg}
                </div>
              )}
            </form>

            {/* CENTER PANEL: Live Google Map + Multi-Modal Relay Plan */}
            <div className="lg:col-span-5 space-y-4">
              <div className="bg-white text-ink rounded-3xl p-4 shadow-xl space-y-4">
                <TransitMapCanvas plan={plan} showPlanB={showPlanB} />

                {!plan && (
                  <div className="p-4 rounded-2xl bg-canvas border border-slate-200 text-sm text-slatecopy">
                    <div className="font-semibold text-ink mb-1">
                      Ready to Coordinate Multi-Modal Transfers
                    </div>
                    Enter any Bengaluru origin and destination on the left (or type them inside
                    your question) and click <strong>Coordinate Now</strong>. Live Google Transit
                    routes, OpenStreetMap gate audits, and Plan-B pivots will render here.
                  </div>
                )}

                {plan && (
                  <div className="space-y-4">
                    {/* Survival Header */}
                    <div className="flex flex-wrap items-center justify-between gap-3 p-4 rounded-2xl bg-canvas border border-slate-200">
                      <div>
                        <div className="text-xs font-semibold uppercase tracking-wider text-slatecopy">
                          Transfer Survival Score
                        </div>
                        <div className={`text-3xl font-extrabold ${survivalColor}`}>
                          {plan.transfer_survival_score}%{" "}
                          <span className="text-xs font-bold uppercase px-2 py-0.5 rounded-full bg-white border border-slate-200 align-middle">
                            {plan.risk_band}
                          </span>
                        </div>
                      </div>
                      <div className="text-right text-xs text-slatecopy space-y-0.5">
                        <div>
                          Plan-B Score:{" "}
                          <strong className="text-safeMint">
                            {plan.sandbox_metrics.plan_b_survival_pct}%
                          </strong>
                        </div>
                        <div className="font-mono text-[11px]">
                          {plan.total_latency_ms}ms · {plan.total_tokens} tok
                        </div>
                      </div>
                    </div>

                    {/* Plain-English Summary + Optional Kannada/Hindi Translation */}
                    <div className="space-y-2">
                      <h3 className="text-base font-bold text-ink">{plan.headline}</h3>
                      <p className="text-sm text-slatecopy leading-relaxed">
                        {plan.plain_summary}
                      </p>
                      {plan.translated_summary && (
                        <div className="p-3 rounded-xl bg-steel-soft border border-steel/20 text-sm text-ink">
                          <div className="text-[11px] font-bold uppercase text-steel mb-1">
                            Riva NIM Translation ({plan.target_language.toUpperCase()})
                          </div>
                          {plan.translated_summary}
                        </div>
                      )}
                    </div>

                    {/* Primary vs Plan-B Switcher */}
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => setShowPlanB(false)}
                        className={`flex-1 py-2 px-3 rounded-xl text-xs font-bold border transition ${
                          !showPlanB
                            ? "bg-ink text-white border-ink"
                            : "bg-canvas text-slatecopy border-slate-200"
                        }`}
                      >
                        Primary Chain ({plan.primary_legs.length} legs)
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowPlanB(true)}
                        className={`flex-1 py-2 px-3 rounded-xl text-xs font-bold border transition ${
                          showPlanB
                            ? "bg-safeMint text-white border-safeMint"
                            : "bg-canvas text-slatecopy border-slate-200"
                        }`}
                      >
                        Plan-B Relay ({plan.sandbox_metrics.plan_b_survival_pct}%)
                      </button>
                    </div>

                    {showPlanB && plan.plan_b_headline && (
                      <div className="text-xs font-semibold text-safeMint bg-emerald-50 border border-emerald-200 px-3 py-2 rounded-xl">
                        {plan.plan_b_headline}
                      </div>
                    )}

                    {/* Step-by-Step Legs */}
                    <div className="space-y-2 max-h-60 overflow-y-auto pr-1">
                      {displayedLegs.map((leg) => (
                        <div
                          key={`${showPlanB ? "b" : "a"}-${leg.leg_index}`}
                          className="p-3 rounded-xl bg-canvas border border-slate-200 flex items-start gap-3 text-xs"
                        >
                          <div className="p-2 rounded-lg bg-white border border-slate-200 shrink-0">
                            <ModeIcon mode={leg.mode} />
                          </div>
                          <div className="flex-1 space-y-0.5">
                            <div className="flex items-center justify-between gap-2 font-bold text-ink">
                              <span>
                                {leg.mode} · {leg.line_or_route}
                              </span>
                              <span className="font-mono text-slatecopy">
                                {leg.duration_minutes} min
                              </span>
                            </div>
                            <div className="text-slatecopy">
                              {leg.from_stop} → {leg.to_stop}
                            </div>
                            {leg.gate_or_bay_advice && (
                              <div className="text-[11px] text-steel-dark font-medium">
                                Gate Tip: {leg.gate_or_bay_advice}
                              </div>
                            )}
                          </div>
                        </div>
                      ))}
                    </div>

                    {/* OSM Gate & Walkway Guidance */}
                    {plan.gate_and_walkway_advice.length > 0 && (
                      <div className="p-3.5 rounded-2xl bg-amber-50/70 border border-amber-200 space-y-1">
                        <div className="text-xs font-bold text-ink flex items-center gap-1.5">
                          <Footprints className="w-4 h-4 text-amber-600" />
                          OpenStreetMap Exit & Crossing Audit
                        </div>
                        <ul className="list-disc pl-4 text-xs text-slatecopy space-y-1">
                          {plan.gate_and_walkway_advice.map((tip, i) => (
                            <li key={i}>{tip}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Human-in-the-Loop Dispatcher Recommendation */}
                    {plan.dispatcher_recommendation && (
                      <div className="p-4 rounded-2xl bg-steel-soft border border-steel/30 space-y-2.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-bold text-steel-dark flex items-center gap-1.5">
                            <UserCheck className="w-4 h-4" /> HITL Dispatcher Action
                          </span>
                          <span
                            className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                              plan.dispatcher_recommendation.approval_status === "APPROVED"
                                ? "bg-safeMint text-white"
                                : plan.dispatcher_recommendation.approval_status === "REJECTED"
                                  ? "bg-red-600 text-white"
                                  : "bg-amberSignal text-ink"
                            }`}
                          >
                            {plan.dispatcher_recommendation.approval_status}
                          </span>
                        </div>
                        <div className="text-sm font-bold text-ink">
                          {plan.dispatcher_recommendation.headline}
                        </div>
                        <p className="text-xs text-slatecopy">
                          {plan.dispatcher_recommendation.rationale}
                        </p>
                        {plan.dispatcher_recommendation.approval_status === "PENDING" && (
                          <div className="flex items-center gap-2 pt-1">
                            <button
                              type="button"
                              disabled={decisionLoading}
                              onClick={() => handleDispatcherDecision("APPROVE")}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-safeMint text-white text-xs font-bold hover:opacity-90 disabled:opacity-60"
                            >
                              <Check className="w-3.5 h-3.5" /> Approve Hold
                            </button>
                            <button
                              type="button"
                              disabled={decisionLoading}
                              onClick={() => handleDispatcherDecision("REJECT")}
                              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-white border border-slate-300 text-ink text-xs font-bold hover:bg-slate-50 disabled:opacity-60"
                            >
                              <X className="w-3.5 h-3.5" /> Reject
                            </button>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>

            {/* RIGHT PANEL: Live Streaming Brain Trace (SSE) + A2A + Sandbox */}
            <div className="lg:col-span-3 bg-ink text-white rounded-3xl p-5 shadow-xl space-y-4 border border-white/10">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm font-bold">
                  <Cpu className="w-4 h-4 text-amberSignal" /> Live Brain Trace
                </div>
                <span className="text-[11px] font-mono text-emerald-400">
                  {loading ? "STREAMING SSE" : plan ? "COMPLETED" : "IDLE"}
                </span>
              </div>

              {statusMessage && (
                <div className="text-xs text-blue-200 bg-white/5 border border-white/10 rounded-xl px-3 py-2">
                  {statusMessage}
                </div>
              )}

              <div className="space-y-2.5 max-h-[360px] overflow-y-auto pr-1">
                {liveTrace.length === 0 && !loading && (
                  <div className="text-xs text-slate-400 leading-relaxed py-6 text-center">
                    Run a trip query to inspect live NVIDIA NemoGuard checks, Chroma RAG retrieval,
                    A2A specialist fan-out, Python Sandbox Monte Carlo trials, and Nemotron Brain
                    synthesis.
                  </div>
                )}

                {liveTrace.map((st, idx) => (
                  <div
                    key={`${st.step}-${idx}`}
                    className="p-3 rounded-xl bg-white/5 border border-white/10 space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-xs font-bold text-white flex items-center gap-1.5">
                        <CheckCircle2 className="w-3.5 h-3.5 text-safeMint shrink-0" />
                        {st.agent}
                      </span>
                      <span className="text-[10px] font-mono text-slate-400">
                        {st.duration_ms}ms
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-300 leading-snug">{st.detail}</p>
                    {st.model && (
                      <div className="text-[10px] font-mono text-amberSignal/90">
                        {st.model} {st.tokens > 0 ? `· ${st.tokens} tok` : ""}
                      </div>
                    )}
                  </div>
                ))}
              </div>

              {/* A2A & Sandbox Summary */}
              {liveA2A.length > 0 && (
                <div className="pt-2 border-t border-white/10 space-y-2">
                  <div className="text-xs font-bold text-blue-200 flex items-center gap-1.5">
                    <Network className="w-3.5 h-3.5" /> A2A Agent Handoffs ({liveA2A.length})
                  </div>
                  <div className="space-y-1.5 max-h-36 overflow-y-auto">
                    {liveA2A.map((m, idx) => (
                      <div
                        key={idx}
                        className="text-[11px] bg-white/5 rounded-lg p-2 border border-white/5"
                      >
                        <span className="font-mono text-amberSignal">{m.sender}</span>{" "}
                        <span className="text-slate-400">({m.intent})</span>
                        <div className="text-slate-300 mt-0.5">{m.summary}</div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {plan && (
                <div className="pt-2 border-t border-white/10 text-[11px] space-y-1.5 text-slate-300">
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1 font-semibold text-white">
                      <ShieldCheck className="w-3.5 h-3.5 text-safeMint" /> Guardrails
                    </span>
                    <span className="font-mono">
                      {plan.guardrail_report.allowed ? "PASS" : "BLOCKED"}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="inline-flex items-center gap-1 font-semibold text-white">
                      <Bot className="w-3.5 h-3.5 text-steel" /> Sandbox Hash
                    </span>
                    <span className="font-mono">{plan.sandbox_metrics.script_hash || "N/A"}</span>
                  </div>
                  {!plan.guardrail_report.allowed && (
                    <div className="p-2 rounded-lg bg-red-500/20 border border-red-400/30 text-red-200 flex items-start gap-1.5">
                      <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                      <span>{plan.guardrail_report.reason}</span>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </APIProvider>
      </div>
    </section>
  );
}
