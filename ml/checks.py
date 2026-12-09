"""Robustness checks a reviewer will ask for.

Run after ml.run_all (it reads results/features.pkl):
    python -m ml.checks --out results

A. SLA breach: does the model beat a historical-rate lookup by complaint type and
   descriptor, and do the operational features (backlog, nearby open complaints)
   add to type, descriptor and time alone? Paired bootstrap CIs for AUC differences.
B. Duplicates: everything again inside DEP only (the agency that marks duplicates),
   plus a model that sees only location and timing features.
"""
from __future__ import annotations

import argparse
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

from ml import duplicates, sla_model
from ml.common import SEED, best_f1_threshold, cap_categories, make_models, scores, time_split
from ml.run_all import md_table

TIME_COLS = ["sla_hours", "hour", "dow", "month", "is_weekend", "is_night"]
SPATIOTEMPORAL = ["nn_dist_m", "nn_hours", "nn_same_desc", "nn_same_addr", "open_100", "open_250", "open_500",
                  "recent_type_cell_7d"]


def paired_auc_diff(y, p_a, p_b, n_boot=1000, seed=SEED):
    """AUC(a) - AUC(b) with a 95% paired bootstrap CI."""
    rng = np.random.default_rng(seed)
    y, p_a, p_b = map(np.asarray, (y, p_a, p_b))
    d = []
    for _ in range(n_boot):
        i = rng.integers(0, len(y), len(y))
        if len(np.unique(y[i])) < 2:
            continue
        d.append(roc_auc_score(y[i], p_a[i]) - roc_auc_score(y[i], p_b[i]))
    return roc_auc_score(y, p_a) - roc_auc_score(y, p_b), *np.percentile(d, [2.5, 97.5])


def lookup_rate(train, test, keys=("complaint_type", "descriptor"), m=20):
    """Historical breach rate by type and descriptor, shrunk towards the type rate."""
    prior = train.breach.mean()
    t = train.groupby(keys[0]).breach.agg(["sum", "count"])
    type_rate = (t["sum"] + m * prior) / (t["count"] + m)
    d = train.groupby(list(keys)).breach.agg(["sum", "count"]).reset_index()
    d["base"] = d[keys[0]].map(type_rate).fillna(prior)
    d["rate"] = (d["sum"] + m * d["base"]) / (d["count"] + m)
    out = test[list(keys)].merge(d[list(keys) + ["rate"]], on=list(keys), how="left")["rate"].to_numpy()
    fallback = test[keys[0]].map(type_rate).fillna(prior).to_numpy()
    return np.where(np.isnan(out), fallback, out)


def check_sla(feat):
    data_end = feat.created_date.max()
    tr, va, te = time_split(feat)
    target, overall = sla_model.sla_targets(tr)
    tr, va, te = (sla_model.label_breaches(x, target, overall, data_end).copy() for x in (tr, va, te))
    cap_categories(tr, [tr, va, te], sla_model.CAT_COLS)
    y = te.breach.to_numpy()
    preds = {"Historical rate lookup (type + descriptor)": lookup_rate(tr, te)}
    variants = {
        "GB: type, descriptor, place, time only": (sla_model.CAT_COLS, TIME_COLS),
        "GB: full (+ backlog and nearby open complaints)": (sla_model.CAT_COLS, sla_model.NUM_COLS),
    }
    for name, (cats, nums) in variants.items():
        gb = make_models(cats, nums)["Gradient boosting"]
        gb.fit(tr[cats + nums], tr.breach)
        preds[name] = gb.predict_proba(te[cats + nums])[:, 1]
    rows = [{"model": k, "roc_auc": roc_auc_score(y, p), "pr_auc": average_precision_score(y, p)} for k, p in preds.items()]
    full = preds["GB: full (+ backlog and nearby open complaints)"]
    diffs = []
    for k in list(preds)[:-1]:
        d, lo, hi = paired_auc_diff(y, full, preds[k])
        diffs.append({"comparison": f"Full GB minus {k}", "auc_diff": d, "ci_low": lo, "ci_high": hi})
    by_agency = pd.DataFrame([{"agency": a, "n": int((te.agency == a).sum()), "breach_rate": float(y[te.agency.to_numpy() == a].mean()),
                               "roc_auc_full_gb": roc_auc_score(y[te.agency.to_numpy() == a], full[te.agency.to_numpy() == a])}
                              for a in sorted(te.agency.unique()) if len(np.unique(y[te.agency.to_numpy() == a])) == 2])
    return pd.DataFrame(rows), pd.DataFrame(diffs), by_agency


def check_duplicates_dep(feat):
    tr, va, te = (x[x.agency == "DEP"].copy() for x in time_split(feat))
    cats = duplicates.CAT_COLS
    cap_categories(tr, [tr, va, te], cats)
    y = te.is_duplicate.to_numpy()
    rows = []
    for name, pred in duplicates.rules(te).items():
        s = scores(y, pred.to_numpy().astype(float), 0.5)
        rows.append({"model": name, **{k: s[k] for k in ("precision", "recall", "f1")}, "roc_auc": np.nan, "pr_auc": np.nan})
    for name, (c, n) in {"GB: location and timing only": ([], SPATIOTEMPORAL),
                         "GB: full": (cats, duplicates.NUM_COLS)}.items():
        gb = make_models(c or ["agency"], n)["Gradient boosting"]
        cols = (c or ["agency"]) + n
        gb.fit(tr[cols], tr.is_duplicate)
        thr = best_f1_threshold(va.is_duplicate, gb.predict_proba(va[cols])[:, 1])
        p = gb.predict_proba(te[cols])[:, 1]
        s = scores(y, p, thr)
        rows.append({"model": name, **{k: s[k] for k in ("precision", "recall", "f1", "roc_auc", "pr_auc")}})
    out = pd.DataFrame(rows)
    out["n_test"], out["base_rate"] = len(te), float(y.mean())
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results")
    args = ap.parse_args(argv)
    out = Path(args.out)
    feat = pickle.load(open(out / "features.pkl", "rb"))
    sla_tab, sla_diff, sla_agency = check_sla(feat)
    dup_dep = check_duplicates_dep(feat)
    sla_tab.to_csv(out / "check_sla_baselines.csv", index=False)
    sla_diff.to_csv(out / "check_sla_auc_differences.csv", index=False)
    sla_agency.to_csv(out / "check_sla_by_agency.csv", index=False)
    dup_dep.to_csv(out / "check_duplicates_dep.csv", index=False)
    (out / "CHECKS.md").write_text(f"""# Robustness checks

## A. SLA breach: stronger baseline and ablation (test period)

{md_table(sla_tab)}

Paired bootstrap (1,000 resamples) of ROC-AUC differences:

{md_table(sla_diff)}

Full model by agency:

{md_table(sla_agency)}

## B. Duplicate detection inside DEP only

{md_table(dup_dep)}
""")
    print((out / "CHECKS.md").read_text())


if __name__ == "__main__":
    main()
