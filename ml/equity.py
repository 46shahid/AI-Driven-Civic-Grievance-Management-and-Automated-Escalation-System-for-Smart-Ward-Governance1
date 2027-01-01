"""Fairness evaluation and equity-constrained alerting.

Groups are poverty tertiles of NYC community districts (area-level, public aggregates in
ml/reference). They describe places, never individual reporters, and poverty is used only
to audit and to set alert thresholds; it is not an input of the prediction model.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ml.calibration import ece
from ml.common import SEED

REF = Path(__file__).parent / "reference" / "nyc_community_districts.csv"
BORO = {"MANHATTAN": 1, "BRONX": 2, "BROOKLYN": 3, "QUEENS": 4, "STATEN ISLAND": 5}
TERTILES = ["lower poverty", "middle", "higher poverty"]


def districts() -> pd.DataFrame:
    return pd.read_csv(REF)


def board_code(s: pd.Series) -> pd.Series:
    """'01 BROOKLYN' -> 301; unspecified boards and park districts -> NaN."""
    m = s.str.extract(r"^(\d{1,2})\s+(.+)$")
    return pd.to_numeric(m[1].map(BORO)) * 100 + pd.to_numeric(m[0])


def add_groups(feat: pd.DataFrame) -> pd.DataFrame:
    """Attach poverty tertile (cut over the districts present in the data). Call before categories are capped."""
    d = districts().set_index("borocd")
    feat = feat.copy()
    feat["borocd"] = board_code(feat.community_board)
    present = d.loc[d.index.intersection(feat.borocd.dropna().unique())]
    tert = pd.qcut(present.poverty_rate.rank(method="first"), 3, labels=TERTILES).astype(str)
    feat["equity_group"] = feat.borocd.map(tert)
    return feat


def group_table(y, p, flag, g) -> pd.DataFrame:
    y, p, flag, g = map(np.asarray, (y, p, flag, g))
    rows = []
    for name in TERTILES:
        i = g == name
        if not i.any():
            continue
        yi, fi = y[i], flag[i]
        rows.append({"group": name, "n": int(i.sum()), "breach_rate": yi.mean(), "alert_rate": fi.mean(),
                     "recall": fi[yi == 1].mean() if (yi == 1).any() else np.nan,
                     "false_positive_rate": fi[yi == 0].mean() if (yi == 0).any() else np.nan,
                     "precision": yi[fi].mean() if fi.any() else np.nan, "ece": ece(yi, p[i])})
    return pd.DataFrame(rows)


def global_threshold(p_va, budget: float) -> dict:
    return {t: float(np.quantile(p_va, 1 - budget)) for t in TERTILES}


def equal_recall_thresholds(y_va, p_va, g_va, budget: float) -> dict:
    """Per-group thresholds giving every group the same validation recall, within one total alert budget."""
    y_va, p_va, g_va = map(np.asarray, (y_va, p_va, g_va))
    def at(r):
        return {t: float(np.quantile(p_va[(g_va == t) & (y_va == 1)], 1 - r)) for t in TERTILES if ((g_va == t) & (y_va == 1)).any()}
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = (lo + hi) / 2
        share = apply(p_va, g_va, at(mid)).mean()
        lo, hi = (mid, hi) if share < budget else (lo, mid)
    return at(lo)


def apply(p, g, thr: dict) -> np.ndarray:
    return np.asarray(p) >= pd.Series(np.asarray(g)).map(thr).fillna(np.inf).to_numpy()


def recall_gap(y, flag, g) -> float:
    r = [flag[(g == t) & (y == 1)].mean() for t in TERTILES if ((g == t) & (y == 1)).any()]
    return float(max(r) - min(r))


def compare(y, g, flags: dict, n_boot: int = 1000) -> pd.DataFrame:
    """Overall precision/recall and recall gap of each alert policy, with 95% bootstrap CIs."""
    y, g = np.asarray(y), np.asarray(g)
    code = pd.Categorical(g, TERTILES).codes
    rng = np.random.default_rng(SEED)
    idx = [rng.integers(0, len(y), len(y)) for _ in range(n_boot)]
    rows, boots = [], {}
    for name, f in flags.items():
        def gap(i):
            pos = i[y[i] == 1]
            n = np.bincount(code[pos], minlength=3); k = np.bincount(code[pos], weights=f[pos], minlength=3)
            r = k[n > 0] / n[n > 0]
            return r.max() - r.min()
        boots[name] = np.array([gap(i) for i in idx])
        lo, hi = np.percentile(boots[name], [2.5, 97.5])
        rows.append({"policy": name, "alert_rate": f.mean(), "recall": f[y == 1].mean(), "precision": y[f].mean(),
                     "recall_gap": recall_gap(y, f, g), "gap_ci_low": lo, "gap_ci_high": hi})
    out = pd.DataFrame(rows)
    a, b = list(flags)[:2]
    out.attrs["gap_change"] = (out.recall_gap[1] - out.recall_gap[0], *np.percentile(boots[b] - boots[a], [2.5, 97.5]))
    return out
