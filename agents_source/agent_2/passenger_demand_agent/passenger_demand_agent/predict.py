"""Run the agent: forecast the next N hours and print/save recommendations.

Usage:
    python predict.py                      # next 24h from the end of the sample data
    python predict.py --horizon 12 --route R1_Downtown_Express
    python predict.py --history data/passenger_demand.csv --out outputs/recs.csv
"""
import argparse
from pathlib import Path

import pandas as pd

from src.agent import PassengerDemandAgent, recommendations_to_frame

ROOT = Path(__file__).parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default=str(ROOT / "models" / "demand_agent.joblib"))
    ap.add_argument("--history", default=str(ROOT / "data" / "passenger_demand.csv"))
    ap.add_argument("--horizon", type=int, default=24)
    ap.add_argument("--route", help="limit to a single route_id")
    ap.add_argument("--out", default=str(ROOT / "outputs" / "recommendations.csv"))
    args = ap.parse_args()

    agent = PassengerDemandAgent.load(args.model)
    hist = pd.read_csv(args.history, parse_dates=["timestamp"])
    if args.route:
        hist = hist[hist["route_id"] == args.route]
    hist = hist.groupby("route_id", group_keys=False).tail(24 * 14)  # last 2 weeks is plenty

    forecast = agent.forecast(hist, horizon_hours=args.horizon)
    recs = recommendations_to_frame(agent.recommend(forecast))
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    recs.to_csv(args.out, index=False)

    pd.set_option("display.width", 200, "display.max_colwidth", 70)
    print(recs.to_string(index=False))
    print("\nStatus summary:\n", recs["status"].value_counts().to_string())
    print(f"\nSaved to {args.out}")


if __name__ == "__main__":
    main()
