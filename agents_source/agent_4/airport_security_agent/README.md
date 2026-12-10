# Airport Security Screening Agent

An AI agent (Claude Opus 5.5) that screens **baggage X-ray images**, **incident/officer reports**, and **bag item manifests** for security threats, then produces a structured threat report for a checkpoint officer.

It is **decision support**: the officer makes every final call.

## How it works

```
inputs (image / report / manifest)
        │
        ▼
 Claude Opus 5.5  ── adaptive thinking, tool runner loop
        │  calls tools:
        ├─ lookup_item_rules           prohibited-item rulebook (threat_db.py)
        ├─ check_quantity_limits       100 ml liquids, lithium battery Wh limits
        ├─ assess_behavior_indicators  behaviour-only indicators (no profiling)
        ├─ get_escalation_protocol     SOP for CLEAR / LOW / MEDIUM / HIGH / CRITICAL
        ├─ log_alert                   writes MEDIUM+ alerts to alerts.jsonl
        └─ submit_threat_report        strict-schema final report
        ▼
 Streamlit UI: threat-level banner, findings table, actions, alert log
```

Built-in safeguards in the system prompt:
- Scores **items and observable behaviour only**; never race, religion, nationality, appearance, etc.
- Nervousness alone is not an indicator.
- Unclear images lead to a physical-search recommendation, never an automatic CLEAR.
- If a safety classifier declines a request, it is re-run on a fallback model (`fallbacks="default"`).

## Setup

```powershell
pip install -r requirements.txt
```

Sign in (or set an API key):

```powershell
ant auth login
```

or `$env:ANTHROPIC_API_KEY = "sk-ant-..."`

## Run

Web app:

```powershell
python -m streamlit run app.py
```

Command line:

```powershell
python agent.py --manifest samples/manifest_suspicious.txt --image samples/xray_bag.png
```

```powershell
python agent.py --report samples/incident_unattended_bag.txt
```

## Files

| File | Purpose |
|---|---|
| `agent.py` | Agent: tools, system prompt, `run_screening()`, CLI |
| `threat_db.py` | Prohibited-item rules, escalation SOPs, behaviour indicators |
| `app.py` | Streamlit web UI |
| `samples/` | Three sample cases and a synthetic X-ray image |
| `alerts.jsonl` | Created at runtime: the alert log |

## Before any real use

- Replace `threat_db.py` with your authority's official rules (TSA, ECAC, ICAO, BCAS…).
- Synthetic sample images are cartoons. Real scanner images need evaluation against labelled data before anyone relies on the output.
- Keep a human officer in the loop and audit the alert log.
