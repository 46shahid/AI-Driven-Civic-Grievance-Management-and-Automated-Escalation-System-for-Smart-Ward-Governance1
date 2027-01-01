"""Silent-district detection: unexpected drops in reporting.

There is no ground truth for "residents stopped reporting", so detection is measured on
SEMI-SYNTHETIC data: real weekly counts with artificial drops injected. The descriptive
reporting-rate table uses real data only.

Expected count for district d in week w = mean of its previous 8 weeks x the change of all other
districts over the same weeks. The alarm is a negative-binomial lower tail, with dispersion
estimated per district from training weeks. Baselines: no adjustment for the citywide change; and
a fixed "40% below the 8-week mean" rule.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import nbinom, poisson, spearmanr

from ml.common import SEED
from ml.equity import add_groups, districts

WINDOW = 8


def weekly(feat: pd.DataFrame) -> pd.DataFrame:
    d = feat[feat.borocd.isin(districts().borocd)]
    w = d.groupby([pd.Grouper(key="created_date", freq="W-MON", label="left", closed="left"), "borocd"]).size().unstack(fill_value=0)
    return w.iloc[1:-1]  # drop partial first and last weeks


def expected(own: np.ndarray, rest: np.ndarray, t: int, adjust: bool = True) -> float:
    base = own[t - WINDOW:t].mean()
    return base * (rest[t] / max(rest[t - WINDOW:t].mean(), 1e-9)) if adjust else base


def tail(x: float, mu: float, alpha: float) -> float:
    """P(count <= x) for mean mu and variance mu + alpha mu^2."""
    mu = max(mu, 0.1)
    return float(poisson.cdf(x, mu) if alpha <= 1e-9 else nbinom.cdf(x, 1 / alpha, 1 / (1 + alpha * mu)))


def dispersion(own, rest, weeks, adjust) -> float:
    mu = np.array([expected(own, rest, t, adjust) for t in weeks]); x = own[weeks]
    return float(max(np.mean(((x - mu) ** 2 - mu) / np.maximum(mu, 1) ** 2), 0))


def evaluate(w: pd.DataFrame, drops=(0.3, 0.5, 0.7), fpr=0.05, with_detail=False):
    """Each method's cutoff is set on training weeks to the same false-alarm rate, then tested on later weeks.

    with_detail also returns district x week arrays, for intervals and breakdowns."""
    X = w.to_numpy(float); T, D = X.shape
    split = int(T * 0.6)
    rng = np.random.default_rng(SEED)
    train, test = np.arange(WINDOW, split), np.arange(split, T)
    rest = X.sum(1, keepdims=True) - X
    methods = {"Proposed: NB tail, citywide-adjusted": True, "NB tail, own history only": False}
    def stat(name, x, d, t, own):
        if name == "Rule: share of 8-week mean":
            return x / max(own[t - WINDOW:t].mean(), 1e-9)
        adj = methods[name]
        return tail(x, expected(own, rest[:, d], t, adj), alpha[name][d])
    alpha = {n: [dispersion(X[:, d], rest[:, d], train, a) for d in range(D)] for n, a in methods.items()}
    rows, detail = [], {"test_weeks": test, "false_alarm": {}, "detected": {}}
    for name in [*methods, "Rule: share of 8-week mean"]:
        cut = np.quantile([stat(name, X[t, d], d, t, X[:, d]) for d in range(D) for t in train], fpr)
        false = np.array([stat(name, X[t, d], d, t, X[:, d]) <= cut for d in range(D) for t in test]).reshape(D, len(test))
        row = {"method": name, "false_alarm_rate_test": false.mean()}
        detail["false_alarm"][name] = false
        for q in drops:
            hit = np.array([stat(name, rng.binomial(int(X[t, d]), 1 - q), d, t, X[:, d]) <= cut for d in range(D) for t in test for _ in range(10)])
            detail["detected"][name, q] = hit.reshape(D, len(test), 10).mean(2)
            row[f"detected_at_{int(q*100)}pct_drop"] = np.mean(hit)
        rows.append(row)
    out = pd.DataFrame(rows)
    out["district_weeks_tested"] = D * len(test)
    return (out, detail) if with_detail else out


def reporting_rates(feat: pd.DataFrame):
    """Real data: yearly reports per 1,000 residents by district, with its rank correlation with poverty."""
    d = districts().set_index("borocd")
    n = feat[feat.borocd.isin(d.index)].groupby("borocd").size().rename("reports")
    t = d.join(n, how="inner")
    t["reports_per_1000"] = 1000 * t.reports / t.pop_acs
    r = spearmanr(t.poverty_rate, t.reports_per_1000)
    return t.reset_index()[["borocd", "cd_short_title", "pop_acs", "poverty_rate", "reports", "reports_per_1000"]], (float(r.statistic), float(r.pvalue), len(t))
