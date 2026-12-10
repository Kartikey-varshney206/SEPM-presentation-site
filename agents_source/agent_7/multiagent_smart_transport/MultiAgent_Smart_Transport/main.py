"""
Multi-Agent Smart Transport System - main entry point.

Examples
    python main.py                       # run 4 hours of city time (07:30 -> 11:30)
    python main.py --minutes 600         # run 10 hours (covers the evening peak too)
    python main.py --seed 7 --quiet      # different random city day, summary only
    python main.py --dashboard           # live web dashboard on http://localhost:8000
"""
import argparse
import csv
import json
import os
import sys

from core.simulation import TransportSystem

BASE = os.path.dirname(os.path.abspath(__file__))


def print_status(system):
    k = system.decision.kpis()
    print(f"[{k['clock']}] weather={k['weather']:<5} congestion={k['congestion_index']:5.1f}  "
          f"waiting={k['passengers_waiting']:<3} completed={k['trips_completed']:<4} "
          f"avg_wait={k['avg_wait_min']:4.1f}m  util={k['fleet_utilization_pct']:5.1f}%  "
          f"incidents={k['active_incidents']}  EV_batt={k['avg_ev_battery_pct']:5.1f}%")


def save_outputs(system, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    report_path = os.path.join(out_dir, "simulation_report.json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(system.report(), f, indent=2, default=str)
    csv_path = os.path.join(out_dir, "kpi_timeline.csv")
    rows = system.decision.history
    if rows:
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
    return report_path, csv_path


def main(argv=None):
    p = argparse.ArgumentParser(description="Multi-Agent Smart Transport System")
    p.add_argument("--minutes", type=int, default=240, help="simulated minutes (1 tick = 1 minute)")
    p.add_argument("--seed", type=int, default=42, help="random seed (different city day)")
    p.add_argument("--vehicles", type=int, default=16, help="fleet size")
    p.add_argument("--quiet", action="store_true", help="only print the final summary")
    p.add_argument("--dashboard", action="store_true", help="start the live web dashboard")
    p.add_argument("--port", type=int, default=8000)
    args = p.parse_args(argv)

    if args.dashboard:
        from dashboard.server import serve
        serve(port=args.port, seed=args.seed, vehicles=args.vehicles)
        return

    print("=" * 100)
    print(" MULTI-AGENT SMART TRANSPORT SYSTEM  -  8 collaborating AI agents")
    print("=" * 100)
    system = TransportSystem(seed=args.seed, n_vehicles=args.vehicles)
    print(f" City: {system.world.city.rows}x{system.world.city.cols} junctions, "
          f"{len(system.world.city.roads)} directed roads, {len(system.world.vehicles)} fleet vehicles, "
          f"{len(system.world.units)} ambulances, {len(system.world.stations)} charging stations")
    print(f" Simulating {args.minutes} minutes starting at {system.world.clock} (seed {args.seed})\n")

    def on_tick(s):
        if not args.quiet and s.world.tick % 15 == 0:
            print_status(s)

    system.run(args.minutes, on_tick=on_tick)

    for agent in system.agents_by_number:
        agent.print_report(last_logs=0 if args.quiet else 4)

    print("\n=== Decision-Making Agent: last coordination decisions ===")
    for d in list(system.decision.decisions)[-8:]:
        print(f"  [{d['clock']}] {d['text']}")

    print("\n" + "=" * 100)
    print(" FINAL SYSTEM KPIs")
    print("=" * 100)
    for k, v in system.decision.kpis().items():
        print(f"  {k:<30}: {v}")
    print(f"  {'messages exchanged on bus':<30}: {sum(system.bus.topic_counts.values())}")
    print(f"  {'agent service calls':<30}: {sum(system.bus.service_calls.values())}")

    report_path, csv_path = save_outputs(system, os.path.join(BASE, "outputs"))
    print(f"\n Saved: {os.path.relpath(report_path, BASE)} and {os.path.relpath(csv_path, BASE)}")


if __name__ == "__main__":
    sys.exit(main())
