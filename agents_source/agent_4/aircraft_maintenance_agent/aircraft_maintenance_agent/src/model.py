"""Train and evaluate the failure-prediction models (classifier + RUL regressor)."""
import json

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import (average_precision_score, f1_score, mean_absolute_error,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import GroupShuffleSplit

from .config import FAILURE_HORIZON, RISK_POLICY, RUL_CAP, SEED
from .features import add_features, feature_columns


def train(raw_df, model_path, metrics_path=None, seed=SEED):
    df = add_features(raw_df)
    cols = feature_columns()
    df["y_fail"] = (df["rul"] <= FAILURE_HORIZON).astype(int)
    df["y_rul"] = df["rul"].clip(upper=RUL_CAP)

    # split by unit (never mix cycles of one unit across train/test)
    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=seed)
    tr_idx, te_idx = next(gss.split(df, groups=df["unit_id"]))
    tr, te = df.iloc[tr_idx], df.iloc[te_idx]

    clf = HistGradientBoostingClassifier(max_iter=250, learning_rate=0.08, max_depth=6,
                                         class_weight="balanced", random_state=seed)
    clf.fit(tr[cols], tr["y_fail"])
    reg = HistGradientBoostingRegressor(max_iter=300, learning_rate=0.08, max_depth=6,
                                        random_state=seed)
    reg.fit(tr[cols], tr["y_rul"])

    proba = clf.predict_proba(te[cols])[:, 1]
    pred = (proba >= 0.5).astype(int)
    rul_pred = np.clip(reg.predict(te[cols]), 0, RUL_CAP)
    near = te["rul"] <= 60
    metrics = {
        "train_units": int(tr["unit_id"].nunique()),
        "test_units": int(te["unit_id"].nunique()),
        "failure_horizon_cycles": FAILURE_HORIZON,
        "roc_auc": float(roc_auc_score(te["y_fail"], proba)),
        "avg_precision": float(average_precision_score(te["y_fail"], proba)),
        "precision@0.5": float(precision_score(te["y_fail"], pred)),
        "recall@0.5": float(recall_score(te["y_fail"], pred)),
        "f1@0.5": float(f1_score(te["y_fail"], pred)),
        "rul_mae_all": float(mean_absolute_error(te["y_rul"], rul_pred)),
        "rul_mae_last60": float(mean_absolute_error(te.loc[near, "y_rul"], rul_pred[near.values])),
    }

    # unit-level early-warning evaluation: when does the agent first raise HIGH+?
    te = te.assign(proba=proba, rul_pred=rul_pred)
    leads, false_alarms = [], 0
    p_thr, r_thr = RISK_POLICY["HIGH"]
    for _, u in te.groupby("unit_id"):
        alert = u[(u["proba"] >= p_thr) | (u["rul_pred"] <= r_thr)]
        if alert.empty:
            leads.append(0)
        else:
            # units are run-to-failure, so the last cycle is the failure cycle
            lead = int(u["cycle"].iloc[-1] - alert["cycle"].iloc[0])
            leads.append(lead)
            if lead > 90:      # alerted far too early
                false_alarms += 1
    leads = np.array(leads)
    metrics["median_alert_lead_cycles"] = float(np.median(leads))
    metrics["units_alerted_ge10_cycles_before_failure_pct"] = float((leads >= 10).mean() * 100)
    metrics["early_false_alarm_units_pct"] = float(false_alarms / len(leads) * 100)

    joblib.dump({"clf": clf, "reg": reg, "features": cols,
                 "test_units": sorted(te["unit_id"].unique().tolist()),
                 "metrics": metrics}, model_path)
    if metrics_path:
        with open(metrics_path, "w") as f:
            json.dump(metrics, f, indent=2)
    return metrics


def load(model_path):
    return joblib.load(model_path)
