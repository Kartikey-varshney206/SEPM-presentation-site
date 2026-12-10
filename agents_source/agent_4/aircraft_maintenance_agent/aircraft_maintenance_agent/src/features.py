"""Causal feature engineering for sensor streams (only past data per row)."""
import pandas as pd

from .config import BASELINE_CYCLES, COMPONENTS, COMPONENT_NAMES, SENSOR_COLS


def _tolerance_map():
    return {
        c: [s[3] for s in COMPONENTS[c]["sensors"]] for c in COMPONENT_NAMES
    }


def add_features(df):
    """Return a copy of df with engineered features. df needs unit_id, component, cycle, sensor_1..4."""
    df = df.sort_values(["unit_id", "cycle"]).reset_index(drop=True).copy()
    tol = _tolerance_map()
    grp = df.groupby("unit_id")

    new_cols = {}
    for i, s in enumerate(SENSOR_COLS):
        tol_i = df["component"].map({c: tol[c][i] for c in COMPONENT_NAMES})
        baseline = grp[s].transform(lambda x: x.iloc[:BASELINE_CYCLES].mean())
        z = (df[s] - baseline) / tol_i                       # deviation in "tolerance units"
        new_cols[f"{s}_z"] = z
    df = pd.concat([df, pd.DataFrame(new_cols)], axis=1)

    grp = df.groupby("unit_id")
    feats = {}
    for s in SENSOR_COLS:
        z = f"{s}_z"
        feats[f"{s}_mean5"] = grp[z].transform(lambda x: x.rolling(5, min_periods=1).mean())
        feats[f"{s}_mean15"] = grp[z].transform(lambda x: x.rolling(15, min_periods=1).mean())
        feats[f"{s}_std10"] = grp[z].transform(lambda x: x.rolling(10, min_periods=2).std()).fillna(0)
        feats[f"{s}_slope10"] = grp[z].transform(lambda x: x.diff(10) / 10).fillna(0)
    for c in COMPONENT_NAMES:
        feats[f"is_{c}"] = (df["component"] == c).astype(int)
    return pd.concat([df, pd.DataFrame(feats)], axis=1)


def feature_columns():
    cols = []
    for s in SENSOR_COLS:
        cols += [f"{s}_z", f"{s}_mean5", f"{s}_mean15", f"{s}_std10", f"{s}_slope10"]
    cols += ["cycle"] + [f"is_{c}" for c in COMPONENT_NAMES]
    return cols
