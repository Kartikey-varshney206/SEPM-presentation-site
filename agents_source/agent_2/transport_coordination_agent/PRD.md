# NammaRelay — Product Requirements Document (PRD)

> **At a Glance:** **NammaRelay** is an AI Transport Coordination Agent for **Bengaluru** that actively synchronizes **BMTC Buses, Namma Metro, and Indian Railways / Suburban Trains**. Unlike Google Maps or Apple Maps—which only show static paths—NammaRelay predicts when a transfer is about to break, coordinates feeder buses and rail backups before commuters get stranded, and lets dispatchers approve real-time recovery plans.

---

## 1. The Real-World Problem in Bengaluru

Millions of Bengaluru commuters travel daily across three disconnected networks:
1. **Namma Metro** (Purple, Green, and Yellow lines — carrying 10+ lakh riders/day)
2. **BMTC Buses** (Feeder routes like `MF-3`, `MF-5`, `MF-15`, Vajra `V-500D`, and trunk buses)
3. **Trains & Suburban Rail** (KSR Bengaluru, Yesvantpur, KR Puram, Baiyappanahalli, and SMVT terminal)

### What goes wrong every single day?
| Everyday Pain Point | What Happens to Commuters Today |
| :--- | :--- |
| **1. Broken Transfers & "Ghost" Feeder Buses** | Your train arrives 18 minutes late at SMVT or KR Puram, or a BMTC feeder bus gets stuck at Silk Board / Marathahalli. Map apps still tell you to wait for a bus that already passed or vanished in a GPS dead zone ("ghost bus"). |
| **2. Zero Coordination Between Agencies** | Metro (BMRCL), Bus (BMTC), and Rail (SWR / K-RIDE) run in silos. When 1,500 passengers step off a delayed express train, feeder buses leave empty 2 minutes earlier instead of holding for 3 minutes. |
| **3. The Wrong Exit Gate & Last-Mile Trap** | A map says *"Walk 250m to bus stop,"* but sends you out of Gate B across a chaotic 6-lane Outer Ring Road without a footbridge—while Gate A opens directly onto the covered BMTC feeder bay. |
| **4. Sudden Blackouts & Rain Gridlock** | During a Metro third-rail fault or evening downpour, thousands crowd outside stations with surge-priced autos and zero coordinated rail-to-bus contingency plan. |

---

## 2. Why NammaRelay Is NOT Another Google Maps or Apple Maps

Google Maps and OpenStreetMap are used as **sensory inputs** (live road traffic, distances, places, pedestrian walkways, and exit gates), **not** as the end product.

| Feature | Google Maps / Apple Maps | NammaRelay (Our AI Coordinator) |
| :--- | :--- | :--- |
| **Core Role** | Passive map & static step-by-step directions | **Active multi-agent coordinator** across Bus, Train, and Metro |
| **Transfer Risk** | Assumes every scheduled connection magically works | Computes a **Transfer Survival Score (0–100%)** using live delay + traffic + headway math |
| **Disruption Response** | Shows a red line *after* you are stuck | **Proactively pivots** you to an alternate Rail/Metro/Bus relay *before* you tap out |
| **Station Gate Audit** | Generic station pin | **OpenStreetMap + Places walkway audit** telling you the safest exit gate & foot-over-bridge |
| **Fleet Coordination** | None (commuter-only) | **Dispatcher Copilot** recommends 3-minute feeder holds or emergency shuttle loops (with human approval) |
| **Local Context** | Generic global routing | Understands Bengaluru hubs (Silk Board, KR Puram, SMVT, Majestic, Whitefield, Electronic City) & replies in **English, Kannada, or Hindi** |

---

## 3. Meet the "Brain" (Powered by Your NVIDIA API Key)

NammaRelay uses **NVIDIA NIM** (accessed via your `NVIDIA_API_KEY` through LiteLLM) so different specialist models handle the exact job they are best at:

| Role in NammaRelay | Model Used (Verified on NVIDIA NIM) | Simple Job Description |
| :--- | :--- | :--- |
| **Chief Coordination Brain** | `nvidia/nemotron-3-ultra-550b-a55b` *(with `nvidia/nemotron-3.5-super-vl-120b-a12b` for fast tool-calling)* | Plans multi-modal handoffs, reasons through delays, and decides when to trigger a Plan-B rescue or dispatcher alert. |
| **Fast Corridor Workers** | `nvidia/nemotron-3.5-lightning-30b-a3b` | Runs rapid parallel checks on BMTC feeder delays, Namma Metro headways, Rail status, and OSM exit gates. |
| **Bengaluru Memory (RAG)** | `nvidia/nemotron-3.5-embed-1b` (2048-dim embeddings) | Turns Bengaluru transit guides, feeder routes, and station gate maps into searchable memory inside **Chroma**. |
| **Safety & Topic Guardrails** | `nvidia/llama-3.1-nemoguard-8b-topic-control` + `nvidia/nemotron-3.5-content-safety` | Blocks off-topic prompts, unsafe instructions, or prompt injections before the agent acts. |
| **Local Language Bridge** | `nvidia/riva-translate-4b-instruct-v2` | Translates final commuter instructions cleanly into **Kannada** or **Hindi** alongside English. |

### How the Multi-Agent Brain Works Together

```mermaid
flowchart TD
    U["Commuter or Dispatcher Request"] --> G1["Layer 10: NVIDIA Guardrails + PII Check"]
    G1 --> O["LangGraph Coordinator Brain (Nemotron Ultra / Super)"]
    O -->|"Fan-out via MCP & A2A"| W1["Rail & Metro Watcher Agent (Lightning 30B)"]
    O -->|"Fan-out via MCP & A2A"| W2["BMTC Feeder & Traffic Agent (Google Routes API)"]
    O -->|"Fan-out via MCP & A2A"| W3["Walkway & Gate Auditor (OSM + Places API New)"]
    O -->|"Query Knowledge"| RAG["Chroma Vector RAG (Nemotron Embed 1B)"]
    W1 & W2 & W3 & RAG --> SB["Python Sandbox: Transfer Survival & Hold-Time Math"]
    SB --> D{"Needs Fleet Action? (e.g., Hold Feeder Bus 3 min)"}
    D -->|"No: Commuter Plan"| OUT["Safe Commuter Relay + Kannada/Hindi Option"]
    D -->|"Yes: Dispatcher Mode"| HITL["Human-in-the-Loop Approval Gate"]
    HITL -->|"Approved"| ACT["Execute Simulated Fleet Hold / Shuttle Alert"]
```

---

## 4. What Users Can Do (Core Features)

### A. Commuter Shield (For Everyday Riders)
1. **Ask in Plain English (or Pick a Real Bengaluru Scenario):** e.g., *"My train to SMVT Baiyappanahalli is 20 mins late—can I still catch Purple Line + MF-3 to Bellandur?"*
2. **Transfer Survival Score (0–100%):** Instantly tells you whether your **Train → Metro → Bus** chain will hold up or snap, and *why*.
3. **Automatic Plan-B Relay:** If the transfer score drops below 60%, NammaRelay swaps to a safer chain (e.g., *Stay on MEMU train to KR Puram → Exit Gate 1 Footbridge → Board BMTC 500D* or *Take Feeder MF-5 from SV Road Bay A*).
4. **Exact Gate & Safe Crossing Advice:** Uses OpenStreetMap walkways + Google Places so you never exit on the wrong side of Outer Ring Road.
5. **Multilingual Quick Card:** One-click toggle for **English / ಕನ್ನಡ (Kannada) / हिन्दी (Hindi)** commuter instructions.

### B. Transit Dispatch Copilot (For Operations / Control Room)
1. **Incoming Surge Radar:** Spots when a delayed train or Metro disruption will dump 500–1,500 riders at a hub like **KR Puram**, **SMVT**, or **Majestic**.
2. **What-If Sandbox Check:** Runs a fast sandboxed Python simulation to check if holding a BMTC feeder bus by 3 minutes helps 120 passengers without breaking downstream stops.
3. **Human-in-the-Loop (HITL) Approval:** No bus hold or emergency shuttle recommendation takes effect until a human dispatcher clicks **Approve** or **Reject** in the live console.

---

## 5. Complete 10-Layer Tech Stack Mapping

Every layer requested in your stack is mapped cleanly to a concrete component that runs smoothly on this machine:

| # | Stack Layer | Chosen Implementation | Role in NammaRelay |
| :--- | :--- | :--- | :--- |
| **1** | **Language & Runtime** | **Python 3.11** + **TypeScript / Node.js 22** | Python powers the FastAPI agent engine, LangGraph, MCP server, and sandbox; TypeScript powers the Next.js web app and UI. |
| **2** | **LLM / Foundation Model** | **NVIDIA NIM** (`nemotron-3-ultra-550b-a55b`, `nemotron-3.5-super-vl-120b-a12b`, `nemotron-3.5-lightning-30b-a3b`, `riva-translate-4b-instruct-v2`) + Gemini/OpenAI fallback | Core reasoning brain, fast parallel specialist workers, and Kannada/Hindi translation. |
| **3** | **Model Serving / Gateway** | **LiteLLM** (`litellm` SDK routing to NVIDIA NIM + optional OpenRouter/Ollama) | Unified OpenAI-compatible gateway with retries, model routing, token accounting, and fallback support. |
| **4** | **Orchestration Framework** | **LangGraph** | Stateful graph coordinating specialist agents, parallel checks, retry loops, and human approval interrupts. |
| **5** | **Tools & Action Protocols** | **Model Context Protocol (MCP)** + **Agent-to-Agent (A2A)** + optional **Tavily** | Local Python MCP server exposing transit tools (`computeRoutes`, OSM Overpass audit, BMTC/Metro/Rail status) + A2A JSON cards between agents. |
| **6** | **Memory & Knowledge (RAG)** | **Chroma** (vector DB) + **SQLite / Redis-ready state** | Stores Bengaluru station/gate layouts, feeder routes, and bottleneck history using `nvidia/nemotron-3.5-embed-1b`; persists session state. |
| **7** | **Sandboxing & Execution** | **Restricted Python Sandbox Subprocess** (with optional **E2B / Docker** adapter) | Safely runs agent-generated Python math for transfer survival probability & bus hold-time trade-offs with strict timeouts & AST filtering. |
| **8** | **Backend & UI** | **FastAPI (SSE streaming)** + **Next.js (App Router) + Tailwind + `@vis.gl/react-google-maps`** | Streams live agent thoughts/tools to a modern parallax web app with an embedded interactive demo and map. |
| **9** | **Observability & Evals** | **Built-in SQLite Trace Telemetry + Live UI Inspector** + **Langfuse / Ragas-style Eval Suite** | Logs latency, tokens, tool accuracy, and survival-score evals; renders a live "Brain Trace" inside the demo. |
| **10** | **Guardrails & Auth** | **NVIDIA NemoGuard Topic Control + Nemotron Content Safety** + **Pydantic Validation + HITL Gate** | Filters unsafe/off-topic requests, strips PII, enforces strict JSON contracts, and gates fleet dispatch behind human approval. |

---

## 6. Map Services & Compliance Plan (Google Maps + OpenStreetMap)

To keep the project fast, modern, and compliant with Google Maps Platform rules:
- **Modern Google Maps APIs Only (Zero Legacy):**
  - **Backend Proxy (`FastAPI`)**: Calls **Routes API** (`routes.googleapis.com/directions/v2:computeRoutes` with `TRANSIT` & `DRIVE` modes) and **Places API (New)** (`searchText` / `placeDetails`) server-side so API keys stay secure and browser CORS errors never happen.
  - **Frontend Map (`Next.js`)**: Uses official **`@vis.gl/react-google-maps`** with `mapId="DEMO_MAP_ID"`, **`AdvancedMarkerElement`** (never deprecated `Marker`), **`PlaceAutocompleteElement`**, and usage attribution `internalUsageAttributionIds={["gmp_git_agentskills_v1"]}`.
- **OpenStreetMap (OSM):** Queries **Nominatim** and **Overpass API** (with multi-mirror fallback + local Bengaluru hub cache so 502 timeouts never break the demo) for pedestrian walkways, station gates, foot-over-bridges, and bus bays.
- **Google Maps ToS Safeguards:**
  - Google Maps data is **never** stored to train or fine-tune any AI model, and is never bulk-scraped.
  - Ephemeral route/traffic cache strictly respects the 30-day maximum (short 60-second TTL for live transit), and the final app includes the required Google Maps attribution and Terms notices.
  - Uses your provided **Google Maps Demo Key** via `.env` (`GOOGLE_MAPS_API_KEY`) for prototyping (noting its daily reset limit and non-production scope).

---

## 7. Frontend Design & Parallax Experience (Pinterest Inspiration)

Inspired by the clean visual rhythm of the Pinterest reference (**Logist** by Musemind) — **adapted freshly for Bengaluru public transit, never pasted as-is**:

### Visual Identity (Simple, Calm & Professional)
- **Color Palette:**
  - Crisp Off-White Canvas (`#F6F8FA`) & Pure White Cards (`#FFFFFF`)
  - Calm Steel Blue Bands (`#4F78BD`) for alternating full-width feature sections
  - Deep Charcoal Ink (`#141923`) for bold geometric headlines & clear body copy
  - Bengaluru Transit Accents: **Signal Amber (`#E5B324`)** for BMTC/alerts, **Metro Purple (`#7E3AF2`)** & **Green (`#1B9E6E`)** as subtle indicator badges
- **Illustration Style:** Custom **isometric SVG scenes** of Bengaluru's Namma Metro viaducts, BMTC feeder buses, suburban rail tracks, and covered interchange bays—layered at different depths for smooth **start-to-end parallax scrolling**.

### Page Flow (From Top to End)
1. **Hero Section (Parallax Skyline & Transit Layers):** Bold plain-English headline (*"Keep Bengaluru Moving. Never Miss a Transfer."*), clean primary CTA (**`Try Live Agent Demo`**) + secondary (**`See How It Works`**), and a multi-layered isometric Bengaluru interchange scene that shifts subtly as you scroll.
2. **The Problem Strip (Alternating Light Band):** Simple visual breakdown of *"Why Google Maps isn't enough when your Train, Metro, and Bus don't talk."*
3. **Steel-Blue Feature Band ("How NammaRelay Coordinates Every Leg"):** 4 crisp isometric cards (**Rail & Metro Watch**, **BMTC Feeder Sync**, **Gate & Walkway Audit**, **Dispatcher Approval**), inspired by the clean 4-card rhythm of the reference.
4. **Cutaway Explainer ("Inside the Agent Brain"):** Scroll-linked split cutaway showing how NVIDIA NIM, LangGraph, MCP, Chroma RAG, and the Python Sandbox work together in under 3 seconds.
5. **Interactive Real-Time Demo Section (Right Inside the Page):**
   - **Left Panel:** Scenario quick-picks (*SMVT Train Delay → Bellandur*, *Purple Line Fault at Indiranagar*, *KR Puram → Electronic City Yellow Line*, or *Custom Bengaluru Trip*), plus **Commuter Mode vs. Dispatcher Mode** toggle.
   - **Center Panel:** Live **`@vis.gl/react-google-maps`** interactive map with custom `AdvancedMarkerElement` pins for Train, Metro, Bus Bays, and Transfer Risk badges + Multilingual Summary (**EN / KN / HI**).
   - **Right Panel ("Live Brain Trace"):** Real-time SSE stream showing Guardrail Check → Agent Handoffs → MCP Tool Calls → Sandbox Simulation Math → Final Plan & Dispatcher Approval button.
6. **Observability & Evaluation Strip + Clean Footer:** Live metrics from the backend trace store, "Why We Built This" summary, and clean multi-column footer with Google Maps & NVIDIA attributions.

---

## 8. What We Will Build Next (Upon Your Approval)

Once you review and approve this PRD, I will build the complete project cleanly inside `C:\Users\zc\.gemini\antigravity\scratch\namma-relay`:
1. **Backend (`backend/`)**: FastAPI server, LiteLLM + NVIDIA NIM Brain, LangGraph multi-agent workflow, MCP transit tools server, A2A agent cards, Chroma vector RAG seeded with real Bengaluru BMTC/Metro/Rail hub data, restricted Python sandbox simulator, NVIDIA Guardrails integration, and an automated evaluation script.
2. **Frontend (`frontend/`)**: Next.js (TypeScript) parallax landing page + live interactive NammaRelay demo connected to the FastAPI SSE stream and `@vis.gl/react-google-maps`.
3. **End-to-End Verification**: Automated backend + eval tests, real live API checks (NVIDIA NIM + Google Routes API + OpenStreetMap), and live browser verification of the parallax animations and interactive demo.

---

### Quick Questions Before I Start Building
1. Are you happy with the **NammaRelay** name and the **4-part Bengaluru transfer problem** (Train ↔ Metro ↔ BMTC Feeder sync + Gate Audit + Dispatcher Hold Approval)?
2. Are you okay with running **Chroma + SQLite locally** (with optional Redis/E2B/Langfuse adapters ready via `.env`) so the entire 10-layer stack runs immediately on your Windows machine without needing Docker?
3. Would you like any specific Bengaluru corridors prioritized in the demo presets (e.g., *Outer Ring Road / Silk Board*, *Whitefield / KR Puram*, *SMVT Terminal*, or *Electronic City Yellow Line*)?
