"""CLI & Matplotlib Analytics Runner for the Karnataka Public Transport Route Agent."""
from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from app.core.agent import task_agent
from app.storage.transit_db import find_bangalore_journeys, transit_db

BASE_DIR = Path(__file__).resolve().parent


def plot_journey_comparison(origin: str, destination: str, journeys: list[dict], save_path: Path) -> None:
    """Plot travel time breakdown and corridor OTP reliability in warm light-orange theme."""
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.4))
    fig.patch.set_facecolor("#FFFBF7")
    for ax in (ax1, ax2):
        ax.set_facecolor("#FFF7EE")

    top_j = journeys[:5]
    labels = [f"Opt {i+1}\n({j['type'].split('(')[0].strip()})" for i, j in enumerate(top_j)]
    ride = [max(0, j["total_time_min"] - j.get("wait_time_min", 0)) for j in top_j]
    wait = [j.get("wait_time_min", 0) for j in top_j]

    x = range(len(top_j))
    ax1.bar(x, ride, color="#EA580C", label="In-Vehicle Time (min)")
    ax1.bar(x, wait, bottom=ride, color="#FDBA74", label="Wait / Transfer (min)")
    ax1.set_xticks(list(x))
    ax1.set_xticklabels(labels, fontsize=7.5)
    ax1.set_ylabel("Minutes")
    ax1.set_title(f"{origin} -> {destination}: Route Options", fontweight="bold", color="#1C1917")
    ax1.legend(fontsize=7.5)
    ax1.grid(axis="y", color="#F0E2D4")

    # Right panel: On-Time Performance (OTP %) of major Karnataka routes
    routes = transit_db.network.get("routes", {})
    sample_ids = [r for r in ("PURPLE", "GREEN", "YELLOW", "500D", "226M", "335E", "G4", "KSRTC_MYS") if r in routes]
    if not sample_ids:
        sample_ids = list(routes.keys())[:8]
    otps = [routes[r].get("otp_pct", routes[r].get("on_time_pct", 88.0)) for r in sample_ids]
    colors = ["#059669" if v >= 92 else "#EA580C" if v >= 80 else "#DC2626" for v in otps]
    ax2.barh(sample_ids, otps, color=colors)
    ax2.axvline(90, color="#1C1917", linestyle="--", linewidth=1.0, label="90% SLA Target")
    ax2.set_xlim(50, 100)
    ax2.set_xlabel("On-Time Performance (%)")
    ax2.set_title("Karnataka Corridor Reliability (OTP %)", fontweight="bold", color="#1C1917")
    ax2.legend(fontsize=7.5)
    ax2.grid(axis="x", color="#F0E2D4")

    fig.tight_layout()
    fig.savefig(save_path, dpi=135)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser(description="Karnataka Public Transport Route Agent CLI")
    ap.add_argument("--origin", default="Kengeri")
    ap.add_argument("--destination", default="Jayanagar")
    ap.add_argument("--mode", default="all", choices=["all", "metro", "bus"])
    ap.add_argument("--optimize", action="store_true", help="Run full 6-step corridor optimization")
    ap.add_argument("--query", default="", help="Natural language transit query")
    ap.add_argument("--chart", default=str(BASE_DIR / "route_analytics.png"))
    args = ap.parse_args()

    transit_db.reset()
    summary = transit_db.get_network_summary()
    print(f"=== {summary['network_name']} ===")
    print(f"Coverage: {summary['route_count']} routes | {summary['stop_count']} stops | Overcrowded: {', '.join(summary['overcrowded_routes'])}")

    if args.optimize or args.query:
        goal = args.query or "Optimize BMTC routes 500D and 226M with Namma Metro PURPLE and GREEN lines to reduce crowding and missed transfers"
        task = asyncio.run(task_agent.create_and_start_task(goal=goal, auto_execute=True))
        print(f"\nTask Status: {task.status.value} | Verification: {task.verification.status.value}")
        for idx, step in enumerate(task.steps, 1):
            print(f"  Step {idx}: {step.tool_name} -> {step.status.value}")
        print("\n" + (task.final_response or ""))

    res = find_bangalore_journeys(
        origin_query=args.origin,
        destination_query=args.destination,
        routes=transit_db.network.get("routes", {}),
        stops=transit_db.network.get("stops", {}),
        mode_filter=args.mode,
    )
    if res.get("found") and res.get("journeys"):
        print(f"\nMulti-Modal Journeys ({res['origin_resolved']} -> {res['destination_resolved']}):")
        for i, j in enumerate(res["journeys"][:5], 1):
            sf = "Step-Free" if j.get("step_free") else "Stairs/Transfer"
            print(f"  {i}. [{j['type']}] {j['summary']} | {j['total_time_min']} min (wait {j.get('wait_time_min', 0)}m, {j['transfers']} transfer, {sf})")
        plot_journey_comparison(res["origin_resolved"], res["destination_resolved"], res["journeys"], Path(args.chart))
    elif not (args.optimize or args.query):
        print(f"\nNo direct/1-transfer match for {args.origin} -> {args.destination} ({args.mode}).")


if __name__ == "__main__":
    main()
