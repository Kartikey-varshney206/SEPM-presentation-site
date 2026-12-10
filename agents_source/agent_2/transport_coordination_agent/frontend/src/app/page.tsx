"use client";

import React, { useRef, useState } from "react";
import { motion, useScroll, useTransform } from "framer-motion";
import {
  ArrowUpRight,
  Brain,
  Bus,
  CheckCircle2,
  Compass,
  Cpu,
  Footprints,
  Layers,
  ShieldCheck,
  Sparkles,
  TrainFront,
  TramFront,
  UserCheck,
} from "lucide-react";
import {
  HeroIsometricBengaluruScene,
  InterchangeCutawayDiagram,
} from "@/components/IsometricTransitArt";
import { LiveDemoStudio } from "@/components/LiveDemoStudio";
import { ObservabilityPanel } from "@/components/ObservabilityPanel";

const WORKFLOW_CARDS = [
  {
    title: "Rail & Metro Pulse",
    badge: "BMRCL + SWR",
    description:
      "Tracks sudden Metro faults, peak headways, and late train arrivals before you reach the interchange.",
    icon: TramFront,
    accent: "bg-metroPurple/10 text-metroPurple",
  },
  {
    title: "BMTC Feeder Sync",
    badge: "Traffic-Aware",
    description:
      "Detects arterial road congestion and ghost-bus risks by comparing live road speed against static timetables.",
    icon: Bus,
    accent: "bg-steel-soft text-steel",
  },
  {
    title: "OSM Gate & Walkway Audit",
    badge: "OpenStreetMap",
    description:
      "Audits foot-over-bridges, metro entrances, and street crossings within 350m so you exit at the right bay.",
    icon: Footprints,
    accent: "bg-emerald-50 text-safeMint",
  },
  {
    title: "Dispatcher Hold Gate",
    badge: "Human Approval",
    description:
      "Runs safe Python sandbox simulations to see if a 3-minute feeder bus hold rescues dozens of arriving riders.",
    icon: UserCheck,
    accent: "bg-amber-50 text-amber-700",
  },
];

const STACK_LAYERS = [
  { num: "01", label: "Runtime", detail: "Python 3.11 + TypeScript / Next.js" },
  { num: "02", label: "NIM Brain", detail: "Nemotron Ultra 550B, Super 120B, Lightning 30B" },
  { num: "03", label: "Gateway", detail: "LiteLLM routing NVIDIA NIM + multi-model fallback" },
  { num: "04", label: "Orchestration", detail: "LangGraph stateful multi-agent coordination" },
  { num: "05", label: "Protocols", detail: "Model Context Protocol (MCP) + A2A agent cards" },
  { num: "06", label: "Memory (RAG)", detail: "Chroma Vector DB (NIM Embed 1B) + SQLite state" },
  { num: "07", label: "Sandbox", detail: "AST-verified isolated Python Monte Carlo runner" },
  { num: "08", label: "App & Maps", detail: "FastAPI SSE + Next.js + Google Maps Platform" },
  { num: "09", label: "Observability", detail: "SQLite trace telemetry + automated Eval Suite" },
  { num: "10", label: "Guardrails", detail: "NVIDIA NemoGuard + PII scrubbing + HITL approval" },
];

export default function HomePage() {
  const [refreshSignal, setRefreshSignal] = useState(0);

  // Start-to-end global scroll progress bar
  const { scrollYProgress } = useScroll();
  const progressScaleX = useTransform(scrollYProgress, [0, 1], [0, 1]);

  // Hero multi-layer parallax transforms
  const heroRef = useRef<HTMLElement>(null);
  const { scrollYProgress: heroProgress } = useScroll({
    target: heroRef,
    offset: ["start start", "end start"],
  });
  const skylineY = useTransform(heroProgress, [0, 1], [0, 55]);
  const viaductY = useTransform(heroProgress, [0, 1], [0, 28]);
  const metroX = useTransform(heroProgress, [0, 1], [-30, 130]);
  const busX = useTransform(heroProgress, [0, 1], [25, -90]);
  const foregroundY = useTransform(heroProgress, [0, 1], [0, -18]);

  // Problem section opposing card parallax
  const problemRef = useRef<HTMLElement>(null);
  const { scrollYProgress: problemProgress } = useScroll({
    target: problemRef,
    offset: ["start end", "end start"],
  });
  const leftCardY = useTransform(problemProgress, [0, 1], [32, -24]);
  const rightCardY = useTransform(problemProgress, [0, 1], [-24, 32]);

  // Cutaway 3D perspective scroll tilt (inspired by Pinterest reference transition)
  const cutawayRef = useRef<HTMLElement>(null);
  const { scrollYProgress: cutawayProgress } = useScroll({
    target: cutawayRef,
    offset: ["start end", "end start"],
  });
  const cutawayTilt = useTransform(cutawayProgress, [0, 0.5, 1], [10, 0, -6]);
  const cutawayScale = useTransform(cutawayProgress, [0, 0.5, 1], [0.94, 1.02, 0.98]);

  return (
    <div className="min-h-screen flex flex-col bg-canvas text-ink">
      {/* Global Parallax Scroll Progress Rail */}
      <motion.div
        style={{ scaleX: progressScaleX, transformOrigin: "0% 50%" }}
        className="fixed top-0 left-0 right-0 h-1 bg-gradient-to-r from-metroPurple via-steel to-safeMint z-50"
      />

      {/* Minimal Top Navigation */}
      <header className="sticky top-0 z-40 bg-canvas/90 backdrop-blur-md border-b border-slate-200/70">
        <div className="max-w-7xl mx-auto px-4 sm:px-8 h-16 flex items-center justify-between gap-4">
          <a href="#top" className="flex items-center gap-2 font-extrabold text-lg tracking-tight text-ink">
            <span className="w-8 h-8 rounded-xl bg-steel text-white inline-flex items-center justify-center shadow-sm">
              <Compass className="w-4 h-4" />
            </span>
            NammaRelay
          </a>

          <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-slatecopy">
            <a href="#problem" className="hover:text-ink transition">The Problem</a>
            <a href="#coordination" className="hover:text-ink transition">How It Works</a>
            <a href="#brain" className="hover:text-ink transition">The Brain</a>
            <a href="#live-demo" className="hover:text-ink transition">Live Demo</a>
            <a href="#metrics" className="hover:text-ink transition">Metrics & Evals</a>
          </nav>

          <a
            href="#live-demo"
            className="px-4 py-2 rounded-xl bg-ink text-white text-xs sm:text-sm font-bold hover:bg-slate-800 transition shadow-sm"
          >
            Try Live Demo
          </a>
        </div>
      </header>

      <main id="top" className="flex-1">
        {/* SECTION 1: Hero + Multi-Layer Isometric Parallax Scene */}
        <section ref={heroRef} className="pt-14 pb-20 px-4 sm:px-8 bg-transit-grid">
          <div className="max-w-5xl mx-auto text-center space-y-6 mb-12">
            <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white border border-slate-200 text-xs font-semibold text-steel shadow-sm">
              <Sparkles className="w-3.5 h-3.5 text-amberSignal" />
              Bengaluru Multi-Modal Transport Coordination AI · Powered by NVIDIA NIM
            </div>

            <h1 className="text-4xl sm:text-5xl md:text-6xl font-extrabold tracking-tight text-ink leading-[1.08]">
              Keep Bengaluru Moving.
              <br />
              <span className="text-steel">Never Miss a Transfer.</span>
            </h1>

            <p className="max-w-2xl mx-auto text-base sm:text-lg text-slatecopy leading-relaxed">
              Google Maps shows you a static path. <strong>NammaRelay</strong> acts like an active
              air-traffic controller for Bengaluru&apos;s <strong>BMTC Buses</strong>,{" "}
              <strong>Namma Metro</strong>, and <strong>Trains</strong>—predicting broken
              transfers, finding safe station exit gates, and auto-pivoting you before you get
              stranded.
            </p>

            <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
              <a
                href="#live-demo"
                className="px-6 py-3.5 rounded-xl bg-ink text-white text-sm font-bold hover:bg-slate-800 transition shadow-md"
              >
                Launch Live Agent Demo
              </a>
              <a
                href="#problem"
                className="px-6 py-3.5 rounded-xl bg-white border border-slate-200 text-ink text-sm font-bold hover:bg-slate-50 transition"
              >
                See Why Maps Fall Short
              </a>
            </div>
          </div>

          <HeroIsometricBengaluruScene
            skylineY={skylineY}
            viaductY={viaductY}
            metroX={metroX}
            busX={busX}
            foregroundY={foregroundY}
          />
        </section>

        {/* SECTION 2: The Real-World Bengaluru Problem (Opposing Card Parallax) */}
        <section id="problem" ref={problemRef} className="py-20 px-4 sm:px-8 bg-white border-y border-slate-200">
          <div className="max-w-6xl mx-auto space-y-12">
            <div className="max-w-2xl">
              <span className="text-xs font-bold uppercase tracking-wider text-steel">
                Why We Built NammaRelay
              </span>
              <h2 className="mt-2 text-3xl sm:text-4xl font-bold tracking-tight text-ink">
                The Hidden Gap Between Bus, Train, and Metro in Bengaluru
              </h2>
              <p className="mt-3 text-slatecopy text-base leading-relaxed">
                Over 10 lakh riders take Namma Metro daily alongside lakhs of BMTC bus and railway
                commuters. Yet the three networks operate in silos—leaving commuters stranded at the
                exact moment they switch modes.
              </p>
            </div>

            <div className="grid md:grid-cols-2 gap-8 items-start">
              {/* Passive Maps Card */}
              <motion.div
                style={{ y: leftCardY }}
                className="p-7 rounded-3xl bg-canvas border border-slate-200 space-y-4"
              >
                <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-slatecopy bg-white px-3 py-1 rounded-full border border-slate-200">
                  Traditional Map Apps (Google / Apple Maps)
                </div>
                <h3 className="text-xl font-bold text-ink">
                  Draws a static line—then watches your transfer break
                </h3>
                <ul className="space-y-3 text-sm text-slatecopy">
                  <li className="flex items-start gap-2.5">
                    <span className="mt-1 w-2 h-2 rounded-full bg-amberSignal shrink-0" />
                    <span>
                      <strong>Ghost Feeder Buses:</strong> Shows scheduled feeder buses that already
                      left or are stuck in traffic dead zones.
                    </span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <span className="mt-1 w-2 h-2 rounded-full bg-amberSignal shrink-0" />
                    <span>
                      <strong>Wrong Exit Gate Trap:</strong> Tells you to walk 250m without checking
                      if you&apos;ll face a multi-lane highway with no foot-over-bridge.
                    </span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <span className="mt-1 w-2 h-2 rounded-full bg-amberSignal shrink-0" />
                    <span>
                      <strong>Zero Fleet Sync:</strong> When a train arrives 15 minutes late with 1,000
                      passengers, nobody tells the feeder bus to hold for 3 minutes.
                    </span>
                  </li>
                </ul>
              </motion.div>

              {/* NammaRelay Active Coordination Card */}
              <motion.div
                style={{ y: rightCardY }}
                className="p-7 rounded-3xl bg-steel-soft border border-steel/25 space-y-4"
              >
                <div className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-steel-dark bg-white px-3 py-1 rounded-full border border-steel/20">
                  NammaRelay AI Coordinator
                </div>
                <h3 className="text-xl font-bold text-ink">
                  Predicts transfer risk and orchestrates Plan-B before you step off
                </h3>
                <ul className="space-y-3 text-sm text-ink">
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="w-4 h-4 text-safeMint shrink-0 mt-0.5" />
                    <span>
                      <strong>Transfer Survival Score (0–100%):</strong> Simulates road congestion +
                      disruption shock in a Python sandbox before recommending a leg.
                    </span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="w-4 h-4 text-safeMint shrink-0 mt-0.5" />
                    <span>
                      <strong>OpenStreetMap Gate Audit:</strong> Inspects real pedestrian paths,
                      crossings, and metro exits around your transfer stop.
                    </span>
                  </li>
                  <li className="flex items-start gap-2.5">
                    <CheckCircle2 className="w-4 h-4 text-safeMint shrink-0 mt-0.5" />
                    <span>
                      <strong>Human-Approved Dispatch Sync:</strong> Suggests 3-minute feeder holds or
                      contingency loops for human control-room approval, plus Kannada &amp; Hindi summaries.
                    </span>
                  </li>
                </ul>
              </motion.div>
            </div>
          </div>
        </section>

        {/* SECTION 3: Steel-Blue 4-Card Band (Inspired by Reference Rhythm) */}
        <section id="coordination" className="py-20 px-4 sm:px-8 bg-steel text-white">
          <div className="max-w-6xl mx-auto space-y-12">
            <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
              <div className="max-w-2xl">
                <span className="text-xs font-bold uppercase tracking-wider text-blue-100">
                  4 Synchronized Specialist Agents
                </span>
                <h2 className="mt-2 text-3xl sm:text-4xl font-bold tracking-tight">
                  Safe, Coordinated Multi-Modal Relays Across Every Leg
                </h2>
              </div>
              <p className="text-sm text-blue-100 max-w-sm">
                Google Maps and OpenStreetMap act as live sensors—never the whole solution.
              </p>
            </div>

            <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {WORKFLOW_CARDS.map((card, idx) => {
                const Icon = card.icon;
                return (
                  <motion.div
                    key={card.title}
                    initial={{ opacity: 0, y: 28 }}
                    whileInView={{ opacity: 1, y: 0 }}
                    viewport={{ once: true, amount: 0.2 }}
                    transition={{ duration: 0.45, delay: idx * 0.08 }}
                    className="group bg-white text-ink rounded-2xl p-6 shadow-lg flex flex-col justify-between min-h-[250px] hover:-translate-y-1 transition-transform"
                  >
                    <div className="space-y-4">
                      <div className="flex items-center justify-between">
                        <div className={`p-3 rounded-xl ${card.accent}`}>
                          <Icon className="w-6 h-6" />
                        </div>
                        <span className="text-[11px] font-bold uppercase tracking-wider text-slatecopy">
                          {card.badge}
                        </span>
                      </div>
                      <h3 className="text-lg font-bold">{card.title}</h3>
                      <p className="text-sm text-slatecopy leading-relaxed">{card.description}</p>
                    </div>

                    <div className="pt-5 flex justify-end">
                      <a
                        href="#live-demo"
                        aria-label={`Try ${card.title}`}
                        className="w-9 h-9 rounded-full border border-slate-200 inline-flex items-center justify-center text-ink group-hover:bg-ink group-hover:text-white transition"
                      >
                        <ArrowUpRight className="w-4 h-4" />
                      </a>
                    </div>
                  </motion.div>
                );
              })}
            </div>
          </div>
        </section>

        {/* SECTION 4: Cutaway 3D Perspective Parallax ("Inside the Agent Brain") */}
        <section id="brain" ref={cutawayRef} className="py-20 px-4 sm:px-8 bg-canvas perspective-stage">
          <div className="max-w-6xl mx-auto space-y-14">
            <div className="grid lg:grid-cols-12 gap-10 items-center">
              <motion.div
                style={{ rotateX: cutawayTilt, scale: cutawayScale }}
                className="lg:col-span-6 bg-white p-6 sm:p-8 rounded-3xl border border-slate-200 shadow-sm"
              >
                <InterchangeCutawayDiagram />
              </motion.div>

              <div className="lg:col-span-6 space-y-5">
                <span className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-steel bg-steel-soft px-3 py-1 rounded-full">
                  <Brain className="w-3.5 h-3.5" /> Powered by NVIDIA NIM &amp; LangGraph
                </span>
                <h2 className="text-3xl sm:text-4xl font-bold tracking-tight text-ink">
                  How the NammaRelay Brain Thinks in 3 Seconds
                </h2>
                <p className="text-slatecopy text-base leading-relaxed">
                  In plain words: your question first passes NVIDIA safety and topic guardrails. Next,
                  multiple specialist agents inspect Google live transit, traffic speed, OpenStreetMap
                  walkways, and Chroma transit memory in parallel. Finally, a sandboxed Python simulator
                  scores transfer survival so the Chief Brain can hand you a crystal-clear Plan-A and
                  Plan-B.
                </p>

                <div className="grid sm:grid-cols-2 gap-3 pt-2">
                  <div className="p-4 rounded-2xl bg-white border border-slate-200 space-y-1">
                    <div className="text-xs font-bold text-steel flex items-center gap-1.5">
                      <Cpu className="w-3.5 h-3.5" /> Reasoning Brain
                    </div>
                    <div className="text-sm font-bold text-ink">Nemotron Ultra 550B</div>
                    <div className="text-xs text-slatecopy">
                      Synthesizes multi-modal pivots and plain-English guidance.
                    </div>
                  </div>
                  <div className="p-4 rounded-2xl bg-white border border-slate-200 space-y-1">
                    <div className="text-xs font-bold text-safeMint flex items-center gap-1.5">
                      <ShieldCheck className="w-3.5 h-3.5" /> Safety &amp; Translation
                    </div>
                    <div className="text-sm font-bold text-ink">NemoGuard + Riva NIM</div>
                    <div className="text-xs text-slatecopy">
                      Scrubs PII, blocks prompt injections, translates to Kannada/Hindi.
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* 10-Layer Tech Stack Compact Grid */}
            <div className="bg-white rounded-3xl border border-slate-200 p-6 sm:p-8 space-y-5">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <h3 className="text-lg font-bold text-ink flex items-center gap-2">
                  <Layers className="w-5 h-5 text-steel" /> Complete 10-Layer AI Agent Architecture
                </h3>
                <span className="text-xs font-mono text-slatecopy">
                  All 10 layers active locally via Chroma + SQLite + NVIDIA NIM
                </span>
              </div>
              <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
                {STACK_LAYERS.map((layer) => (
                  <div
                    key={layer.num}
                    className="p-3.5 rounded-2xl bg-canvas border border-slate-200/80 space-y-1"
                  >
                    <div className="text-[11px] font-mono font-bold text-steel">
                      {layer.num} · {layer.label}
                    </div>
                    <div className="text-xs text-ink font-medium leading-snug">{layer.detail}</div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* SECTION 5: Real-Time Interactive Demo Studio */}
        <LiveDemoStudio onPlanCompleted={() => setRefreshSignal((s) => s + 1)} />

        {/* SECTION 6: Observability & Automated Eval Suite */}
        <ObservabilityPanel refreshSignal={refreshSignal} />
      </main>

      {/* Clean Footer */}
      <footer className="bg-ink text-slate-300 py-14 px-4 sm:px-8 border-t border-slate-800">
        <div className="max-w-6xl mx-auto grid md:grid-cols-4 gap-8 text-sm">
          <div className="md:col-span-2 space-y-3">
            <div className="flex items-center gap-2 text-white font-extrabold text-lg">
              <TrainFront className="w-5 h-5 text-amberSignal" /> NammaRelay
            </div>
            <p className="text-xs text-slate-400 max-w-md leading-relaxed">
              An innovative Bengaluru Multi-Modal Transport Coordination AI Agent built around
              NVIDIA NIM, LangGraph, MCP, A2A, Chroma RAG, Python Sandboxing, OpenStreetMap, and
              Google Maps Platform.
            </p>
          </div>

          <div className="space-y-2 text-xs">
            <div className="font-bold text-white uppercase tracking-wider">Navigation</div>
            <div><a href="#problem" className="hover:text-white">Bengaluru Problem</a></div>
            <div><a href="#coordination" className="hover:text-white">Specialist Agents</a></div>
            <div><a href="#brain" className="hover:text-white">10-Layer Brain</a></div>
            <div><a href="#live-demo" className="hover:text-white">Interactive Demo</a></div>
          </div>

          <div className="space-y-2 text-xs">
            <div className="font-bold text-white uppercase tracking-wider">Platform Notices</div>
            <p className="text-slate-400 leading-relaxed">
              Map features integrate Google Maps Platform (Routes API, Places API New, Maps JS SDK)
              and OpenStreetMap data. Prototype uses a Maps Demo Key subject to Google Maps
              Terms of Service.
            </p>
          </div>
        </div>
      </footer>
    </div>
  );
}
