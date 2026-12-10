"""PassengerDemandAgent: the agent that perceives data, predicts, and recommends.

Agent loop:
    perceive  -> ingest recent passenger counts + context (weather, events)
    predict   -> forecast demand for upcoming hours per route
    act       -> turn forecasts into operational recommendations
                 (extra buses, crowding alerts, headway changes)
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error

from .features import (
    add_calendar_features, build_feature_frame, feature_columns,
    lag_feature_names, LAGS, ROLL_WINDOWS,
)

BUS_CAPACITY = 80          # passengers per bus-hour slot (seated + standing)
BASE_HEADWAY_MIN = 15      # default 15-minute headway => 4 buses/hour
CROWDING_THRESHOLD = 0.85  # utilisation above which we alert


@dataclass
class Recommendation:
    timestamp: str
    route_id: str
    predicted_passengers: int
    buses_needed: int
    suggested_headway_min: int
    status: str
    action: str


class PassengerDemandAgent:
    def __init__(self, model: HistGradientBoostingRegressor | None = None):
        self.model = model or HistGradientBoostingRegressor(
            max_iter=300, learning_rate=0.08, max_depth=8,
            l2_regularization=1.0, random_state=42,
        )
        self.feature_cols: list[str] | None = None
        self.metrics: dict[str, float] = {}

    # ---------------------------------------------------------------- train
    def train(self, df: pd.DataFrame, test_days: int = 30) -> dict[str, float]:
        """Time-based split: last `test_days` days are held out."""
        feats = build_feature_frame(df).dropna().reset_index(drop=True)
        self.feature_cols = feature_columns(feats)
        cutoff = feats["timestamp"].max() - pd.Timedelta(days=test_days)
        train, test = feats[feats["timestamp"] <= cutoff], feats[feats["timestamp"] > cutoff]

        self.model.fit(train[self.feature_cols], train["passengers"])
        pred = np.clip(self.model.predict(test[self.feature_cols]), 0, None)
        y = test["passengers"].values

        naive = test["lag_24"].values  # baseline: same hour yesterday
        self.metrics = {
            "MAE": float(mean_absolute_error(y, pred)),
            "RMSE": float(np.sqrt(mean_squared_error(y, pred))),
            "MAPE_%": float(np.mean(np.abs(y - pred) / np.maximum(y, 1)) * 100),
            "baseline_MAE_(same_hour_yesterday)": float(mean_absolute_error(y, naive)),
            "train_rows": int(len(train)),
            "test_rows": int(len(test)),
        }
        self._test_frame = test.assign(pred=pred)
        return self.metrics

    # -------------------------------------------------------------- predict
    def forecast(self, history: pd.DataFrame, horizon_hours: int = 24,
                 future_context: pd.DataFrame | None = None) -> pd.DataFrame:
        """Recursive multi-step forecast per route.

        history         : columns timestamp, route_id, passengers, rain,
                          temperature_c, is_holiday, is_event (>= 168 h per route)
        future_context  : optional rows (timestamp, route_id, rain, temperature_c,
                          is_holiday, is_event) for the horizon. If missing,
                          the last known weather is carried forward.
        """
        if self.feature_cols is None:
            raise RuntimeError("Agent is not trained/loaded.")
        out = []
        for route, hist in history.groupby("route_id"):
            hist = hist.sort_values("timestamp").reset_index(drop=True)
            if len(hist) < max(LAGS):
                raise ValueError(f"{route}: need >= {max(LAGS)} hourly rows of history.")
            last_ts = hist["timestamp"].max()
            last_row = hist.iloc[-1]
            series = hist.set_index("timestamp")["passengers"].astype(float)

            for h in range(1, horizon_hours + 1):
                ts = last_ts + pd.Timedelta(hours=h)
                ctx = {"rain": last_row["rain"], "temperature_c": last_row["temperature_c"],
                       "is_holiday": 0, "is_event": 0}
                if future_context is not None:
                    m = future_context[(future_context["route_id"] == route)
                                       & (future_context["timestamp"] == ts)]
                    if len(m):
                        ctx.update({k: m.iloc[0][k] for k in ctx})

                row = {"timestamp": ts, "route_id": route, **ctx}
                frame = add_calendar_features(pd.DataFrame([row]))
                for lag in LAGS:
                    frame[f"lag_{lag}"] = series.get(ts - pd.Timedelta(hours=lag), np.nan)
                prev = series[series.index < ts]
                for w in ROLL_WINDOWS:
                    frame[f"roll_mean_{w}"] = prev.tail(w).mean()
                for c in self.feature_cols:
                    if c.startswith("route_"):
                        frame[c] = int(c == f"route_{route}")
                X = frame[self.feature_cols]
                yhat = float(max(0.0, self.model.predict(X)[0]))
                series.loc[ts] = yhat  # feed back for next step
                out.append({"timestamp": ts, "route_id": route,
                            "predicted_passengers": int(round(yhat))})
        return pd.DataFrame(out).sort_values(["route_id", "timestamp"]).reset_index(drop=True)

    # ------------------------------------------------------------------ act
    @staticmethod
    def recommend(forecast: pd.DataFrame) -> list[Recommendation]:
        base_capacity = BUS_CAPACITY * (60 // BASE_HEADWAY_MIN)
        recs: list[Recommendation] = []
        for _, r in forecast.iterrows():
            p = int(r["predicted_passengers"])
            util = p / base_capacity
            needed = max(1, int(np.ceil(p / (BUS_CAPACITY * CROWDING_THRESHOLD))))
            headway = int(np.clip(60 // needed, 3, 30))
            if util > 1.0:
                status, action = "CRITICAL", f"Deploy {needed} buses/hour (headway ~{headway} min); expect overcrowding"
            elif util > CROWDING_THRESHOLD:
                status, action = "HIGH", f"Add buses: {needed}/hour (headway ~{headway} min)"
            elif util < 0.30:
                status, action = "LOW", "Consider longer headway / reallocate vehicles"
            else:
                status, action = "NORMAL", "Maintain scheduled service"
            recs.append(Recommendation(str(r["timestamp"]), r["route_id"], p,
                                       needed, headway, status, action))
        return recs

    # ------------------------------------------------------------ persistence
    def save(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"model": self.model, "feature_cols": self.feature_cols,
                     "metrics": self.metrics}, path)

    @classmethod
    def load(cls, path: str | Path) -> "PassengerDemandAgent":
        blob = joblib.load(path)
        agent = cls(blob["model"])
        agent.feature_cols, agent.metrics = blob["feature_cols"], blob["metrics"]
        return agent


def recommendations_to_frame(recs: list[Recommendation]) -> pd.DataFrame:
    return pd.DataFrame([asdict(r) for r in recs])
