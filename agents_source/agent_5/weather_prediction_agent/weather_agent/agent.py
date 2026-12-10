"""Weather Prediction Agent: observe forecast, assess risk, recommend."""
import argparse
import json
import math
from datetime import datetime, timedelta, timezone

from risk import LEVELS, assess
from weather import DemoWeather, LiveWeather


def distance_nm(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians,
                                 (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = (math.sin((lat2 - lat1) / 2) ** 2 +
         math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * 3440.065 * math.asin(math.sqrt(h))


def evaluate(route, departure, speed, source):
    """Check each waypoint at the ship's estimated arrival time."""
    eta, results = departure, []
    for i, point in enumerate(route):
        if i:
            eta += timedelta(hours=distance_nm(route[i - 1], point) / speed)
        level, reasons = assess(source.at(point["lat"], point["lon"], eta))
        results.append((point["name"], eta, level, reasons))
    return results


def score(results):
    ranks = [LEVELS.index(r[2]) for r in results]
    return max(ranks), sum(ranks)


def recommend(route, departure, speed, source):
    """Try delays of 0-48 h and pick the lowest risk, then shortest delay."""
    options = []
    for delay in range(0, 49, 6):
        results = evaluate(route, departure + timedelta(hours=delay),
                           speed, source)
        options.append((score(results), delay, results))
    return min(options, key=lambda o: (o[0], o[1]))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--route", default="route.json")
    p.add_argument("--speed", type=float, default=14.0, help="knots")
    p.add_argument("--demo", action="store_true", help="synthetic data")
    args = p.parse_args()
    if args.speed <= 0:
        p.error("--speed must be above 0")

    with open(args.route) as f:
        route = json.load(f)
    now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    source = DemoWeather(now) if args.demo else LiveWeather()
    if args.demo:
        print("DEMO MODE: synthetic weather, not a real forecast\n")

    try:
        current = evaluate(route, now, args.speed, source)
        best, delay, planned = recommend(route, now, args.speed, source)
    except (OSError, KeyError, ValueError) as error:
        raise SystemExit(f"Could not get forecast: {error}. Try --demo.")

    print("Risk if departing now (times in UTC)")
    for name, eta, level, reasons in current:
        print(f"  {eta:%d %b %H:%M}  {name:<22} {level:<8} {', '.join(reasons)}")

    worst = LEVELS[best[0]]
    print("\nAgent recommendation:")
    if worst == "DANGER":
        print("  HOLD: every departure window up to 48 h hits dangerous weather.")
    elif worst == "UNKNOWN":
        print("  REVIEW: forecast data is incomplete; check official sources.")
    elif delay:
        print(f"  DELAY departure by {delay} h (worst risk then: {worst}).")
    else:
        print(f"  PROCEED now (worst risk: {worst}).")
    print("  Decision support only. The Master makes the final call.")


if __name__ == "__main__":
    main()
