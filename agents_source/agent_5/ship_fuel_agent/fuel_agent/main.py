import argparse
import csv
import random
from dataclasses import replace

from agent import FuelAgent, Leg
from vessel import Vessel


def load(path):
    with open(path, newline="") as f:
        return [Leg(r["leg"], *(float(r[k]) for k in
                ("distance_nm", "wave_m", "wave_angle", "current_kn")))
                for r in csv.DictReader(f)]


def constant_speed(vessel, legs, eta):
    """Baseline: slowest single speed that still arrives on time."""
    for v in vessel.speeds(0.01):
        results = [vessel.sail(v, leg) for leg in legs]
        if sum(h for h, _ in results) <= eta:
            break
    return v, sum(h for h, _ in results), sum(f for _, f in results)


def main():
    p = argparse.ArgumentParser(description="Ship fuel optimization agent")
    p.add_argument("--route", default="route.csv")
    p.add_argument("--eta", type=float, default=185, help="hours allowed for the voyage")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

    vessel = Vessel()
    forecast = load(args.route)
    rng = random.Random(args.seed)
    actual = [replace(l, wave_m=max(0, l.wave_m + rng.gauss(0, 0.4))) for l in forecast]

    agent = FuelAgent(vessel, args.eta)
    agent.run(forecast, actual)

    print(f"\n{'Strategy':<28}{'Hours':>8}{'Fuel (t)':>10}{'Agent saves':>13}")
    rows = [("Agent", agent.elapsed, agent.fuel)]
    _, h, f = constant_speed(vessel, actual, args.eta)
    rows.append(("Constant speed, same ETA", h, f))
    fast = [vessel.sail(14.0, l) for l in actual]
    rows.append(("Fixed 14 kn", sum(x for x, _ in fast), sum(y for _, y in fast)))
    for name, hours, fuel in rows:
        saving = "" if name == "Agent" else f"{(1 - agent.fuel / fuel) * 100:.1f}%"
        print(f"{name:<28}{hours:>8.1f}{fuel:>10.1f}{saving:>13}")
    if agent.elapsed > args.eta:
        print("WARNING: ETA missed")

    with open("voyage_log.csv", "w", newline="") as out:
        w = csv.DictWriter(out, fieldnames=agent.log[0].keys())
        w.writeheader()
        w.writerows(agent.log)


if __name__ == "__main__":
    main()
