"""Extra analyses for the paper (run after ml.run_all; reads results/features.pkl).

    python -m ml.extra --out results

1. Duplicate gain with a confidence interval: F1(learned) - F1(GPS rule) within DEP,
   95% paired bootstrap CI (1,000 resamples), thresholds fixed as chosen on validation.
2. Alerts per day: each test day, a department head reviews the k highest-risk new
   complaints (k = 5, 10, 20, 50). Breaches caught per day and precision, for the
   gradient-boosting model, the historical-rate lookup and random choice.
"""
from __future__ import annotations

import argparse
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score

from ml import duplicates, sla_model
from ml.checks import lookup_rate
from ml.common import SEED, best_f1_threshold, cap_categories, make_models, time_split
from ml.run_all import md_table

BUDGETS = (5, 10, 20, 50, 100)


def duplicate_gain_ci(feat, n_boot=1000):
    tr, va, te = (x[x.agency == "DEP"].copy() for x in time_split(feat))
    cats = duplicates.CAT_COLS
    cap_categories(tr, [tr, va, te], cats)
    cols = cats + duplicates.NUM_COLS
    gb = make_models(cats, duplicates.NUM_COLS)["Gradient boosting"].fit(tr[cols], tr.is_duplicate)
    thr = best_f1_threshold(va.is_duplicate, gb.predict_proba(va[cols])[:, 1])
    y = te.is_duplicate.to_numpy()
    learned = (gb.predict_proba(te[cols])[:, 1] >= thr).astype(int)
    rule = duplicates.rules(te)["Rule: GPS (100 m, 30 days)"].to_numpy().astype(int)
    rng = np.random.default_rng(SEED)
    diffs = []
    for _ in range(n_boot):
        i = rng.integers(0, len(y), len(y))
        diffs.append(f1_score(y[i], learned[i], zero_division=0) - f1_score(y[i], rule[i], zero_division=0))
    lo, hi = np.percentile(diffs, [2.5, 97.5])
    return pd.DataFrame([{"comparison": "F1(GB full) - F1(GPS rule), DEP test", "f1_learned": f1_score(y, learned),
                          "f1_rule": f1_score(y, rule), "diff": f1_score(y, learned) - f1_score(y, rule),
                          "ci_low": lo, "ci_high": hi, "n": len(y)}])


def alerts_per_day(feat, budgets=BUDGETS, n_random=200):
    sla = sla_model.run(feat)
    te = sla["test"].copy()
    data_end = feat.created_date.max()
    tr, _, _ = time_split(feat)
    target, overall = sla_model.sla_targets(tr)
    tr = sla_model.label_breaches(tr, target, overall, data_end).copy()
    cap_categories(tr, [tr], sla_model.CAT_COLS)
    te["p_lookup"] = lookup_rate(tr, te.assign(**{c: te[c] for c in ("complaint_type", "descriptor")}))
    te["day"] = te.created_date.dt.floor("D")
    rng = np.random.default_rng(SEED)
    rows = []
    days = te.day.nunique()
    total_breaches = int(te.breach.sum())
    for k in budgets:
        for name, col in (("Gradient boosting", "p_Gradient boosting"), ("Historical-rate lookup", "p_lookup")):
            top = te.sort_values(col, ascending=False).groupby("day", sort=False).head(k)
            rows.append({"reviews_per_day": k, "ranking": name, "reviewed": len(top),
                         "breaches_caught_per_day": top.breach.sum() / days,
                         "precision": top.breach.mean(),
                         "share_of_all_breaches": top.breach.sum() / total_breaches})
        caught, n = [], []
        for _ in range(n_random):
            pick = te.groupby("day", sort=False).sample(frac=1, random_state=int(rng.integers(1e9))).groupby("day", sort=False).head(k)
            caught.append(pick.breach.sum()); n.append(len(pick))
        rows.append({"reviews_per_day": k, "ranking": "Random", "reviewed": int(np.mean(n)),
                     "breaches_caught_per_day": np.mean(caught) / days, "precision": np.sum(caught) / np.sum(n),
                     "share_of_all_breaches": np.mean(caught) / total_breaches})
    out = pd.DataFrame(rows)
    out["test_days"], out["breaches_per_day"] = days, total_breaches / days
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results")
    args = ap.parse_args(argv)
    out = Path(args.out)
    feat = pickle.load(open(out / "features.pkl", "rb"))
    dup = duplicate_gain_ci(feat)
    budget = alerts_per_day(feat)
    dup.to_csv(out / "extra_duplicate_gain_ci.csv", index=False)
    budget.to_csv(out / "extra_alerts_per_day.csv", index=False)
    (out / "EXTRA.md").write_text(f"""# Extra analyses

## Duplicate gain within DEP (95% paired bootstrap CI)

{md_table(dup)}

## Alerts per day (each day, review the k highest-ranked new complaints)

{md_table(budget)}
""")
    print((out / "EXTRA.md").read_text())


if __name__ == "__main__":
    main()
