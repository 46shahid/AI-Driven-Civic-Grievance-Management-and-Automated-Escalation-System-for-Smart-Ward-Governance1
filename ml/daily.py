"""Daily review list: if staff check the k riskiest new complaints each day, how many are real breaches?

    python -m ml.daily --features results/queens/features_<hash>.pkl --out results/queens

Same leakage-controlled split and models as ml.run_research. The historical-rate lookup gives many complaints
the same score, so the expected result over random tie order is computed exactly and not left to sort order.
The proposed model is ranked by its score before calibration, which has the same order with fewer ties.
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from ml import breach
from ml.checks import lookup_rate
from ml.common import SEED, make_models
from ml.paths import project_path
from ml.run_all import md_table
from ml.sla_model import CAT_COLS, NUM_COLS

BUDGETS = (5, 10, 20, 50, 100)
LOOKUP, PROPOSED = "Historical-rate lookup", "Proposed model"


def expected_hits(score, y, k: int) -> float:
    """Expected breaches among the k highest scores when ties are broken at random."""
    score, y = np.asarray(score), np.asarray(y)
    if len(y) <= k:
        return float(y.sum())
    cut = np.partition(score, -k)[-k]
    above, tie = score > cut, score == cut
    return float(y[above].sum() + (k - above.sum()) * y[tie].mean())


def evaluate(te: pd.DataFrame, ranks: dict, budgets=BUDGETS, n_boot: int = 2000) -> pd.DataFrame:
    y = te.breach.to_numpy(); days = list(te.groupby(te.created_date.dt.floor("D")).indices.values())
    rng = np.random.default_rng(SEED); pick = rng.integers(0, len(days), (n_boot, len(days)))
    ranks = {**ranks, "Random order": np.zeros(len(y))}
    rows = []
    for k in budgets:
        n = np.array([min(k, len(i)) for i in days])
        hits = {name: np.array([expected_hits(s[i], y[i], k) for i in days]) for name, s in ranks.items()}
        for name, h in hits.items():
            d = (h - hits[LOOKUP])[pick].sum(1) / n[pick].sum(1)
            rows.append({"reviews_per_day": k, "ranking": name, "precision": h.sum() / n.sum(), "breaches_caught_per_day": h.mean(),
                         "share_of_all_breaches": h.sum() / y.sum(), "precision_minus_lookup": (h.sum() - hits[LOOKUP].sum()) / n.sum(),
                         "ci_low": np.percentile(d, 2.5), "ci_high": np.percentile(d, 97.5)})
    out = pd.DataFrame(rows); out["test_days"] = len(days)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--features", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(argv); a.features, out = project_path(a.features), project_path(a.out)
    tr, _, te, _ = breach.matured_split(pd.read_pickle(a.features))
    cols = CAT_COLS + NUM_COLS
    fit = lambda m: m.fit(tr[cols], tr.breach).predict_proba(te[cols])[:, 1]
    ranks = {LOOKUP: lookup_rate(tr, te), "Gradient boosting": fit(make_models(CAT_COLS, NUM_COLS)["Gradient boosting"]), PROPOSED: fit(breach.proposed())}
    t = evaluate(te, ranks); t.to_csv(out / "daily_review.csv", index=False)
    (out / "DAILY_REVIEW.md").write_text(f"""# Daily review list (real data)

Each test day, staff check the k complaints ranked riskiest at submission. `precision` is the share that really ran late.
`precision_minus_lookup` has a 95% bootstrap interval over days. Ties are averaged exactly. Overall late rate {te.breach.mean():.3f}.

{md_table(t)}
""")
    top = te.assign(s=ranks[LOOKUP]).sort_values("s", ascending=False).groupby(te.created_date.dt.floor("D")).head(10)
    print(out, "\n", t.to_string(index=False), "\nlookup top-10 types:\n", top.groupby(["complaint_type", "descriptor"], observed=True).breach.agg(["size", "mean"]).sort_values("size", ascending=False).head(5))


if __name__ == "__main__":
    main()
