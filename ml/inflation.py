"""Resistance to duplicate inflation: how far can repeat submissions push one complaint up the queue?

SEMI-SYNTHETIC: base risk scores are real model outputs; the attack is simulated.
Score = 85 x risk + 15 x recurrence(n), the recurrence weight used in CivicAI.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ml.common import SEED

RULES = {
    "Raw count (uncapped, 0.25 per copy)": lambda copies, people: 0.3 + 0.25 * copies,
    "Capped count (CivicAI before)": lambda copies, people: np.minimum(1.0, 0.3 + 0.25 * copies),
    "Distinct reporters, saturating (CivicAI now)": lambda copies, people: 1 - 0.7 * np.exp(-0.45 * np.maximum(people, 0)),
}


def run(p: np.ndarray, copies=(1, 3, 10), n_targets: int = 500) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    p = np.asarray(p, float)
    low = np.flatnonzero(p <= np.median(p))
    targets = rng.choice(low, min(n_targets, len(low)), replace=False)
    rows = []
    for name, rule in RULES.items():
        queue = np.sort(85 * p + 15 * rule(0, 0))
        pos = lambda s: 100 * np.searchsorted(queue, s, "right") / len(queue)
        for k in copies:
            for attack, people in (("one person, repeat copies", 0), ("different accounts", k)):
                gain = pos(85 * p[targets] + 15 * rule(k, people)) - pos(85 * p[targets] + 15 * rule(0, 0))
                rows.append({"rule": name, "attack": attack, "copies": k, "mean_percentile_gain": float(np.mean(gain))})
    return pd.DataFrame(rows)
