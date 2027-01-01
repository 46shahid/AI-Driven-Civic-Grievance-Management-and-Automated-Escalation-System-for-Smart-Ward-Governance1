"""Equity-aware predictive grievance management: run every experiment and write a report.

    python -m ml.run_research --data data/nyc311_queens.csv.gz --out results/queens
    python -m ml.run_research --synthetic --out results/synthetic      # pipeline check only

Real, semi-synthetic and synthetic results are labelled in the report and in summary.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import time

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import sklearn
from sklearn.metrics import confusion_matrix, roc_auc_score

from ml import breach, calibration, equity, explain, inflation, recurrence, silent, workload
from ml.common import SEED, best_f1_threshold, bootstrap_ci, scores
from ml.features import build_features
from ml.nyc311 import load
from ml.paths import project_path
from ml.run_all import BLUE, GREY, ORANGE, md_table, style
from ml.sla_model import CAT_COLS, NUM_COLS

PROPOSED = "Proposed: target-encoded GB + calibration"
BUDGET = 0.20  # share of complaints a team can review early


def figures(out, te, preds, gt_global, gt_equal, imp):
    fig, ax = plt.subplots(figsize=(4.4, 3.4))
    for name, c in ((PROPOSED, BLUE), ("Logistic regression", GREY)):
        r = calibration.reliability(te.breach, preds[name][1])
        ax.plot(r.mean_predicted, r.observed_rate, "-o", ms=4, color=c, label=name.split(":")[0])
    ax.plot([0, 1], [0, 1], ":", color="black", lw=0.8)
    ax.set(xlabel="Mean predicted breach risk", ylabel="Observed breach rate", title="Calibration on the test period", xlim=(0, 1), ylim=(0, 1))
    ax.legend(loc="upper left"); fig.savefig(out / "fig_calibration.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(4.8, 3.2))
    x = np.arange(len(gt_global))
    ax.bar(x - 0.2, 100 * gt_global.recall, 0.37, color=GREY, label="One threshold")
    ax.bar(x + 0.2, 100 * gt_equal.recall, 0.37, color=BLUE, label="Equal-recall thresholds")
    ax.set_xticks(x, gt_global.group); ax.set(ylabel="Breaches flagged early (%)", title=f"Recall by district group, {BUDGET:.0%} alert budget")
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.36), ncol=2); fig.savefig(out / "fig_fairness.png"); plt.close(fig)

    top = imp.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(4.6, 3.4))
    ax.barh(top.feature, top.mean_abs_shap, color=BLUE)
    ax.set(xlabel="Mean |SHAP value| (log-odds)", title="What moves predicted breach risk")
    fig.savefig(out / "fig_shap.png"); plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data"); ap.add_argument("--synthetic", action="store_true")
    ap.add_argument("--out", required=True); ap.add_argument("--boot", type=int, default=1000)
    a = ap.parse_args(argv)
    if bool(a.data) == a.synthetic:
        ap.error("give exactly one of --data or --synthetic")
    out = project_path(a.out); out.mkdir(parents=True, exist_ok=True); style(); t0 = time.time()
    log = lambda m: print(f"[{time.time()-t0:5.0f}s] {m}", flush=True)

    if a.synthetic:
        from ml.synthetic import make
        src = out / "synthetic_input.csv"; make(5000, seed=SEED).to_csv(src, index=False)
    else:
        src = project_path(a.data)
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    cache = out / f"features_{digest[:12]}.pkl"
    feat = pd.read_pickle(cache) if cache.exists() else build_features(load(str(src)))
    if not cache.exists():
        feat.to_pickle(cache)
    feat = equity.add_groups(feat); log(f"features for {len(feat):,} complaints")

    tr, va, te, cuts = breach.matured_split(feat)
    preds, model = breach.fit_predict(tr, va, te); log("models trained")
    y = te.breach.to_numpy(); rows, cms = [], []
    for name, (pv, pt) in preds.items():
        thr = best_f1_threshold(va.breach, pv) if name != "Majority class" else 0.5
        s = scores(y, pt, thr)
        lo, hi = (np.nan, np.nan) if name == "Majority class" else bootstrap_ci(y, pt, roc_auc_score, a.boot)
        rows.append({"model": name, "roc_auc": s["roc_auc"], "auc_ci_low": lo, "auc_ci_high": hi,
                     **{k: s[k] for k in ("pr_auc", "precision", "recall", "f1", "brier")}, "ece": calibration.ece(y, pt), "threshold": thr})
        tn, fp, fn, tp = confusion_matrix(y, pt >= thr, labels=[0, 1]).ravel()
        cms.append({"model": name, "true_negative": tn, "false_positive": fp, "false_negative": fn, "true_positive": tp})
    metrics, cm = pd.DataFrame(rows), pd.DataFrame(cms)

    full = preds["Target-encoded GB (uncalibrated)"][1]
    auc = roc_auc_score(y, full); rng = np.random.default_rng(SEED)
    boot = [rng.integers(0, len(y), len(y)) for _ in range(min(a.boot, 300))]
    abl = []
    for name, p in breach.ablation(tr, te).items():
        d = [roc_auc_score(y[i], p[i]) - roc_auc_score(y[i], full[i]) for i in boot]
        abl.append({"variant": name, "roc_auc": roc_auc_score(y, p), "change": roc_auc_score(y, p) - auc,
                    "ci_low": np.percentile(d, 2.5), "ci_high": np.percentile(d, 97.5)})
    abl = pd.DataFrame([{"variant": "all features", "roc_auc": auc, "change": 0.0, "ci_low": 0.0, "ci_high": 0.0}, *abl]); log("ablation done")

    hv, ht = va.equity_group.notna().to_numpy(), te.equity_group.notna().to_numpy()
    pv, pt = preds[PROPOSED]; pv, pt_g = pv[hv], pt[ht]
    yv, gv, yg, gg = va.breach[hv].to_numpy(), va.equity_group[hv].to_numpy(), y[ht], te.equity_group[ht].to_numpy()
    flags = {"One threshold for all": equity.apply(pt_g, gg, equity.global_threshold(pv, BUDGET)),
             "Equal-recall thresholds": equity.apply(pt_g, gg, equity.equal_recall_thresholds(yv, pv, gv, BUDGET))}
    fair = equity.compare(yg, gg, flags, a.boot); gt = {k: equity.group_table(yg, pt_g, f, gg) for k, f in flags.items()}
    log("fairness done")

    imp, add_err, _ = explain.shap_importance(model, te[CAT_COLS + NUM_COLS]); log("SHAP done")
    rec = recurrence.run(feat); log("recurrence done")
    sil = silent.evaluate(silent.weekly(feat)); rates, rho = silent.reporting_rates(feat); log("silent districts done")
    infl = inflation.run(pt); wl = workload.run(range(5) if a.synthetic else range(40)); log("simulations done")

    for n, t in {"breach_metrics": metrics, "confusion_matrices": cm, "ablation": abl, "fairness_policies": fair,
                 "fairness_groups_one_threshold": gt["One threshold for all"], "fairness_groups_equal_recall": gt["Equal-recall thresholds"],
                 "calibration_bins": calibration.reliability(y, pt), "shap_importance": imp, "recurrence_metrics": rec,
                 "silent_semi_synthetic": sil, "reporting_rates": rates, "inflation_semi_synthetic": infl, "workload_synthetic": wl}.items():
        t.to_csv(out / f"{n}.csv", index=False)
    figures(out, te, preds, *gt.values(), imp)
    gc = fair.attrs["gap_change"]
    json.dump({"synthetic_input": a.synthetic, "input": src.name, "sha256": digest, "rows": len(feat), "seed": SEED, "cutoffs": cuts,
               "n_train": len(tr), "n_validation": len(va), "n_test": len(te), "shap_max_additivity_error": add_err,
               "recall_gap_change": gc, "poverty_reporting_spearman": rho,
               "versions": {"python": platform.python_version(), "sklearn": sklearn.__version__, "pandas": pd.__version__, "numpy": np.__version__}},
              open(out / "summary.json", "w"), indent=2, default=float)
    banner = "> **SYNTHETIC INPUT. These numbers only show that the pipeline runs. Do not report them.**\n\n" if a.synthetic else ""
    (out / "REPORT.md").write_text(f"""# Equity-aware predictive grievance management: results

{banner}Input `{src.name}` (SHA-256 `{digest[:16]}…`): {len(feat):,} complaints, {feat.created_date.min():%Y-%m-%d} to {feat.created_date.max():%Y-%m-%d}.
Train {len(tr):,} / validation {len(va):,} / test {len(te):,}, split by time; every label was observable at its period's end.
Test breach rate {y.mean():.3f}. Seed {SEED}.

## 1. SLA-breach prediction (real data)

Thresholds maximise F1 on validation. `ece` = expected calibration error (10 equal-count bins).

{md_table(metrics)}

Confusion matrices at those thresholds:

{md_table(cm)}

![Calibration](fig_calibration.png)

### Ablation: change in ROC-AUC when a feature group is removed (uncalibrated model, 95% paired bootstrap CI)

{md_table(abl, '{:.4f}')}

## 2. Fairness across district poverty tertiles (real data)

Early alerts for {BUDGET:.0%} of complaints (budget fixed on validation). `recall_gap` = largest minus smallest group recall.

{md_table(fair)}

Change in recall gap with equal-recall thresholds: {gc[0]:+.3f} (95% CI {gc[1]:+.3f} to {gc[2]:+.3f}).

One threshold for all:

{md_table(gt['One threshold for all'])}

Equal-recall thresholds:

{md_table(gt['Equal-recall thresholds'])}

![Recall by group](fig_fairness.png)

## 3. Explainability (real data)

Exact TreeSHAP on 3,000 test complaints; largest additivity error {add_err:.1e} log-odds.

{md_table(imp.head(12))}

![SHAP](fig_shap.png)

## 4. Recurrence within 50 m and 30 days of closure (real data, proxy label)

{md_table(rec)}

## 5. Silent-district detection (SEMI-SYNTHETIC: artificial drops injected into real weekly counts)

{md_table(sil)}

Real data, descriptive only: rank correlation between district poverty and reports per 1,000 residents
= {rho[0]:+.2f} (p = {rho[1]:.2f}, {rho[2]} districts). This cannot separate fewer problems from less reporting.

## 6. Duplicate inflation (SEMI-SYNTHETIC attack on real risk scores)

Mean gain in queue percentile for a low-risk complaint.

{md_table(infl, '{:.1f}')}

## 7. Officer assignment (FULLY SYNTHETIC simulation)

{md_table(wl)}
""")
    log(f"written to {out}/REPORT.md")


if __name__ == "__main__":
    main()
