# Air Traffic Management Agent

An AI agent (Claude Opus 5.5) that **supports air traffic coordination**. Given a snapshot of the traffic in a sector, it predicts conflicts between aircraft, checks runway wind and wake-turbulence spacing, sequences arrivals, proposes clearances that it **verifies by simulation** before recommending them, and drafts coordination messages to other ATC units.

> Training and simulation only. A licensed controller issues every clearance. Not for operational use.

## How it works

```
sector snapshot (JSON) + optional controller request
        │
        ▼
 Claude Opus 5.5  ── adaptive thinking, tool runner loop
        │  calls tools:
        ├─ get_traffic_picture        aircraft, levels, speeds, squawks, wake category
        ├─ detect_conflicts           predicts losses of separation (5 nm / 3 nm terminal, 1000 ft)
        ├─ check_runway_wind          headwind / crosswind / tailwind per runway
        ├─ get_aircraft_performance   climb/descent rates, approach speed, wake category
        ├─ check_wake_separation      wake spacing between two aircraft on final
        ├─ compute_arrival_sequence   emergencies first, then ETA, spaced for wake
        ├─ propose_clearance          simulates a clearance: VERIFIED and applied, or REJECTED
        ├─ draft_coordination         handoffs / messages to Approach, Tower, other sectors
        └─ submit_coordination_plan   strict-schema final plan
        ▼
 Streamlit UI: radar view before and after, status banner, advisories with phraseology,
 arrival sequence, coordination messages, clearance log
```

The key design choice: the language model **never** gets to recommend an unchecked clearance. Every clearance goes through `propose_clearance`, which re-runs the conflict prediction with the change applied. Only clearances that leave no loss of separation are marked verified.

### Simulation model (deliberately simple)

- Flat grid in nautical miles centred on the airport (x = east, y = north).
- Aircraft fly straight at constant speed and climb/descend at their type's typical rate.
- Separation minima: 5 nm (3 nm within 40 nm of the airport) horizontally, or 1,000 ft vertically.
- Wake spacing: simplified ICAO categories J / H / M / L.

## Setup

```powershell
pip install -r requirements.txt
```

Sign in (or set an API key):

```powershell
ant auth login
```

or `$env:ANTHROPIC_API_KEY = "sk-ant-..."`. You need a Claude Console account (console.anthropic.com), separate from a claude.ai subscription.

## Run

Web app:

```powershell
python -m streamlit run app.py
```

Command line:

```powershell
python atc_agent.py samples/converging_traffic.json --request "Check for conflicts"
```

## Sample scenarios

| File | What it tests |
|---|---|
| `samples/converging_traffic.json` | Two overflights converging at FL350 (conflict in about 5 min), a departure and an arrival |
| `samples/arrival_rush.json` | Six arrivals with mixed wake categories (A380 to Cessna 172): sequencing and delay absorption |
| `samples/storm_emergency.json` | Medical emergency (squawk 7700), gusty crosswind, a closed runway, a thunderstorm cell and a conflict |

## Files

| File | Purpose |
|---|---|
| `atc_agent.py` | Agent: tools, system prompt, `run_agent()`, CLI |
| `atc_sim.py` | Deterministic prediction engine (conflicts, wind, wake, sequencing) |
| `atc_data.py` | Separation minima, aircraft performance, wake table, squawk codes, priorities |
| `app.py` | Streamlit web UI with radar view |
| `samples/` | Three scenarios |
| `screenshots/` | Expected output |
| `coordination_log.jsonl` | Created at runtime: verified clearances and coordination messages |
