"""CLI and Analytics Runner for the Crowd Management System Agent."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from crowd_engine import CrowdManagementAgent, ZONES
from vision_counter import analyze_crowd_image, ensure_sample_frames

BASE_DIR = Path(__file__).resolve().parent


def generate_analytics_chart(agent: CrowdManagementAgent, history: list[dict], save_path: Path) -> None:
    """Render a 2-panel warm-themed crowd density & 15m ML forecast chart."""
    snap = agent.snapshot()
    zones = snap["zones"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4))
    fig.patch.set_facecolor("#FFFBF7")
    for ax in (ax1, ax2):
        ax.set_facecolor("#FFF7EE")

    # Left panel: Current vs 15-min ML Predicted Density per zone
    names = [z["name"].replace(" ", "\n") for z in zones]
    cur = [z["density"] for z in zones]
    pred = [z["forecast_15m_density"] for z in zones]
    x = range(len(zones))
    w = 0.36
    ax1.bar([i - w / 2 for i in x], cur, width=w, color="#F97316", label="Current Density")
    ax1.bar([i + w / 2 for i in x], pred, width=w, color="#1C1917", alpha=0.8, label="ML 15m Forecast")
    ax1.axhline(1.08, color="#DC2626", linestyle="--", linewidth=1.1, label="Fruin LoS E Threshold (1.08)")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(names, fontsize=7.5)
    ax1.set_ylabel("Density (pax / m^2)")
    ax1.set_title("Zone Density vs ML 15-Min Forecast", fontweight="bold", color="#1C1917")
    ax1.legend(fontsize=7.5)
    ax1.grid(axis="y", color="#F0E2D4")

    # Right panel: Peak density trajectory with AI autopilot interventions
    mins = [h["sim_minute"] for h in history]
    peaks = [h["peak_density"] for h in history]
    ax2.plot(mins, peaks, "o-", color="#EA580C", linewidth=2.2, label="Peak Hub Density")
    ax2.axhline(1.08, color="#DC2626", linestyle="--", linewidth=1.1, label="High Congestion")
    ax2.axhline(0.72, color="#059669", linestyle=":", linewidth=1.1, label="Comfortable Flow (LoS C)")
    ax2.set_xlabel("Simulated Minutes")
    ax2.set_ylabel("Peak Density (pax / m^2)")
    ax2.set_title(f"Autopilot Mitigation Curve ({snap['scenario']})", fontweight="bold", color="#1C1917")
    ax2.legend(fontsize=7.5)
    ax2.grid(True, color="#F0E2D4")

    fig.tight_layout()
    fig.savefig(save_path, dpi=140)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description="Crowd Management System Agent")
    ap.add_argument("--scenario", default="train_delay", choices=["normal_peak", "train_delay", "stadium_rush", "gate_evacuation"])
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--chart", default=str(BASE_DIR / "crowd_analytics.png"))
    ap.add_argument("--vision", choices=["rush", "calm"], default="rush")
    args = ap.parse_args()

    samples = ensure_sample_frames()
    vision_res = analyze_crowd_image(samples[args.vision].read_bytes(), zone_area_sqm=ZONES["metro_p1"].area_sqm, is_synthetic_sample=True)

    agent = CrowdManagementAgent()
    agent.apply_scenario(args.scenario)
    history = [agent.snapshot()]
    actions_taken = []
    for _ in range(args.steps):
        snap = agent.step(dt_min=1.0)
        history.append(snap)
        if snap.get("last_action"):
            actions_taken.append((snap["sim_minute"], snap["last_action"]))

    generate_analytics_chart(agent, history, Path(args.chart))
    final = agent.snapshot()

    print(f"=== CROWD MANAGEMENT SYSTEM AGENT ({args.scenario}) ===")
    print(f"OpenCV Vision Check ({args.vision}): detected {vision_res['detected_in_frame']} pax in FOV -> est. {vision_res['estimated_zone_passengers']} pax in zone")
    print(f"Initial Peak Density: {history[0]['peak_density']} pax/m2 (LoS {history[0]['overall_los']} / {history[0]['overall_risk']})")
    print(f"Final Peak Density  : {final['peak_density']} pax/m2 (LoS {final['overall_los']} / {final['overall_risk']}) after {args.steps}m")
    print("\nZone Telemetry & ML 15-Min Forecast:")
    for z in final["zones"]:
        print(f"  - {z['name']:<22} {z['count']:>3}/{z['capacity']:<3} pax | {z['density']:>5.2f} pax/m2 (LoS {z['los']}) -> 15m ML: {z['forecast_15m_density']:.2f} (LoS {z['forecast_15m_los']})")
    if actions_taken:
        print("\nVerified AI Interventions Executed:")
        for t, act in actions_taken:
            print(f"  [t+{t}m] {act['action']}: {act['description']} (verified -{act['reduction_pct']}%)")


if __name__ == "__main__":
    main()
