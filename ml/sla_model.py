"""Experiment 1: predict, at creation time, whether a complaint will miss its SLA.

SLA target per complaint type = the 75th percentile of resolution time of that type
in the training period (at least 6 hours, at most 30 days). A complaint breaches when
it is resolved later than its target, or is still open past its target when the data
ends. Complaints closed as duplicates are excluded (their closure is not a repair).
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import average_precision_score, roc_auc_score

from ml.common import SEED, best_f1_threshold, bootstrap_ci, cap_categories, make_models, scores, time_split

SLA_QUANTILE = 0.75
CAT_COLS = ["complaint_type", "descriptor", "agency", "community_board", "location_type"]
NUM_COLS = ["sla_hours", "hour", "dow", "month", "is_weekend", "is_night",
            "backlog_agency", "backlog_type", "backlog_agency_board",
            "recent_type_cell_7d", "recent_board_24h", "open_100", "open_250", "open_500",
            "nn_dist_m", "nn_hours", "latitude", "longitude"]


def sla_targets(train: pd.DataFrame, q: float = SLA_QUANTILE) -> tuple[pd.Series, float]:
    closed = train[train.resolution_hours.notna() & (train.is_duplicate == 0)]
    g = closed.groupby("complaint_type").resolution_hours
    target = g.quantile(q)[g.size() >= 30]
    overall = float(closed.resolution_hours.quantile(q))
    return target.clip(6, 720), float(np.clip(overall, 6, 720))


def label_breaches(df: pd.DataFrame, target: pd.Series, overall: float, data_end: pd.Timestamp) -> pd.DataFrame:
    df = df[df.is_duplicate == 0].copy()
    df["sla_hours"] = df.complaint_type.map(target).fillna(overall)
    elapsed_open = (data_end - df.created_date).dt.total_seconds() / 3600.0
    closed = df.resolution_hours.notna()
    df["breach"] = np.where(closed, df.resolution_hours > df.sla_hours, elapsed_open > df.sla_hours).astype(int)
    known = closed | (elapsed_open > df.sla_hours)  # open but not yet due: outcome unknown
    return df[known]


def run(feat: pd.DataFrame) -> dict:
    data_end = feat.created_date.max()
    tr, va, te = time_split(feat)
    target, overall = sla_targets(tr)
    tr, va, te = (label_breaches(x, target, overall, data_end) for x in (tr, va, te))
    tr, va, te = tr.copy(), va.copy(), te.copy()
    cap_categories(tr, [tr, va, te], CAT_COLS)

    X = lambda d: d[CAT_COLS + NUM_COLS]
    rows, preds = [], {}
    for name, model in make_models(CAT_COLS, NUM_COLS).items():
        model.fit(X(tr), tr.breach)
        p_va = model.predict_proba(X(va))[:, 1]
        thr = 0.5 if name == "Majority class" else best_f1_threshold(va.breach, p_va)
        p_te = model.predict_proba(X(te))[:, 1]
        s = scores(te.breach, p_te, thr)
        if name != "Majority class":
            s["roc_auc_ci"] = bootstrap_ci(te.breach, p_te, roc_auc_score)
            s["pr_auc_ci"] = bootstrap_ci(te.breach, p_te, average_precision_score)
        rows.append({"model": name, **s})
        preds[name] = p_te
        if name == "Gradient boosting":
            best = model

    sub = te.sample(min(len(te), 20_000), random_state=SEED)
    imp = permutation_importance(best, X(sub), sub.breach, scoring="roc_auc", n_repeats=5, random_state=SEED)
    importance = (pd.DataFrame({"feature": CAT_COLS + NUM_COLS, "auc_drop": imp.importances_mean, "sd": imp.importances_std})
                  .sort_values("auc_drop", ascending=False).reset_index(drop=True))
    return {
        "metrics": pd.DataFrame(rows),
        "test": te.assign(**{f"p_{k}": v for k, v in preds.items()}),
        "importance": importance,
        "sla_targets": target.rename("sla_hours").reset_index(),
        "split": {k: (str(d.created_date.min()), str(d.created_date.max()), len(d)) for k, d in (("train", tr), ("validation", va), ("test", te))},
        "model": best,
    }
