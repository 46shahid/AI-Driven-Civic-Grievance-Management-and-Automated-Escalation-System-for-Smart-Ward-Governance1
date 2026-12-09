"""Replay of predictive escalation on the test period.

Reactive policy (current system): escalate when the SLA deadline passes; it catches every
breach but with zero warning. Predictive policy: at creation, escalate when predicted
breach risk >= threshold; a caught breach is flagged ``sla_hours`` earlier than the
reactive policy would flag it. The reactive policy stays on as a fallback, so no
breach is missed; the cost of the predictive policy is false alarms.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def replay(test: pd.DataFrame, prob_col: str, thresholds=None) -> pd.DataFrame:
    thresholds = np.round(np.arange(0.20, 0.91, 0.05), 2) if thresholds is None else thresholds
    y = test.breach.to_numpy()
    p = test[prob_col].to_numpy()
    sla = test.sla_hours.to_numpy()
    days = max((test.created_date.max() - test.created_date.min()).total_seconds() / 86400, 1.0)
    n_breach = int(y.sum())
    rows = []
    for th in thresholds:
        flag = p >= th
        caught = flag & (y == 1)
        rows.append({
            "threshold": float(th),
            "breaches_flagged_early_pct": 100.0 * caught.sum() / max(n_breach, 1),
            "precision_pct": 100.0 * caught.sum() / max(flag.sum(), 1),
            "false_alarms_per_100": 100.0 * (flag & (y == 0)).sum() / len(y),
            "escalations_per_day": flag.sum() / days,
            "median_hours_earlier": float(np.median(sla[caught])) if caught.any() else 0.0,
            "total_hours_earlier": float(sla[caught].sum()),
        })
    return pd.DataFrame(rows)
