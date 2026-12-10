"use client";

import React, { useCallback, useEffect, useState } from "react";
import { Activity, CheckCircle2, Play, RefreshCw, ShieldAlert, XCircle } from "lucide-react";
import type { EvalSuiteResult, ObservabilityMetrics } from "@/types/nammarelay";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL || "/apps/transport-coordination";

export function ObservabilityPanel({ refreshSignal }: { refreshSignal: number }) {
  const [metrics, setMetrics] = useState<ObservabilityMetrics | null>(null);
  const [evalRes, setEvalRes] = useState<EvalSuiteResult | null>(null);
  const [runningEvals, setRunningEvals] = useState(false);

  const loadMetrics = useCallback(async () => {
    try {
      const resp = await fetch(`${API_BASE}/api/observability/metrics`);
      if (resp.ok) {
        setMetrics(await resp.json());
      }
    } catch {
      // ignore if backend starting up
    }
  }, []);

  useEffect(() => {
    loadMetrics();
  }, [loadMetrics, refreshSignal]);

  const handleRunEvals = async () => {
    setRunningEvals(true);
    try {
      const resp = await fetch(`${API_BASE}/api/evals/run`, { method: "POST" });
      if (resp.ok) {
        setEvalRes(await resp.json());
        await loadMetrics();
      }
    } finally {
      setRunningEvals(false);
    }
  };

  return (
    <section id="metrics" className="py-20 px-4 sm:px-8 bg-white border-t border-slate-200">
      <div className="max-w-6xl mx-auto space-y-8">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-steel bg-steel-soft px-3 py-1 rounded-full">
              <Activity className="w-3.5 h-3.5" /> Layer 9 · Observability & Live Evals
            </span>
            <h2 className="mt-3 text-3xl font-bold tracking-tight text-ink">
              Real Telemetry & Automated Agent Evals
            </h2>
            <p className="mt-2 text-slatecopy max-w-2xl text-sm sm:text-base">
              Every coordination run records latency, NVIDIA NIM token counts, guardrail blocks,
              Chroma knowledge hits, and Human-in-the-Loop dispatcher decisions inside SQLite.
            </p>
          </div>
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={loadMetrics}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl border border-slate-200 text-sm font-semibold text-ink hover:bg-canvas transition"
            >
              <RefreshCw className="w-4 h-4" /> Refresh Metrics
            </button>
            <button
              type="button"
              onClick={handleRunEvals}
              disabled={runningEvals}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-ink text-white text-sm font-semibold hover:bg-slate-800 disabled:opacity-60 transition"
            >
              <Play className="w-4 h-4" />
              {runningEvals ? "Running 3 Evals..." : "Run Eval Suite"}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
          <div className="p-4 rounded-2xl bg-canvas border border-slate-200">
            <div className="text-xs font-medium text-slatecopy">Total Runs</div>
            <div className="mt-1 text-2xl font-bold text-ink">{metrics?.total_runs ?? 0}</div>
          </div>
          <div className="p-4 rounded-2xl bg-canvas border border-slate-200">
            <div className="text-xs font-medium text-slatecopy">Avg Latency</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {metrics ? `${Math.round(metrics.avg_latency_ms)} ms` : "—"}
            </div>
          </div>
          <div className="p-4 rounded-2xl bg-canvas border border-slate-200">
            <div className="text-xs font-medium text-slatecopy">NIM Tokens Used</div>
            <div className="mt-1 text-2xl font-bold text-ink">
              {metrics?.total_tokens.toLocaleString() ?? 0}
            </div>
          </div>
          <div className="p-4 rounded-2xl bg-canvas border border-slate-200">
            <div className="text-xs font-medium text-slatecopy">Guardrail Blocks</div>
            <div className="mt-1 text-2xl font-bold text-ink">{metrics?.guardrail_blocks ?? 0}</div>
          </div>
          <div className="p-4 rounded-2xl bg-canvas border border-slate-200">
            <div className="text-xs font-medium text-slatecopy">Chroma Memory Docs</div>
            <div className="mt-1 text-2xl font-bold text-steel">
              {metrics?.chroma_knowledge_docs ?? 6}
            </div>
          </div>
        </div>

        {evalRes && (
          <div className="p-5 rounded-2xl bg-steel-soft border border-steel/20 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-bold text-ink flex items-center gap-2">
                <CheckCircle2 className="w-5 h-5 text-safeMint" />
                Eval Suite Score: {evalRes.passed}/{evalRes.total} Passed ({evalRes.pass_rate_pct}%)
              </div>
              <span className="text-xs font-mono text-slatecopy">
                Duration: {evalRes.total_duration_ms} ms
              </span>
            </div>
            <div className="grid md:grid-cols-3 gap-3">
              {evalRes.cases.map((c) => (
                <div key={c.id} className="p-3.5 rounded-xl bg-white border border-slate-200 text-xs space-y-1.5">
                  <div className="flex items-center justify-between font-semibold text-ink">
                    <span>{c.name}</span>
                    {c.passed ? (
                      <CheckCircle2 className="w-4 h-4 text-safeMint shrink-0" />
                    ) : (
                      <XCircle className="w-4 h-4 text-red-500 shrink-0" />
                    )}
                  </div>
                  <div className="text-slatecopy font-mono">
                    Survival: {c.survival_score_pct}% · {c.latency_ms}ms · {c.tokens} tok
                  </div>
                  <div className="flex flex-wrap gap-1 pt-1">
                    {Object.entries(c.checks).map(([k, v]) => (
                      <span
                        key={k}
                        className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                          v ? "bg-emerald-50 text-safeMint" : "bg-red-50 text-red-600"
                        }`}
                      >
                        {k}: {v ? "PASS" : "FAIL"}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {metrics && metrics.recent_runs.length > 0 && (
          <div className="overflow-x-auto rounded-2xl border border-slate-200">
            <table className="w-full text-left text-xs sm:text-sm">
              <thead className="bg-canvas text-slatecopy font-semibold border-b border-slate-200">
                <tr>
                  <th className="py-3 px-4">Origin → Destination</th>
                  <th className="py-3 px-4">Mode</th>
                  <th className="py-3 px-4">Survival</th>
                  <th className="py-3 px-4">Brain Model</th>
                  <th className="py-3 px-4">Latency</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 bg-white">
                {metrics.recent_runs.map((r) => (
                  <tr key={r.run_id} className="hover:bg-canvas/70">
                    <td className="py-2.5 px-4 font-medium text-ink">
                      {r.origin_name} → {r.destination_name}
                    </td>
                    <td className="py-2.5 px-4 uppercase text-xs font-semibold text-steel">
                      {r.role}
                    </td>
                    <td className="py-2.5 px-4">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-bold ${
                          r.risk_band === "SAFE"
                            ? "bg-emerald-50 text-safeMint"
                            : r.risk_band === "WATCH"
                              ? "bg-amber-50 text-amber-700"
                              : "bg-red-50 text-red-600"
                        }`}
                      >
                        {r.risk_band === "CRITICAL" && <ShieldAlert className="w-3 h-3" />}
                        {r.survival_score}% ({r.risk_band})
                      </span>
                    </td>
                    <td className="py-2.5 px-4 font-mono text-xs text-slatecopy">
                      {r.brain_model}
                    </td>
                    <td className="py-2.5 px-4 font-mono text-xs text-slatecopy">
                      {r.total_latency_ms} ms
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
