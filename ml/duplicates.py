"""Experiment 2: detect duplicate complaints at creation time.

Label: the agency closed the complaint as a duplicate of an earlier one (NYC 311
resolution description mentions "duplicate"). These are agency judgements, so they
are weak labels: practice differs between agencies.

Baselines are the rules a grievance system would use without learning:
  * GPS rule     : an earlier same-type complaint, still open, within 100 m and 30 days
  * GPS + text   : the GPS rule and the same descriptor (stand-in for CivicAI's text-similarity check)
  * Same address : an earlier same-type open complaint at the same street address
Learned models use the same information as features.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from ml.common import best_f1_threshold, bootstrap_ci, cap_categories, make_models, scores, time_split

CAT_COLS = ["complaint_type", "descriptor", "agency", "community_board", "location_type"]
NUM_COLS = ["nn_dist_m", "nn_hours", "nn_same_desc", "nn_same_addr", "open_100", "open_250", "open_500",
            "recent_type_cell_7d", "backlog_type", "hour", "dow", "is_weekend", "is_night"]


def rules(d: pd.DataFrame) -> dict:
    gps = (d.nn_dist_m <= 100).astype(int)
    return {
        "Rule: GPS (100 m, 30 days)": gps,
        "Rule: GPS + same descriptor": (gps & d.nn_same_desc).astype(int),
        "Rule: same address": d.nn_same_addr.astype(int),
    }


def run(feat: pd.DataFrame) -> dict:
    tr, va, te = (x.copy() for x in time_split(feat))
    cap_categories(tr, [tr, va, te], CAT_COLS)
    y_te = te.is_duplicate.to_numpy()
    rows, preds = [], {}
    for name, pred in rules(te).items():
        s = scores(y_te, pred.to_numpy().astype(float), 0.5)
        s["roc_auc"] = s["pr_auc"] = np.nan  # a hard rule has no ranking
        rows.append({"model": name, **s})
        preds[name] = pred.to_numpy()
    X = lambda d: d[CAT_COLS + NUM_COLS]
    for name, model in make_models(CAT_COLS, NUM_COLS).items():
        if name == "Majority class":
            continue
        model.fit(X(tr), tr.is_duplicate)
        thr = best_f1_threshold(va.is_duplicate, model.predict_proba(X(va))[:, 1])
        p = model.predict_proba(X(te))[:, 1]
        s = scores(y_te, p, thr)
        s["roc_auc_ci"] = bootstrap_ci(y_te, p, roc_auc_score)
        s["pr_auc_ci"] = bootstrap_ci(y_te, p, average_precision_score)
        rows.append({"model": name, **s})
        preds[name] = p
    by_agency = (te.groupby("agency").is_duplicate.agg(["mean", "size"])
                 .rename(columns={"mean": "duplicate_rate", "size": "n"}).reset_index())
    return {"metrics": pd.DataFrame(rows), "test": te.assign(**{f"p_{k}": v for k, v in preds.items()}),
            "by_agency": by_agency}
