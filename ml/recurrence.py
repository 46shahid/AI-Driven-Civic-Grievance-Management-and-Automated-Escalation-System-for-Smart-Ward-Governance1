"""Recurrence: after a complaint is closed, is the same type reported again within 50 m in 30 days?

Prediction time is the closure, so the resolution time is a legitimate feature. Rows are
split by closing date with a 30-day embargo: a training label is complete before validation starts.
A repeat report is a proxy. It may be a failed repair, a new fault, or a more active reporter.
"""
from __future__ import annotations

from collections import defaultdict

import numpy as np
import pandas as pd

from ml.common import best_f1_threshold, cap_categories, make_models, scores
from ml.features import _ts, haversine_m

RADIUS_M, HORIZON_D, HISTORY_D = 50.0, 30, 180
CATS = ["complaint_type", "descriptor", "agency", "community_board", "location_type"]
NUMS = ["resolution_hours", "prior_same_180d", "days_since_prior", "hour", "dow", "month",
        "backlog_type", "recent_type_cell_7d", "latitude", "longitude"]


def build(feat: pd.DataFrame) -> pd.DataFrame:
    n = len(feat)
    lat, lon = feat.latitude.to_numpy(), feat.longitude.to_numpy()
    c, cl = _ts(feat.created_date), _ts(feat.closed_date)
    ty = feat.complaint_type.to_numpy()
    step_lat, step_lon = 0.0005, 0.00066  # slightly over 50 m
    gy, gx = np.floor(lat / step_lat).astype(int), np.floor(lon / step_lon).astype(int)
    cells = defaultdict(list)
    for i in range(n):
        cells[(ty[i], gy[i], gx[i])].append(i)
    cells = {k: np.asarray(v) for k, v in cells.items()}
    rec, prior, since = np.zeros(n, int), np.zeros(n, int), np.full(n, float(HISTORY_D))
    for i in np.flatnonzero(~np.isnan(cl)):
        near = [cells[k] for dy in (-1, 0, 1) for dx in (-1, 0, 1) if (k := (ty[i], gy[i] + dy, gx[i] + dx)) in cells]
        j = np.concatenate(near)
        j = j[(j != i) & (c[j] >= c[i] - 24 * HISTORY_D) & (c[j] <= cl[i] + 24 * HORIZON_D)]
        if not len(j):
            continue
        j = j[haversine_m(lat[i], lon[i], lat[j], lon[j]) <= RADIUS_M]
        past = j[c[j] < c[i]]
        prior[i] = len(past)
        if len(past):
            since[i] = (c[i] - c[past].max()) / 24
        rec[i] = int((c[j] > cl[i]).any())
    out = feat.assign(recurred=rec, prior_same_180d=prior, days_since_prior=since)
    return out[out.closed_date.notna() & (out.is_duplicate == 0)]


def run(feat: pd.DataFrame) -> pd.DataFrame:
    d = build(feat)
    end = feat.created_date.max() - pd.Timedelta(days=HORIZON_D)  # later reports are not in the extract
    d = d[d.closed_date <= end].sort_values("closed_date")
    a, b = d.closed_date.quantile([0.6, 0.75])
    gap = pd.Timedelta(days=HORIZON_D)
    tr, va, te = d[d.closed_date < a - gap].copy(), d[(d.closed_date >= a) & (d.closed_date < b - gap)].copy(), d[d.closed_date >= b].copy()
    cap_categories(tr, [tr, va, te], CATS)
    k = tr.groupby(["complaint_type", tr.prior_same_180d.clip(upper=5)]).recurred.agg(["sum", "count"])
    base = tr.recurred.mean()
    rate = ((k["sum"] + 20 * base) / (k["count"] + 20)).to_dict()
    lookup = lambda x: np.array([rate.get(z, base) for z in zip(x.complaint_type, x.prior_same_180d.clip(upper=5))])
    preds = {"Type + prior-count lookup": (lookup(va), lookup(te))}
    for name, m in make_models(CATS, NUMS).items():
        if name != "Majority class":
            m.fit(tr[CATS + NUMS], tr.recurred)
            preds[name] = tuple(m.predict_proba(x[CATS + NUMS])[:, 1] for x in (va, te))
    return pd.DataFrame([{"model": n, **scores(te.recurred, p[1], best_f1_threshold(va.recurred, p[0])), "n_train": len(tr)}
                         for n, p in preds.items()])
