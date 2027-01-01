"""Every result of the breach and duplicate paper, with the errors of the first version corrected.

    python -m ml.paper --features results/queens/features_<hash>.pkl --out research_results/queens/paper

The features file is written by ml.run_research. Three things differ from ml.run_all, ml.checks and ml.extra as first used:
  1. Time windows are right (fixed in ml.features; they had been 1,000 times too long).
  2. Labels must have been known in time. Breach labels: ml.breach.matured_split. Duplicate labels: a training or validation
     complaint is used only if it was at least 14 days old when its period ended, and counts as a duplicate only if it had been
     closed as one by then. 99% of duplicates in the training period were closed within 14 days. Chosen before the test was run.
  3. The model "without workload" keeps latitude and longitude, so the comparison removes workload and nothing else.
Test labels use everything known at download. Ties in the daily lists are averaged exactly (ml.daily). Seed 42.
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance
from sklearn.metrics import f1_score, roc_auc_score

from ml import breach, daily, duplicates, escalation
from ml.checks import SPATIOTEMPORAL, TIME_COLS, lookup_rate, paired_auc_diff
from ml.common import SEED, best_f1_threshold, bootstrap_ci, cap_categories, make_models, scores
from ml.paths import project_path
from ml.sla_model import CAT_COLS, NUM_COLS

SETTLE = pd.Timedelta(days=14)
GB, LR, LOOKUP, PLAIN = "Gradient boosting", "Logistic regression", "Historical-rate lookup", "GB, no workload"
KEEP = ("roc_auc", "pr_auc", "precision", "recall", "f1", "threshold", "base_rate", "n")


def duplicate_split(feat: pd.DataFrame, agency: str | None = None):
    """Time split in which duplicate labels are those visible at the end of each period."""
    t = feat.created_date; cut_val, cut_test = t.quantile(0.60), t.quantile(0.75)
    d = feat if agency is None else feat[feat.agency == agency]

    def seen(part, until):
        part = part[part.created_date <= until - SETTLE].copy()
        part["is_duplicate"] = ((part.is_duplicate == 1) & (part.closed_date < until)).astype(int)
        return part

    tr = seen(d[d.created_date < cut_val], cut_val)
    va = seen(d[(d.created_date >= cut_val) & (d.created_date < cut_test)], cut_test)
    te = d[d.created_date >= cut_test].copy()
    cap_categories(tr, [tr, va, te], duplicates.CAT_COLS)
    return tr, va, te


def breach_results(feat: pd.DataFrame, n_boot: int):
    tr, va, te, cuts = breach.matured_split(feat); y = te.breach.to_numpy(); cols = CAT_COLS + NUM_COLS
    plain = CAT_COLS + TIME_COLS + ["latitude", "longitude"]
    models = make_models(CAT_COLS, NUM_COLS); models[PLAIN] = make_models(CAT_COLS, plain[len(CAT_COLS):])[GB]
    val, test, rows = {LOOKUP: lookup_rate(tr, va)}, {LOOKUP: lookup_rate(tr, te)}, []
    for name, m in models.items():
        c = plain if name == PLAIN else cols; m.fit(tr[c], tr.breach)
        val[name], test[name] = (m.predict_proba(d[c])[:, 1] for d in (va, te))
    for name, p in test.items():
        s = scores(y, p, 0.5 if name == "Majority class" else best_f1_threshold(va.breach, val[name]))
        ci = (np.nan, np.nan) if name == "Majority class" else bootstrap_ci(y, p, roc_auc_score, n_boot)
        rows.append({"model": name, **{k: s[k] for k in KEEP}, "auc_ci_low": ci[0], "auc_ci_high": ci[1]})
    metrics = pd.DataFrame(rows)
    gains = pd.DataFrame([{"comparison": f"{GB} minus {o}", **dict(zip(("auc_diff", "ci_low", "ci_high"), paired_auc_diff(y, test[GB], test[o], n_boot)))}
                          for o in (LOOKUP, LR, PLAIN)])
    agency = te.agency.to_numpy()
    by_agency = pd.DataFrame([{"agency": a, "n": int((agency == a).sum()), "breach_rate": y[agency == a].mean(),
                               "roc_auc": roc_auc_score(y[agency == a], test[GB][agency == a])} for a in np.unique(agency)])
    scored = te.assign(gb=test[GB], lr=test[LR]); chosen = metrics.set_index("model").threshold[GB]
    replay = {"gradient": escalation.replay(scored, "gb"), "logistic": escalation.replay(scored, "lr"), "chosen": escalation.replay(scored, "gb", [chosen])}
    ranks = {LOOKUP: test[LOOKUP], GB: test[GB]}
    sub = te.sample(min(len(te), 20_000), random_state=SEED)
    imp = permutation_importance(models[GB], sub[cols], sub.breach, scoring="roc_auc", n_repeats=5, random_state=SEED)
    importance = pd.DataFrame({"feature": cols, "auc_drop": imp.importances_mean}).sort_values("auc_drop", ascending=False)
    sizes = {"train": len(tr), "validation": len(va), "test": len(te), **cuts}
    return {"breach_metrics": metrics, "breach_gains": gains, "breach_by_agency": by_agency, "replay_gradient": replay["gradient"],
            "replay_logistic": replay["logistic"], "replay_chosen": replay["chosen"], "daily_review": daily.evaluate(te, ranks), "breach_importance": importance}, sizes


def duplicate_results(feat: pd.DataFrame, n_boot: int):
    out, sizes = {}, {}
    for scope, agency in (("all", None), ("dep", "DEP")):
        tr, va, te = duplicate_split(feat, agency); y = te.is_duplicate.to_numpy(); rows, flags = [], {}
        sizes[f"duplicates_{scope}"] = {"train": len(tr), "validation": len(va), "test": len(te), "train_rate": tr.is_duplicate.mean(), "test_rate": y.mean()}
        for name, pred in duplicates.rules(te).items():
            s = scores(y, pred.to_numpy(float), 0.5); flags[name] = pred.to_numpy(int)
            rows.append({"model": name, **{k: s[k] for k in KEEP}, "roc_auc": np.nan, "pr_auc": np.nan})
        plans = {"GB, full": (duplicates.CAT_COLS, duplicates.NUM_COLS)}
        if scope == "dep":
            plans = {"GB, place and time": (["agency"], SPATIOTEMPORAL), **plans}
        for name, (c, n) in plans.items():
            m = make_models(c, n)[GB].fit(tr[c + n], tr.is_duplicate)
            thr = best_f1_threshold(va.is_duplicate, m.predict_proba(va[c + n])[:, 1]); p = m.predict_proba(te[c + n])[:, 1]
            s = scores(y, p, thr); flags[name] = (p >= thr).astype(int); rows.append({"model": name, **{k: s[k] for k in KEEP}})
        out[f"duplicates_{scope}"] = pd.DataFrame(rows)
        if scope == "dep":
            a, b = flags["GB, full"], flags["Rule: GPS (100 m, 30 days)"]; rng = np.random.default_rng(SEED); d = []
            for _ in range(n_boot):
                i = rng.integers(0, len(y), len(y)); d.append(f1_score(y[i], a[i]) - f1_score(y[i], b[i]))
            lo, hi = np.percentile(d, [2.5, 97.5])
            out["duplicates_gain"] = pd.DataFrame([{"comparison": "GB, full minus GPS rule, F1, DEP", "diff": f1_score(y, a) - f1_score(y, b), "ci_low": lo, "ci_high": hi}])
        else:
            out["duplicate_rate_by_agency"] = te.groupby("agency").is_duplicate.agg(duplicate_rate="mean", n="size").reset_index()
    return out, sizes


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--features", required=True); ap.add_argument("--out", required=True); ap.add_argument("--boot", type=int, default=1000)
    a = ap.parse_args(argv); a.features, out = project_path(a.features), project_path(a.out); out.mkdir(parents=True, exist_ok=True)
    feat = pd.read_pickle(a.features)
    tables, sizes = breach_results(feat, a.boot); more, extra = duplicate_results(feat, a.boot)
    for name, t in {**tables, **more}.items():
        t.to_csv(out / f"{name}.csv", index=False)
    data = {"rows": len(feat), "types": int(feat.complaint_type.nunique()), "agencies": feat.agency.value_counts().to_dict(), "closed_share": float(feat.resolution_hours.notna().mean()),
            "median_resolution_hours": float(feat.resolution_hours.median()), "duplicate_share": float(feat.is_duplicate.mean())}
    (out / "summary.json").write_text(json.dumps({"data": data, **sizes, **extra, "seed": SEED, "bootstrap": a.boot}, indent=2, default=float))
    for name, t in {**tables, **more}.items():
        print(f"\n# {name}\n{t.round(4).to_string(index=False)}")


if __name__ == "__main__":
    main()
