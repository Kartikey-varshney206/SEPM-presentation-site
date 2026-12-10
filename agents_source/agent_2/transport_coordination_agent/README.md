# NammaRelay — Bengaluru Multi-Modal Transport Coordination AI

> **In One Sentence:** Unlike Google Maps or Apple Maps—which only show static paths—**NammaRelay** acts like an active air-traffic controller for **Bengaluru's BMTC Buses, Namma Metro, and Trains**, predicting broken transfers *before* you get stranded, checking safe station exit gates via OpenStreetMap, and recommending feeder-bus holds for human dispatcher approval.

---

## Table of Contents
1. [The Real-World Bengaluru Problem](#1-the-real-world-bengaluru-problem)
2. [Why NammaRelay Is Not Another Map App](#2-why-nammarelay-is-not-another-map-app)
3. [Visual System Flowcharts](#3-visual-system-flowcharts)
4. [Meet the NVIDIA NIM "Brain"](#4-meet-the-nvidia-nim-brain)
5. [All 10 Tech Stack Layers (In Simple Words)](#5-all-10-tech-stack-layers-in-simple-words)
6. [Prerequisites & API Keys Setup](#6-prerequisites--api-keys-setup)
7. [Step-by-Step Installation & Running Locally](#7-step-by-step-installation--running-locally)
8. [Testing, Evals & Troubleshooting](#8-testing-evals--troubleshooting)
9. [Project Structure](#9-project-structure)
10. [Google Maps Platform Terms & Attribution](#10-google-maps-platform-terms--attribution)

---

## 1. The Real-World Bengaluru Problem

Every day, millions of commuters in Bengaluru switch between **Namma Metro** (Purple, Green, Yellow lines), **BMTC Buses** (Metro Feeder `MF-*`, Vajra AC, trunk corridors), and **Railways / Suburban Trains** (KSR Bengaluru, Yesvantpur, KR Puram, Baiyappanahalli, SMVT Terminal).

Yet these three networks **do not talk to each other**, causing four daily headaches:

| Problem | What Happens in Real Life | How NammaRelay Helps |
| :--- | :--- | :--- |
| **Broken Transfers & "Ghost" Feeder Buses** | Your train arrives 20 minutes late or your feeder bus is trapped in traffic/GPS dead zones. Static maps still assume the connection works. | Calculates a **Transfer Survival Score (0–100%)** using live road congestion + disruption modeling before you leave. |
| **Siloed Agencies** | When 1,000 riders step off a delayed train, feeder buses depart empty 2 minutes earlier instead of waiting 3 minutes. | **Dispatcher Copilot** runs a sandboxed payoff check and suggests a 2–4 minute bus hold for **human approval**. |
| **Wrong Station Exit Gate Trap** | A map tells you to walk 250m, sending you across a chaotic multi-lane road with no footbridge—while another exit opens directly onto the bus bay. | Queries **OpenStreetMap Overpass** around transfer hubs to map foot-over-bridges, crossings, metro entrances, and bus stops. |
| **Sudden Faults & Rain Gridlock** | During a Metro fault or heavy rain, riders crowd platforms with zero coordinated rail/bus backup plan. | **Auto-Pivots to Plan-B** using alternate transit relays and translates clear instructions into **English, Kannada, or Hindi**. |

---

## 2. Why NammaRelay Is Not Another Map App

Google Maps and OpenStreetMap are used purely as **live sensory inputs** (distances, transit legs, traffic speed, pedestrian paths)—never as the end product.

```
Traditional Maps:   [User] ---> [Static Timetable Path] ---> [Stranded when bus/train slips]

NammaRelay Agent:   [User] ---> [Guardrails] ---> [Routes + OSM + RAG + Pulse Agents]
                                                           |
                                              [Python Sandbox Simulation]
                                                           |
                                  +------------------------+------------------------+
                                  |                                                 |
                       [Survival Score < 72%?]                           [Dispatcher Mode?]
                       Auto-Pivot to Plan-B + Gate Tip               Hold Feeder Bus? -> [Human Approval]
```

---

## 3. Visual System Flowcharts

### A. End-to-End Multi-Agent Coordination Flow

```mermaid
flowchart TD
    U["Commuter or Dispatcher Query (EN / KN / HI)"] --> G1["Layer 10: PII Scrubber + NVIDIA Safety Guard v3 + Bolt Topic Guard"]
    G1 -->|"Unsafe or Off-Topic"| BLK["Polite Guardrail Block Response"]
    G1 -->|"Safe & Transit-Related"| P["Intent Parser (Nemotron Lightning 30B)"]
    P --> R1["Google Places API (New) Location Resolution"]
    P --> R2["Chroma Vector RAG Search (Nemotron Embed 1B)"]

    R1 & R2 --> FAN["Parallel A2A Specialist Fan-Out"]
    FAN --> A1["A2A Agent 1: Google Routes API (TRANSIT + DRIVE Congestion)"]
    FAN --> A2["A2A Agent 2: OpenStreetMap Overpass Exit & Crossing Audit"]
    FAN --> A3["A2A Agent 3: Rail & Metro Disruption Pulse Analyst"]

    A1 & A2 & A3 --> SB["Layer 7: Restricted Python Sandbox (-I) Monte Carlo (600 Trials)"]
    SB --> BR["Layer 2: Chief Brain (Nemotron Ultra 550B / Super 120B)"]

    BR --> TR{"Language = KN or HI?"}
    TR -->|"Hindi"| HI["NVIDIA Riva Translate (en-hi)"]
    TR -->|"Kannada"| KN["NVIDIA Nemotron Kannada Translator"]
    TR -->|"English"| OUT["Final Coordination Plan + Plan-B Relay"]
    HI & KN --> OUT

    OUT --> HITL{"Dispatcher Action Needed?"}
    HITL -->|"Yes"| APP["Pending Human-in-the-Loop Approval in UI"]
    APP --> DB["SQLite Telemetry, State & Decision Store"]
    HITL -->|"No"| DB
```

### B. Real-Time Streaming Request Sequence (Frontend ↔ Backend)

```mermaid
sequenceDiagram
    autonumber
    actor Rider as Commuter / Dispatcher
    participant UI as Next.js Parallax Studio (@vis.gl/react-google-maps)
    participant API as FastAPI SSE Server (/api/coordinate/stream)
    participant LG as LangGraph + MCP Tools
    participant NIM as NVIDIA NIM (LiteLLM Gateway)
    participant GEO as Google Maps + OpenStreetMap
    participant SB as Python Sandbox (-I)

    Rider->>UI: Select Origin & Destination (Places API New) + Condition
    UI->>API: POST /api/coordinate/stream
    API-->>UI: event: status (Initializing Guardrails & Brain)
    API->>LG: Start LangGraph State Machine
    LG->>NIM: Check Safety & Topic Guardrails
    LG-->>UI: event: trace (Guardrails PASS)
    LG->>GEO: Resolve Places + Compute Routes + Audit OSM Gates (parallel)
    LG->>NIM: Embed Query & Search Chroma RAG + Score Disruption
    LG-->>UI: event: a2a (3 Specialist Handoff Cards)
    LG->>SB: Run AST-Validated 600-Trial Survival Simulation
    LG-->>UI: event: trace (Survival Score & Hold Payoff)
    LG->>NIM: Chief Brain Synthesis (Nemotron Ultra 550B)
    LG-->>UI: event: plan (Primary Legs, Plan-B Relay, Gate Tips, HITL Card)
    Rider->>UI: Toggle Plan-B or Click "Approve Hold"
    UI->>API: POST /api/dispatch/{run_id}/decision
```

### C. Parallax Storytelling Experience (Top-to-Bottom Web App)

```
+-------------------------------------------------------------------------+
| [Top Fixed Scroll Progress Rail: Purple -> Steel Blue -> Mint]          |
+-------------------------------------------------------------------------+
| 1. HERO (Off-White #F6F8FA)                                             |
|    Multi-layer Isometric Bengaluru SVG:                                 |
|    - Skyline (slow Y) + Metro Viaduct (horizontal X) + BMTC Bays (X/Y)  |
+-------------------------------------------------------------------------+
| 2. THE PROBLEM (White #FFFFFF)                                          |
|    Opposing-scroll cards: "Static Map Apps" vs. "NammaRelay Brain"      |
+-------------------------------------------------------------------------+
| 3. HOW IT WORKS (Steel Blue #4F78BD)                                    |
|    4 Isometric Specialist Cards (Pulse | Feeder | OSM Gates | HITL)     |
+-------------------------------------------------------------------------+
| 4. INSIDE THE AGENT BRAIN (Off-White #F6F8FA)                           |
|    3D Perspective Cutaway Diagram + Complete 10-Layer Architecture Grid |
+-------------------------------------------------------------------------+
| 5. REAL-TIME DEMO STUDIO (Steel Blue #4F78BD)                           |
|    [Places Autocomplete] + [Interactive Google Map] + [Live SSE Trace]  |
+-------------------------------------------------------------------------+
| 6. OBSERVABILITY & EVALS + FOOTER (White #FFFFFF / Ink #141923)         |
|    SQLite Live Run Metrics + 1-Click Automated Eval Runner              |
+-------------------------------------------------------------------------+
```

---

## 4. Meet the NVIDIA NIM "Brain"

Your `NVIDIA_API_KEY` powers a specialized team of models via **LiteLLM** (`https://integrate.api.nvidia.com/v1`), where each model handles the job it excels at:

| Role | NVIDIA NIM Model ID | Why This Model? |
| :--- | :--- | :--- |
| **Chief Coordination Brain** | `nvidia/nemotron-3-ultra-550b-a55b` *(fallback: `nvidia/nemotron-3.5-super-vl-120b-a12b`)* | Frontier 550B reasoning brain that weighs multi-modal delays, creates Plan-B relays, and writes simple commuter guidance. |
| **Fast Specialist Workers** | `nvidia/nemotron-3.5-lightning-30b-a3b` | Ultra-fast 30B MoE model for intent parsing and disruption severity scoring. |
| **Bengaluru Memory (RAG)** | `nvidia/nemotron-3.5-embed-1b` | Generates 2048-dim embeddings to index Bengaluru Metro, Rail, and BMTC feeder rules in Chroma. |
| **Safety & Topic Guardrails** | `nvidia/llama-3.1-nemotron-safety-guard-8b-v3` + `nvidia/nemotron-3.5-bolt-e4b` | Filters unsafe prompts, blocks prompt injections, and enforces transit-domain topic control. |
| **Multilingual Bridge** | `nvidia/riva-translate-4b-instruct-v2` *(Hindi)* + `nvidia/nemotron-3.5-super-vl-120b-a12b` *(Kannada)* | Translates final commuter instructions cleanly into **Hindi (`hi`)** and **Kannada (`kn`)**. |

---

## 5. All 10 Tech Stack Layers (In Simple Words)

| Layer | What We Built | Simple Explanation |
| :--- | :--- | :--- |
| **1. Language & Runtime** | **Python 3.11** + **TypeScript / Node.js 22** | Python runs the AI brain and data pipelines; TypeScript powers the interactive Next.js website. |
| **2. LLM / Brain** | **NVIDIA NIM** (Nemotron Ultra 550B, Super 120B, Lightning 30B, Riva) | Acts as the decision-making brain, parallel workers, and language translator. |
| **3. Model Gateway** | **LiteLLM** | Unified API gateway routing NVIDIA NIM models with fallback support for OpenRouter / Ollama. |
| **4. Orchestration** | **LangGraph** | Connects Guardrails → Search → Parallel Agents → Sandbox → Synthesis into a reliable state machine. |
| **5. Tools & Protocols** | **MCP (`MCPServer` v2)** + **A2A Agent Cards** + optional **Tavily** | Standardizes how the brain calls Google Routes, OpenStreetMap, and RAG, and lets specialist agents exchange structured messages. |
| **6. Memory & RAG** | **ChromaDB** + **SQLite** *(optional Redis hook)* | Chroma remembers Bengaluru transit rules using NIM embeddings; SQLite stores session memory, runs, and approvals locally with zero Docker needed. |
| **7. Sandboxing** | **AST-Verified Python Subprocess (`-I`)** *(optional E2B hook)* | Safely runs 600 Monte Carlo transfer-survival trials in an isolated Python process with banned-import AST checks and timeouts. |
| **8. Backend & UI** | **FastAPI (SSE)** + **Next.js + Tailwind + Framer Motion + `@vis.gl/react-google-maps`** | Streams live agent thoughts to a smooth parallax website with an interactive Bengaluru map and demo. |
| **9. Observability & Evals** | **Live Brain Trace + SQLite Metrics + `/api/evals/run`** *(optional Langfuse)* | Tracks latency, token counts, guardrail blocks, and runs automated pass/fail evaluations directly from the UI. |
| **10. Guardrails & Auth** | **PII Redaction + NIM Safety/Topic Guards + HITL Gate** | Strips phone numbers/emails/IDs, blocks off-topic/injection prompts, and forces human approval before any fleet dispatch recommendation executes. |

---

## 6. Prerequisites & API Keys Setup

Before running NammaRelay, make sure you have:

### 1. System Software
- **Python 3.11+** (`python --version`)
- **Node.js 20+** and **npm 10+** (`node --version`)

### 2. NVIDIA API Key (Powers the Agent Brain, Embeddings, Guardrails & Translation)
1. Visit **[NVIDIA Build (NIM)](https://build.nvidia.com)** and sign in (free developer credits are provided for prototyping).
2. Open any Nemotron model page → click **Get API Key** → copy your `nvapi-...` key.
3. You will place this in `backend/.env` as `NVIDIA_API_KEY`.

### 3. Google Maps Demo API Key (Powers Places Autocomplete, Routes API & Interactive Map)
For zero-cost prototyping without setting up billing or a Google Cloud Project, use the official **Google Maps Demo Key**:
1. Open **[Google Maps Demo Key](https://mapsplatform.google.com/maps-demo-key?utm_campaign=gmp_git_agentskills_v1)**.
2. Sign in with a personal Google account (no billing card required).
3. Accept the Maps Demo Project Terms when prompted.
4. Click to generate/reveal the Demo Key (`AIza...`).
5. Place this key in **both**:
   - `backend/.env` → `GOOGLE_MAPS_API_KEY=...` (used server-side for Routes API & Places API New)
   - `frontend/.env.local` → `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY=...` (used by `@vis.gl/react-google-maps`)

> **Important Demo Key Notes:** The Maps Demo Key has a daily reset quota limit, is **for prototyping only** (not production), and is governed by the Maps Demo Project Terms of Service. For production, create a standard key in [Google Cloud Console](https://console.cloud.google.com/google/maps-apis/credentials?utm_campaign=gmp_git_agentskills_v1) and restrict it by HTTP referrer and enabled APIs (`Maps JavaScript API`, `Places API (New)`, `Routes API`).

---

## 7. Step-by-Step Installation & Running Locally

### Step 1: Clone the Repository
```bash
git clone https://github.com/k-anupam-sharma/SEPM_Project_5th_Sem.git
cd SEPM_Project_5th_Sem
```

### Step 2: Configure Environment Files
Create `backend/.env` from `backend/.env.example`:
```bash
cp backend/.env.example backend/.env
```
Edit `backend/.env` and fill in your two keys:
```env
NVIDIA_API_KEY=nvapi-your-key-here
GOOGLE_MAPS_API_KEY=AIza-your-demo-key-here
```

Create `frontend/.env.local` from `frontend/.env.example`:
```bash
cp frontend/.env.example frontend/.env.local
```
Edit `frontend/.env.local`:
```env
NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000
NEXT_PUBLIC_GOOGLE_MAPS_API_KEY=AIza-your-demo-key-here
```

### Step 3: Install & Start the Backend (Terminal 1)
On **Windows PowerShell**:
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
On **macOS / Linux**:
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
Wait until you see Uvicorn running on `http://127.0.0.1:8000` (check `http://127.0.0.1:8000/api/health`).

*(Optional)* To run the standalone **MCP Tool Server**:
```powershell
.\.venv\Scripts\python.exe -m app.mcp_server
```

### Step 4: Install & Start the Frontend (Terminal 2)
```bash
cd frontend
npm install
npm run dev
```
Open **[http://localhost:3000](http://localhost:3000)** in your browser!

---

## 8. Testing, Evals & Troubleshooting

### Run Unit & Integration Tests
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```
Tests verify PII scrubbing, AST-validated Python sandbox simulation, prompt-injection blocking, Chroma seeding, and FastAPI health/A2A endpoints.

### Run Live End-to-End Agent Evals
With the backend running, click **"Run Eval Suite"** inside the **Metrics & Evals** section of the web app, or call:
```bash
curl -X POST http://127.0.0.1:8000/api/evals/run
```

### Common Troubleshooting
- **"Failed to contact coordination backend"**: Make sure Terminal 1 (`uvicorn app.main:app --port 8000`) is running and `NEXT_PUBLIC_API_BASE_URL` matches `http://127.0.0.1:8000`.
- **Google Map shows gray/missing pins**: Verify `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY` is set in `frontend/.env.local` and restart `npm run dev`.
- **Slow first run (~3–5s extra)**: On first startup, Chroma seeds the Bengaluru operational knowledge base using `nvidia/nemotron-3.5-embed-1b`. Subsequent queries reuse the persisted local `backend/data/chroma_db`.

---

## 9. Project Structure

```
namma-relay/
├── .gitignore                        # Keeps .env keys, venv, node_modules, and local DBs untracked
├── PRD.md                            # Plain-English Product Requirements Document
├── README.md                         # Visual guide, flowcharts, and setup instructions
├── backend/
│   ├── .env.example                  # Template for NVIDIA & Google Maps keys
│   ├── pytest.ini
│   ├── requirements.txt
│   ├── app/
│   │   ├── config.py                 # Env settings & NIM model configuration
│   │   ├── schemas.py                # Strict Pydantic contracts (Plans, A2A, HITL, Trace)
│   │   ├── gateway.py                # LiteLLM + NVIDIA NIM chat, embeddings & translation
│   │   ├── guardrails.py             # PII scrubber, injection block & NIM safety/topic guards
│   │   ├── rag.py                    # Chroma Vector RAG + SQLite session & metrics store
│   │   ├── tools_geo.py              # Google Routes API v2, Places API (New), OSM Overpass & Tavily
│   │   ├── mcp_server.py             # FastMCP / MCPServer v2 tools & A2A agent cards
│   │   ├── sandbox.py                # AST-checked isolated Python Monte Carlo simulator
│   │   ├── agent_graph.py            # LangGraph multi-agent state machine & SSE streamer
│   │   ├── evals.py                  # Automated multi-case evaluation suite
│   │   └── main.py                   # FastAPI server & REST/SSE endpoints
│   └── tests/
│       └── test_nammarelay.py        # Unit & API tests
└── frontend/
    ├── .env.example                  # Template for frontend Google Maps key & backend URL
    ├── package.json
    ├── tailwind.config.ts
    └── src/
        ├── app/
        │   ├── globals.css
        │   ├── layout.tsx
        │   └── page.tsx              # Parallax scroll narrative & 10-layer showcase
        ├── components/
        │   ├── IsometricTransitArt.tsx      # Custom parallax Bengaluru transit SVG illustrations
        │   ├── PlacesAutocompleteInput.tsx  # Modern Places API (New) autocomplete
        │   ├── TransitMapCanvas.tsx         # @vis.gl/react-google-maps + AdvancedMarker + Polylines
        │   ├── LiveDemoStudio.tsx           # Real-time SSE demo, Plan-B toggle & HITL approval
        │   └── ObservabilityPanel.tsx       # Live SQLite telemetry & 1-click eval runner
        └── types/
            └── nammarelay.ts
```

---

## 10. Google Maps Platform Terms & Attribution

- Usage of Google Maps Platform products and services may incur costs against a Google Cloud billing account when moving beyond the free Maps Demo Key to production.
- Map integration strictly adheres to modern Google Maps Platform APIs (`Maps JavaScript API`, `@vis.gl/react-google-maps`, `AdvancedMarkerElement`, `Places API (New)`, and `Routes API v2`) with `internalUsageAttributionIds={["gmp_git_agentskills_v1"]}`.
- Google Maps content is never stored to train or fine-tune AI models and is never bulk-scraped.
- Use of Google Maps code is subject to the [Google Maps Platform Terms of Service](https://cloud.google.com/maps-platform/terms?utm_campaign=gmp_git_agentskills_v1).
