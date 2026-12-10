"""Aircraft Maintenance Agent - command line entry point.

Usage:
  python main.py all                 # generate data, train, scan fleet, replay a unit
  python main.py generate            # create synthetic sensor data
  python main.py train               # train models and print metrics
  python main.py scan                # fleet scan -> report + work orders
  python main.py replay [UNIT_ID]    # replay one unit's life, show when the agent alerts
  python main.py query UNIT_ID [CYCLE]  # assess a single unit at a given cycle
  python main.py briefing            # LLM-written shift briefing (uses Ollama or Claude if available)
  python main.py chat                # chat with the LLM maintenance agent (tool use)
  python main.py chat "question"     # one-shot question
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.agent import MaintenanceAgent
from src.config import RISK_POLICY, SEED
from src.data_generator import generate_fleet
from src.features import add_features
from src.llm_agent import LLMMaintenanceAgent, ToolBox
from src.llm_agent import LLMMaintenanceAgent, ToolBox
from src.model import train

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data", "fleet_sensor_data.csv")
MODEL = os.path.join(ROOT, "models", "failure_model.joblib")
OUT = os.path.join(ROOT, "outputs")


def cmd_generate():
    os.makedirs(os.path.dirname(DATA), exist_ok=True)
    df = generate_fleet()
    df.to_csv(DATA, index=False)
    print(f"Generated {len(df):,} rows, {df['unit_id'].nunique()} component units -> {DATA}")


def cmd_train():
    os.makedirs(os.path.dirname(MODEL), exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    metrics = train(pd.read_csv(DATA), MODEL, os.path.join(OUT, "metrics.json"))
    print("Held-out test metrics:")
    for k, v in metrics.items():
        print(f"  {k:48} {v:.3f}" if isinstance(v, float) else f"  {k:48} {v}")


def _snapshot(agent, df):
    """Hold-out units cut at a random point in their life = 'fleet as of today'."""
    rng = np.random.default_rng(SEED + 1)
    parts, truth = [], {}
    for uid in agent.test_units:
        u = df[df["unit_id"] == uid]
        life = len(u)
        cut = int(rng.integers(int(0.3 * life), life))   # failure not yet happened
        parts.append(u.iloc[:cut])
        truth[uid] = life - cut
    return pd.concat(parts, ignore_index=True), truth


def cmd_scan():
    os.makedirs(OUT, exist_ok=True)
    agent = MaintenanceAgent(MODEL, os.path.join(OUT, "agent_state.json"))
    snap, truth = _snapshot(agent, pd.read_csv(DATA))
    results = agent.scan_fleet(snap)
    report = agent.report(results, truth)
    orders = agent.work_orders(results)
    with open(os.path.join(OUT, "fleet_report.txt"), "w") as f:
        f.write(report)
    with open(os.path.join(OUT, "work_orders.json"), "w") as f:
        json.dump(orders, f, indent=2)
    pd.DataFrame(orders).to_csv(os.path.join(OUT, "work_orders.csv"), index=False)

    counts = pd.Series([r.risk for r in results]).value_counts()
    counts.reindex(["LOW", "MEDIUM", "HIGH", "CRITICAL"]).fillna(0).plot(
        kind="bar", color=["#4caf50", "#fbc02d", "#fb8c00", "#d32f2f"])
    plt.title("Fleet risk distribution"); plt.ylabel("components"); plt.tight_layout()
    plt.savefig(os.path.join(OUT, "risk_distribution.png"), dpi=120); plt.close()

    print("\n".join(report.splitlines()[:40]))
    print(f"\n... full report: outputs/fleet_report.txt | {len(orders)} work orders created")


def cmd_replay(unit_id=None):
    os.makedirs(OUT, exist_ok=True)
    agent = MaintenanceAgent(MODEL)
    df = pd.read_csv(DATA)
    unit_id = unit_id or agent.test_units[0]
    u = add_features(df[df["unit_id"] == unit_id])
    prob, rul = agent.predict_rows(u)
    risk = [agent.classify_risk(p, r) for p, r in zip(prob, rul)]
    life = int(u["cycle"].max())
    first = next((int(c) for c, r in zip(u["cycle"], risk) if r in ("HIGH", "CRITICAL")), None)
    comp = u["component"].iloc[0]
    print(f"Unit {unit_id} ({comp}) failed at cycle {life}.")
    if first:
        print(f"Agent first raised HIGH/CRITICAL at cycle {first} -> {life - first} cycles of warning.")
    else:
        print("Agent never raised HIGH/CRITICAL for this unit.")

    fig, ax = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    ax[0].plot(u["cycle"], prob, color="#d32f2f"); ax[0].axhline(RISK_POLICY["HIGH"][0], ls="--", c="grey")
    ax[0].set_ylabel("P(fail within 30 cycles)")
    ax[1].plot(u["cycle"], u["rul"].clip(upper=150), label="true RUL (capped)")
    ax[1].plot(u["cycle"], rul, label="predicted RUL"); ax[1].legend(); ax[1].set_ylabel("RUL (cycles)")
    for a in ax:
        if first: a.axvline(first, color="orange", ls=":")
    ax[1].set_xlabel("flight cycle"); fig.suptitle(f"Replay: {unit_id} ({comp})")
    plt.tight_layout(); path = os.path.join(OUT, f"replay_{unit_id}.png")
    plt.savefig(path, dpi=120); plt.close()
    print(f"Plot saved: {path}")


def cmd_query(unit_id, cycle=None):
    agent = MaintenanceAgent(MODEL)
    u = pd.read_csv(DATA)
    u = u[u["unit_id"] == unit_id]
    if u.empty:
        sys.exit(f"Unknown unit {unit_id}")
    if cycle:
        u = u[u["cycle"] <= int(cycle)]
    a = agent.assess(u)
    print(json.dumps(a.to_dict(), indent=2))


def _llm_agent():
    agent = MaintenanceAgent(MODEL)
    snap, _ = _snapshot(agent, pd.read_csv(DATA))
    llm = LLMMaintenanceAgent(ToolBox(agent, snap))
    mode = f"Claude ({llm.model})" if llm.online else \
        "OFFLINE fallback (set ANTHROPIC_API_KEY and `pip install anthropic` for the LLM)"
    print(f"[mode: {mode}]")
    return llm


def cmd_briefing():
    os.makedirs(OUT, exist_ok=True)
    text = _llm_agent().briefing()
    with open(os.path.join(OUT, "briefing.md"), "w") as f:
        f.write(text)
    print(text)


def cmd_chat(question=None):
    llm = _llm_agent()
    if question:
        print(llm.ask(question)); return
    print("Ask about the fleet (e.g. 'what needs attention on N105AX?', 'why is U0173 risky?'). Ctrl-D to exit.")
    while True:
        try:
            q = input("\n> ").strip()
        except EOFError:
            break
        if q:
            print(llm.ask(q))


def _llm_agent():
    ml_agent = MaintenanceAgent(MODEL)
    snap, _ = _snapshot(ml_agent, pd.read_csv(DATA))
    llm = LLMMaintenanceAgent(ToolBox(ml_agent, snap))
    names = {"ollama": f"local LLM via Ollama ({llm.model})", "claude": f"Claude ({llm.model})",
             "offline": "OFFLINE keyword fallback (no LLM found - see README to enable Ollama)"}
    print(f"[LLM mode: {names[llm.mode]}]")
    return llm


def cmd_briefing():
    os.makedirs(OUT, exist_ok=True)
    text = _llm_agent().briefing()
    with open(os.path.join(OUT, "briefing.md"), "w") as f:
        f.write(text)
    print(text)


def cmd_chat():
    llm = _llm_agent()
    print("Ask about the fleet (e.g. 'What are the most urgent issues?', 'Why is U0173 risky?'). 'quit' to exit.")
    while True:
        try:
            q = input("\nyou> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if q.lower() in ("quit", "exit", ""):
            break
        print("\nagent>", llm.ask(q))


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    args = sys.argv[2:]
    if cmd == "all":
        cmd_generate(); cmd_train(); cmd_scan(); cmd_replay(); cmd_briefing(); cmd_briefing()
    elif cmd == "generate": cmd_generate()
    elif cmd == "train": cmd_train()
    elif cmd == "scan": cmd_scan()
    elif cmd == "replay": cmd_replay(*args[:1])
    elif cmd == "briefing": cmd_briefing()
    elif cmd == "chat": cmd_chat()
    elif cmd == "query" and args: cmd_query(*args[:2])
    elif cmd == "briefing": cmd_briefing()
    elif cmd == "chat": cmd_chat(*args[:1])
    else: print(__doc__)


if __name__ == "__main__":
    main()
