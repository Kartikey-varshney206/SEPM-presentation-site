"""Feature engineering for passenger demand forecasting."""
from __future__ import annotations

import numpy as np
import pandas as pd

LAGS = [1, 2, 24, 48, 168]  # hours: previous hours, 1 day, 2 days, 1 week
ROLL_WINDOWS = [3, 24]

CATEGORICAL = ["route_id"]
BASE_FEATURES = [
    "hour", "dayofweek", "month", "is_weekend", "hour_sin", "hour_cos",
    "dow_sin", "dow_cos", "rain", "temperature_c", "is_holiday", "is_event",
]


def add_calendar_features(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    ts = pd.to_datetime(df["timestamp"])
    df["hour"] = ts.dt.hour
    df["dayofweek"] = ts.dt.dayofweek
    df["month"] = ts.dt.month
    df["is_weekend"] = (df["dayofweek"] >= 5).astype(int)
    df["hour_sin"] = np.sin(2 * np.pi * df["hour"] / 24)
    df["hour_cos"] = np.cos(2 * np.pi * df["hour"] / 24)
    df["dow_sin"] = np.sin(2 * np.pi * df["dayofweek"] / 7)
    df["dow_cos"] = np.cos(2 * np.pi * df["dayofweek"] / 7)
    return df


def add_lag_features(df: pd.DataFrame) -> pd.DataFrame:
    """Lag / rolling features computed per route (no look-ahead leakage)."""
    df = df.sort_values(["route_id", "timestamp"]).copy()
    g = df.groupby("route_id")["passengers"]
    for lag in LAGS:
        df[f"lag_{lag}"] = g.shift(lag)
    shifted = g.shift(1)
    for w in ROLL_WINDOWS:
        df[f"roll_mean_{w}"] = (
            shifted.groupby(df["route_id"]).rolling(w).mean().reset_index(level=0, drop=True)
        )
    return df


def lag_feature_names() -> list[str]:
    return [f"lag_{l}" for l in LAGS] + [f"roll_mean_{w}" for w in ROLL_WINDOWS]


def build_feature_frame(df: pd.DataFrame) -> pd.DataFrame:
    df = add_calendar_features(df)
    df = add_lag_features(df)
    df = pd.get_dummies(df, columns=CATEGORICAL, prefix="route", dtype=int)
    return df


def feature_columns(df: pd.DataFrame) -> list[str]:
    route_cols = sorted(c for c in df.columns if c.startswith("route_"))
    return BASE_FEATURES + lag_feature_names() + route_cols
