"""Leakage-controlled SLA-breach prediction (the proposed model and its comparisons).

Differs from ml.sla_model in one important way: *label maturity*. A complaint may be
used for training only if its SLA target had already passed at the training cutoff, so
its outcome was really known then. SLA targets come from closures before the cutoff too.
ml.sla_model keeps complaints whose outcome became known only after the cutoff, and drops
complaints that are still open but not yet due, which over-represents fast closures.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.pipeline import Pipeline
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import TargetEncoder

from ml.checks import lookup_rate
from ml.common import SEED, cap_categories, make_models
from ml.sla_model import CAT_COLS, NUM_COLS, sla_targets

GROUPS = {
    "operational load": ["backlog_agency", "backlog_type", "backlog_agency_board", "recent_type_cell_7d",
                         "recent_board_24h", "open_100", "open_250", "open_500", "nn_dist_m", "nn_hours"],
    "location": ["community_board", "latitude", "longitude"],
    "issue detail": ["descriptor", "location_type"],
    "time of report": ["hour", "dow", "month", "is_weekend", "is_night"],
}


def matured_split(feat: pd.DataFrame, val_frac=0.15, test_frac=0.25):
    """Time split in which every label was observable at the end of its own period."""
    t = feat.created_date
    cut_val, cut_test = t.quantile(1 - val_frac - test_frac), t.quantile(1 - test_frac)
    observed_until = max(feat.closed_date.max(), t.max())
    known = feat[(t < cut_val) & (feat.closed_date < cut_val)]
    target, overall = sla_targets(known)

    def label(d, until):
        d = d[d.is_duplicate == 0].copy()
        d["sla_hours"] = d.complaint_type.map(target).fillna(overall)
        due = d.created_date + pd.to_timedelta(d.sla_hours, unit="h")
        d["breach"] = (d.closed_date.isna() | (d.closed_date > due)).astype(int)
        return d[due <= until]

    tr = label(feat[t < cut_val], cut_val)
    va = label(feat[(t >= cut_val) & (t < cut_test)], cut_test)
    te = label(feat[t >= cut_test], observed_until)
    cap_categories(tr, [tr, va, te], CAT_COLS)
    return tr, va, te, {"train_cutoff": str(cut_val), "test_start": str(cut_test), "observed_until": str(observed_until)}


def proposed(cats=CAT_COLS, nums=NUM_COLS) -> Pipeline:
    """Gradient boosting on cross-fitted target encodings: all-numeric trees, so exact TreeSHAP applies."""
    return Pipeline([
        ("prep", ColumnTransformer([("cat", TargetEncoder(target_type="binary", smooth="auto", cv=5, random_state=SEED), list(cats)),
                                    ("num", "passthrough", list(nums))], verbose_feature_names_out=False)),
        ("clf", HistGradientBoostingClassifier(learning_rate=0.06, max_iter=300, max_leaf_nodes=31, min_samples_leaf=60,
                                               l2_regularization=1.0, early_stopping=True, validation_fraction=0.1,
                                               n_iter_no_change=25, random_state=SEED)),
    ])


def fit_predict(tr, va, te):
    """Validation and test probabilities for every model. Calibration is fitted on validation only."""
    cols = CAT_COLS + NUM_COLS
    out = {"Historical-rate lookup": (lookup_rate(tr, va), lookup_rate(tr, te))}
    for name, m in make_models(CAT_COLS, NUM_COLS).items():
        m.fit(tr[cols], tr.breach)
        out[name] = tuple(m.predict_proba(d[cols])[:, 1] for d in (va, te))
    model = proposed().fit(tr[cols], tr.breach)
    p_va, p_te = (model.predict_proba(d[cols])[:, 1] for d in (va, te))
    out["Target-encoded GB (uncalibrated)"] = (p_va, p_te)
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0, y_max=1).fit(p_va, va.breach)
    out["Proposed: target-encoded GB + calibration"] = (iso.predict(p_va), iso.predict(p_te))
    return out, model


def ablation(tr, te) -> dict:
    """Test probabilities of the uncalibrated proposed model with one feature group removed."""
    out = {}
    for g, drop in GROUPS.items():
        cats, nums = [c for c in CAT_COLS if c not in drop], [c for c in NUM_COLS if c not in drop]
        out[f"without {g}"] = proposed(cats, nums).fit(tr[cats + nums], tr.breach).predict_proba(te[cats + nums])[:, 1]
    return out
