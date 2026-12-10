"""Train the Passenger Demand Prediction Agent.

Usage:
    python train.py                       # uses synthetic data
    python train.py --csv my_data.csv     # uses your own data
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.agent import PassengerDemandAgent
from src.data_generator import generate_demand_data

ROOT = Path(__file__).parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", help="CSV with columns: timestamp,route_id,passengers,rain,"
                                  "temperature_c,is_holiday,is_event")
    ap.add_argument("--days", type=int, default=365, help="days of synthetic data")
    ap.add_argument("--test-days", type=int, default=30)
    args = ap.parse_args()

    (ROOT / "data").mkdir(exist_ok=True)
    (ROOT / "models").mkdir(exist_ok=True)
    (ROOT / "outputs").mkdir(exist_ok=True)

    if args.csv:
        df = pd.read_csv(args.csv, parse_dates=["timestamp"])
    else:
        df = generate_demand_data(days=args.days)
        df.to_csv(ROOT / "data" / "passenger_demand.csv", index=False)
    print(f"Loaded {len(df):,} rows, {df['route_id'].nunique()} routes")

    agent = PassengerDemandAgent()
    metrics = agent.train(df, test_days=args.test_days)
    agent.save(ROOT / "models" / "demand_agent.joblib")
    (ROOT / "outputs" / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))

    # Plot: actual vs predicted for one route, last 7 days of test set
    t = agent._test_frame
    route = sorted(t.columns[t.columns.str.startswith("route_")])[0]
    sub = t[t[route] == 1].tail(24 * 7)
    plt.figure(figsize=(11, 4))
    plt.plot(sub["timestamp"], sub["passengers"], label="Actual")
    plt.plot(sub["timestamp"], sub["pred"], label="Predicted", linestyle="--")
    plt.title(f"Passenger demand: {route.replace('route_', '')} (last 7 days of test set)")
    plt.ylabel("Passengers / hour")
    plt.legend()
    plt.tight_layout()
    plt.savefig(ROOT / "outputs" / "actual_vs_predicted.png", dpi=130)
    print("Saved model + plot to models/ and outputs/")


if __name__ == "__main__":
    main()
