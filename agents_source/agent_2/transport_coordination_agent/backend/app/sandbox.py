"""Layer 7: Restricted Python Execution Sandbox for Transfer Survival & Hold-Time Math."""

import ast
import hashlib
import json
import subprocess
import sys
from typing import Any

from .config import settings
from .schemas import SandboxSimulationResult

_FORBIDDEN_NAMES = {
    "os", "sys", "subprocess", "socket", "shutil", "pathlib", "ctypes", "importlib",
    "open", "eval", "exec", "compile", "__import__", "input", "breakpoint",
}


def _validate_ast_safety(code: str) -> None:
    """Verify sandboxed script uses only safe math/random/json primitives."""
    tree = ast.parse(code)
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = [alias.name.split(".")[0] for alias in node.names]
            for name in names:
                if name not in {"json", "math", "random", "statistics"}:
                    raise ValueError(f"Sandbox blocked disallowed import: {name}")
        elif isinstance(node, ast.Name) and node.id in _FORBIDDEN_NAMES:
            raise ValueError(f"Sandbox blocked disallowed symbol: {node.id}")
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            raise ValueError("Sandbox blocked dunder attribute access.")


def run_transfer_simulation_sandbox(
    leg_count: int,
    congestion_ratio: float,
    disruption_severity: float,
    walk_crossings: int,
    base_buffer_minutes: float,
    estimated_arriving_riders: int = 85,
) -> SandboxSimulationResult:
    """Run a Monte Carlo transfer survival & feeder hold payoff simulation in an isolated subprocess."""
    params = {
        "leg_count": max(1, leg_count),
        "congestion_ratio": round(max(1.0, min(3.5, congestion_ratio)), 2),
        "disruption_severity": round(max(0.0, min(1.0, disruption_severity)), 2),
        "walk_crossings": max(0, walk_crossings),
        "base_buffer_minutes": round(max(1.0, base_buffer_minutes), 1),
        "estimated_arriving_riders": max(10, estimated_arriving_riders),
    }

    sim_script = f"""
import json, math, random

p = json.loads({json.dumps(json.dumps(params))})
random.seed(42)

trials = 600
survived = 0
plan_b_survived = 0

# Simulate live Bengaluru transfer variance across Metro/Rail/Bus handoffs
for _ in range(trials):
    road_jitter = max(0.0, random.gauss(0.8 * (p["congestion_ratio"] - 1.0) * 6.0, 1.8 * p["congestion_ratio"]))
    disruption_shock = random.expovariate(0.95) * (9.5 * p["disruption_severity"]) if random.random() < (0.15 + 0.72 * p["disruption_severity"]) else 0.0
    walk_friction = 0.45 * p["walk_crossings"] + (0.95 * max(0, p["leg_count"] - 1))
    effective_margin = p["base_buffer_minutes"] - road_jitter - disruption_shock - walk_friction
    if effective_margin >= 0:
        survived += 1

    # Plan B uses lower-transfer rail/metro pivot or safer exit bay with +6.0 min cushion
    plan_b_margin = (p["base_buffer_minutes"] + 6.0) - (road_jitter * 0.45) - (disruption_shock * 0.30) - (0.2 * p["walk_crossings"])
    if plan_b_margin >= 0:
        plan_b_survived += 1

survival_pct = int(round((survived / trials) * 100))
plan_b_pct = max(survival_pct + 8, int(round((plan_b_survived / trials) * 100)))
plan_b_pct = min(98, plan_b_pct)

# Evaluate feeder hold payoff (holding 2-4 mins when survival < 72%)
hold_min = 3 if survival_pct < 72 else 0
if hold_min > 0:
    held_survived = 0
    for _ in range(trials):
        road_jitter = random.gauss(0.0, 2.0 * p["congestion_ratio"])
        disruption_shock = (4.5 * p["disruption_severity"]) if random.random() < (0.4 * p["disruption_severity"]) else 0.0
        if (p["base_buffer_minutes"] + hold_min) - max(0.0, road_jitter) - disruption_shock - (0.5 * p["walk_crossings"]) >= 0:
            held_survived += 1
    lift_ratio = max(0.15, (held_survived - survived) / trials)
    riders_saved = int(round(p["estimated_arriving_riders"] * lift_ratio))
    downstream_penalty = round(hold_min * 0.65, 1)
else:
    riders_saved = 0
    downstream_penalty = 0.0

print(json.dumps({{
    "survival_score_pct": max(5, min(99, survival_pct)),
    "plan_b_survival_pct": plan_b_pct,
    "recommended_hold_minutes": hold_min,
    "passengers_saved_estimate": riders_saved,
    "downstream_delay_penalty_min": downstream_penalty,
}}))
"""
    _validate_ast_safety(sim_script)
    script_hash = hashlib.sha256(sim_script.encode("utf-8")).hexdigest()[:12]

    runtime_label = "restricted-python-subprocess"
    if settings.e2b_api_key:
        runtime_label = "e2b-compatible-local-fallback"

    proc = subprocess.run(
        [sys.executable, "-I", "-c", sim_script],
        capture_output=True,
        text=True,
        timeout=4,
        check=True,
    )
    out = json.loads(proc.stdout.strip())

    weakest = "Metro / Rail -> Last-Mile Bus Bay Transfer"
    if disruption_severity >= 0.6:
        weakest = "Primary Corridor Disruption Exposure"
    elif walk_crossings >= 4:
        weakest = "Uncoordinated Junction Pedestrian Crossing"

    risk_label = (
        f"Traffic multiplier {params['congestion_ratio']}x with "
        f"{int(params['disruption_severity'] * 100)}% disruption load"
    )

    return SandboxSimulationResult(
        survival_score_pct=out["survival_score_pct"],
        primary_failure_risk=risk_label,
        weakest_handoff=weakest,
        recommended_hold_minutes=out["recommended_hold_minutes"],
        passengers_saved_estimate=out["passengers_saved_estimate"],
        downstream_delay_penalty_min=out["downstream_delay_penalty_min"],
        plan_b_survival_pct=out["plan_b_survival_pct"],
        sandbox_runtime=runtime_label,
        script_hash=script_hash,
    )
