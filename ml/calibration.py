"""Calibration measures for predicted probabilities."""
from __future__ import annotations

import numpy as np
import pandas as pd


def reliability(y, p, bins: int = 10) -> pd.DataFrame:
    """Observed rate against mean prediction in equal-count bins."""
    y, p = np.asarray(y, float), np.asarray(p, float)
    order = np.argsort(p, kind="mergesort")
    return pd.DataFrame([{"mean_predicted": p[i].mean(), "observed_rate": y[i].mean(), "n": len(i)}
                         for i in np.array_split(order, bins) if len(i)])


def ece(y, p, bins: int = 10) -> float:
    """Expected calibration error over equal-count bins."""
    r = reliability(y, p, bins)
    return float((r.n * (r.mean_predicted - r.observed_rate).abs()).sum() / r.n.sum())
