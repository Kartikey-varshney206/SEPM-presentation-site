# Aircraft Maintenance Agent - Predictive Component Failure

An AI agent that monitors aircraft component sensor streams, predicts failures, and
issues prioritized maintenance work orders.

## What it does
1. **Perceive** - ingests per-flight-cycle sensor readings for 5 component types
   (engine, hydraulic pump, landing-gear actuator, brake assembly, APU starter).
2. **Reason** - causal feature engineering (baseline deviation, rolling mean/std/slope), then
   - a gradient-boosting **classifier**: P(failure within 30 cycles)
   - a gradient-boosting **regressor**: Remaining Useful Life (RUL)
   - a **risk policy** (LOW / MEDIUM / HIGH / CRITICAL) and **sensor attribution** (which sensors drifted).
3. **Act** - ranks the fleet, writes a health report, and raises work orders with due-by windows.
4. **Remember** - stores each unit's last risk in `outputs/agent_state.json` and flags escalations on the next scan.

## LLM layer (local Llama 3.2 via Ollama, or Claude)
`src/llm_agent.py` adds a large language model on top of the ML predictions. The LLM does not
predict anything itself: it decides which **tools** to call (`get_fleet_summary`, `list_top_risks`,
`assess_unit`), reads the ML results, and answers in plain language or writes a shift briefing.
Its system prompt forces it to answer only from tool output (no invented numbers) and to leave the
final decision to certified engineers.

The brain is picked automatically (force one with `LLM_BACKEND=ollama|claude|offline`):
1. **Ollama (recommended, free, offline after download)**
   - Install from https://ollama.com, then run `ollama pull llama3.2` (about 2 GB, one time).
   - Keep Ollama running, then `python main.py chat`. First line shows `[LLM mode: local LLM via Ollama ...]`.
   - Other model: `OLLAMA_MODEL=qwen2.5:3b` (must support tool calling).
2. **Claude** - `pip install anthropic`, set `ANTHROPIC_API_KEY`, optional `ANTHROPIC_MODEL`.
3. **Offline keyword fallback** - used if neither is available (no LLM; fixed templates).

```bash
python main.py briefing     # LLM-written shift briefing -> outputs/briefing.md
python main.py chat         # ask: "Why is U0173 risky?", "Any issues on N118AX?"
```

## Run
```bash
pip install -r requirements.txt
python main.py all                  # generate data -> train -> scan fleet -> replay a unit
python main.py query U0173          # assess one unit (optionally: query U0173 150)
python main.py replay U0001         # plot when the agent would have alerted
python -m unittest discover -s tests -v
```

## Outputs (`outputs/`)
`metrics.json`, `fleet_report.txt`, `work_orders.json/.csv`, `risk_distribution.png`, `replay_<unit>.png`.

## Using real data
The data is simulated (no network/real fleet data was available). To use real data, provide a CSV with
columns `unit_id, tail_number, component, cycle, sensor_1..sensor_4` (plus `rul` for training) and
point `DATA` in `main.py` at it. Update sensor names/tolerances in `src/config.py`.
Real deployments need validation against actual removals and airworthiness-authority-approved procedures;
this is a decision-support prototype, not a certified maintenance tool.

## Layout
```
main.py            CLI
src/config.py      components, thresholds, recommended actions
src/data_generator.py  synthetic run-to-failure data
src/features.py    feature engineering
src/model.py       training + evaluation
src/agent.py       the ML agent (assess, scan, work orders, report, memory)
src/llm_agent.py   LLM layer: tool-use loop, briefing, offline fallback
tests/             unit tests
```
