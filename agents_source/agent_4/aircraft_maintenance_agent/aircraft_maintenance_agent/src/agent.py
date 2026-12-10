"""The Aircraft Maintenance Agent.

Agent loop:  PERCEIVE (sensor history) -> REASON (ML predictions + risk policy + sensor
attribution) -> ACT (work orders, alerts, report) -> REMEMBER (state file used to detect
escalations between scans).
"""
import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from .config import (ACTIONS, COMPONENTS, RISK_ORDER, RISK_POLICY, RUL_CAP, SENSOR_COLS)
from .features import add_features
from .model import load


@dataclass
class Assessment:
    unit_id: str
    tail_number: str
    component: str
    cycle: int
    failure_probability: float
    predicted_rul: float
    risk: str
    drivers: list = field(default_factory=list)
    recommendation: str = ""
    due_within_cycles: int = None
    escalated: bool = False

    def to_dict(self):
        return asdict(self)


class MaintenanceAgent:
    def __init__(self, model_path, state_path=None):
        bundle = load(model_path)
        self.clf, self.reg = bundle["clf"], bundle["reg"]
        self.features = bundle["features"]
        self.test_units = bundle["test_units"]
        self.state_path = state_path
        self.state = {}
        if state_path and os.path.exists(state_path):
            with open(state_path) as f:
                self.state = json.load(f)

    # ---------- reasoning ----------
    @staticmethod
    def classify_risk(prob, rul):
        for level in ("CRITICAL", "HIGH", "MEDIUM"):
            p_thr, r_thr = RISK_POLICY[level]
            if prob >= p_thr or rul <= r_thr:
                return level
        return "LOW"

    @staticmethod
    def explain(row, component):
        """Rank sensors by how far (in tolerance units) they have drifted recently."""
        out = []
        for i, s in enumerate(SENSOR_COLS):
            name = COMPONENTS[component]["sensors"][i][0]
            z = float(row[f"{s}_mean5"])
            out.append((abs(z), f"{name} {'+' if z >= 0 else '-'}{abs(z):.1f} tol vs baseline"))
        out.sort(reverse=True)
        return [text for mag, text in out[:3] if mag >= 2.0]

    def predict_rows(self, feat_df):
        X = feat_df[self.features]
        prob = self.clf.predict_proba(X)[:, 1]
        rul = np.clip(self.reg.predict(X), 0, RUL_CAP)
        return prob, rul

    def assess(self, history_df):
        """Assess one component unit from its full sensor history (latest row = now)."""
        feats = add_features(history_df)
        last = feats.iloc[[-1]]
        prob, rul = self.predict_rows(last)
        prob, rul = float(prob[0]), float(rul[0])
        row = last.iloc[0]
        risk = self.classify_risk(prob, rul)
        due = None
        if risk in ("CRITICAL", "HIGH", "MEDIUM"):
            due = 0 if risk == "CRITICAL" else max(1, int(0.6 * rul))
        a = Assessment(
            unit_id=row["unit_id"], tail_number=row["tail_number"], component=row["component"],
            cycle=int(row["cycle"]), failure_probability=round(prob, 3),
            predicted_rul=round(rul, 1), risk=risk,
            drivers=self.explain(row, row["component"]),
            recommendation=ACTIONS[row["component"]][risk], due_within_cycles=due,
        )
        prev = self.state.get(a.unit_id)
        if prev and RISK_ORDER.index(risk) > RISK_ORDER.index(prev["risk"]):
            a.escalated = True
        return a

    # ---------- acting ----------
    def scan_fleet(self, snapshot_df):
        """Assess every unit in a fleet snapshot, persist state, return sorted assessments."""
        results = [self.assess(u) for _, u in snapshot_df.groupby("unit_id")]
        results.sort(key=lambda a: (-RISK_ORDER.index(a.risk), a.predicted_rul))
        self._remember(results)
        return results

    def _remember(self, results):
        stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for a in results:
            self.state[a.unit_id] = {"risk": a.risk, "cycle": a.cycle,
                                     "predicted_rul": a.predicted_rul, "updated": stamp}
        if self.state_path:
            with open(self.state_path, "w") as f:
                json.dump(self.state, f, indent=2)

    @staticmethod
    def work_orders(results):
        orders = []
        for n, a in enumerate((r for r in results if r.risk != "LOW"), start=1):
            orders.append({
                "work_order": f"WO-{n:04d}", "priority": a.risk, "tail_number": a.tail_number,
                "component": a.component, "unit_id": a.unit_id,
                "predicted_rul_cycles": a.predicted_rul,
                "failure_probability": a.failure_probability,
                "due_within_cycles": a.due_within_cycles,
                "action": a.recommendation, "evidence": "; ".join(a.drivers) or "model trend",
                "escalated_since_last_scan": a.escalated,
            })
        return orders

    @staticmethod
    def report(results, truth=None):
        counts = {lvl: sum(1 for r in results if r.risk == lvl) for lvl in reversed(RISK_ORDER)}
        lines = ["AIRCRAFT MAINTENANCE AGENT - FLEET HEALTH REPORT",
                 f"Generated: {datetime.now(timezone.utc):%Y-%m-%d %H:%M UTC}",
                 f"Components assessed: {len(results)}  |  " +
                 "  ".join(f"{k}: {v}" for k, v in counts.items()), "=" * 78]
        for a in results:
            if a.risk == "LOW":
                continue
            line = (f"[{a.risk:8}] {a.tail_number} {a.component:22} unit {a.unit_id} "
                    f"P(fail<=30cyc)={a.failure_probability:.2f}  RUL~{a.predicted_rul:.0f} cyc")
            if a.escalated:
                line += "  ** ESCALATED **"
            lines.append(line)
            if a.drivers:
                lines.append(f"           evidence: {'; '.join(a.drivers)}")
            due = "IMMEDIATELY" if a.due_within_cycles == 0 else f"within {a.due_within_cycles} cycles"
            lines.append(f"           action ({due}): {a.recommendation}")
        if truth is not None:
            lines.append("=" * 78)
            lines.append("Simulation check (true remaining life is only known in the simulator):")
            tdf = pd.DataFrame([{"risk": r.risk, "pred": r.predicted_rul, "true": truth[r.unit_id]}
                                for r in results])
            for lvl in reversed(RISK_ORDER):
                s = tdf[tdf["risk"] == lvl]
                if len(s):
                    lines.append(f"  {lvl:8} n={len(s):3}  mean true RUL={s['true'].mean():6.1f}  "
                                 f"mean predicted RUL={s['pred'].mean():6.1f}")
        return "\n".join(lines)
