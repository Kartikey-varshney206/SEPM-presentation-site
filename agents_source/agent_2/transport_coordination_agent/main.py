"""CLI & Matplotlib Analytics Runner for the Transport Coordination Agent."""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from coord_engine import TransportCoordinationAgent

BASE_DIR = Path(__file__).resolve().parent


def generate_coord_chart(before: dict, after: dict, transfers_after: list[dict], scenario: str, save_path: Path) -> None:
    """Plot Before vs After Multi-Modal Coordination KPIs and Transfer Slack."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.4, 4.4))
    fig.patch.set_facecolor("#FFFBF7")
    for ax in (ax1, ax2):
        ax.set_facecolor("#FFF7EE")

    # Left: Before vs After metrics
    labels = ["Sync Score (%)", "Avg Wait (min)", "Missed Pax (%)"]
    b_vals = [before["sync_score"], before["avg_transfer_wait_min"], before["missed_pax_pct"]]
    a_vals = [after["sync_score"], after["avg_transfer_wait_min"], after["missed_pax_pct"]]
    x = range(len(labels))
    w = 0.36
    ax1.bar([i - w / 2 for i in x], b_vals, width=w, color="#94A3B8", label="Uncoordinated")
    ax1.bar([i + w / 2 for i in x], a_vals, width=w, color="#EA580C", label="AI Coordinated")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(labels, fontsize=8.5)
    ax1.set_title(f"Before vs After Coordination ({scenario})", fontweight="bold", color="#1C1917")
    ax1.legend(fontsize=8)
    ax1.grid(axis="y", color="#F0E2D4")

    # Right: Transfer slack per Rail/Metro/Bus handoff
    tx_labels = [f"{t['id']}\n({t['from_mode']}->{t['to_mode']})" for t in transfers_after]
    slacks = [t["slack_min"] for t in transfers_after]
    cols = ["#059669" if s >= 1.5 else "#EA580C" if s >= 0 else "#DC2626" for s in slacks]
    ax2.barh(tx_labels, slacks, color=cols)
    ax2.axvline(0, color="#DC2626", linestyle="--", linewidth=1.0, label="Missed Threshold (0m)")
    ax2.axvline(1.5, color="#059669", linestyle=":", linewidth=1.0, label="Safe Buffer (1.5m)")
    ax2.set_xlabel("Transfer Slack (min)")
    ax2.set_title("Synchronized Transfer Slack Across Modes", fontweight="bold", color="#1C1917")
    ax2.legend(fontsize=7.5)
    ax2.grid(axis="x", color="#F0E2D4")

    fig.tight_layout()
    fig.savefig(save_path, dpi=135)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description="Transport Coordination Agent")
    ap.add_argument(
        "--scenario",
        default="rail_delay_cascade",
        choices=["morning_pulse", "rail_delay_cascade", "metro_signal_fault", "stadium_interchange"],
    )
    ap.add_argument("--chart", default=str(BASE_DIR / "coord_analytics.png"))
    args = ap.parse_args()

    agent = TransportCoordinationAgent()
    before_snap = agent.apply_scenario(args.scenario)
    opt = agent.optimize_step()
    after_snap = agent.snapshot()

    generate_coord_chart(opt["before"], opt["after"], after_snap["transfers"], args.scenario, Path(args.chart))

    print(f"=== TRANSPORT COORDINATION AGENT ({args.scenario}) ===")
    print(f"Sync Score       : {opt['before']['sync_score']}% -> {opt['after']['sync_score']}%")
    print(f"Avg Transfer Wait: {opt['before']['avg_transfer_wait_min']} min -> {opt['after']['avg_transfer_wait_min']} min")
    print(f"Missed Pax       : {opt['before']['missed_pax_pct']}% -> {opt['after']['missed_pax_pct']}%")
    print(f"Pax-Min Saved    : {opt['saved_pax_min']} passenger-minutes")

    if opt["actions"]:
        print("\nCoordination Actions Executed:")
        for a in opt["actions"]:
            print(f"  * {a}")

    print("\nSynchronized Transfer Schedule (Bus <-> Train <-> Metro):")
    for t in after_snap["transfers"]:
        hold_note = f" [hold +{t['hold_applied_min']}m]" if t["hold_applied_min"] > 0 else ""
        print(
            f"  {t['id']} @ {t['hub_name']:<24} | {t['from_line']} -> {t['to_line']} | "
            f"{t['passengers']} pax | slack={t['slack_min']:+.1f}m | {t['status']}{hold_note}"
        )


if __name__ == "__main__":
    main()
