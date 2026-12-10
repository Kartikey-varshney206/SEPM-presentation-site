import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd

from src.agent import PassengerDemandAgent
from src.data_generator import generate_demand_data


def _trained():
    df = generate_demand_data(days=90, seed=1)
    agent = PassengerDemandAgent()
    metrics = agent.train(df, test_days=14)
    return df, agent, metrics


def test_training_beats_naive_baseline():
    _, _, m = _trained()
    assert m["MAE"] < m["baseline_MAE_(same_hour_yesterday)"]


def test_forecast_shape_and_nonnegative():
    df, agent, _ = _trained()
    hist = df.groupby("route_id", group_keys=False).tail(24 * 14)
    fc = agent.forecast(hist, horizon_hours=12)
    assert len(fc) == 12 * df["route_id"].nunique()
    assert (fc["predicted_passengers"] >= 0).all()


def test_recommendations_have_status():
    df, agent, _ = _trained()
    hist = df.groupby("route_id", group_keys=False).tail(24 * 14)
    recs = agent.recommend(agent.forecast(hist, horizon_hours=6))
    assert recs and all(r.status in {"CRITICAL", "HIGH", "NORMAL", "LOW"} for r in recs)


def test_save_load_roundtrip(tmp_path):
    _, agent, _ = _trained()
    p = tmp_path / "m.joblib"
    agent.save(p)
    loaded = PassengerDemandAgent.load(p)
    assert loaded.feature_cols == agent.feature_cols
