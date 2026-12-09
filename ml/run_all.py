"""Run both experiments and write tables, figures and REPORT.md.

    python -m ml.run_all --data data/nyc311.csv.gz --out results
"""
from __future__ import annotations

import argparse
import json
import pickle
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import precision_recall_curve, roc_curve

from ml import duplicates, escalation, sla_model
from ml.features import build_features
from ml.nyc311 import load

BLUE, GREY, ORANGE = "#1f5fa8", "#8c8c8c", "#d95f02"


def md_table(df: pd.DataFrame, floatfmt: str = "{:.3f}") -> str:
    def fmt(v):
        if isinstance(v, (float, np.floating)):
            return "" if np.isnan(v) else floatfmt.format(v)
        if isinstance(v, tuple):
            return "[" + ", ".join(floatfmt.format(x) for x in v) + "]"
        return str(v).replace("|", "\\|")
    head = "| " + " | ".join(str(c) for c in df.columns) + " |"
    sep = "| " + " | ".join("---" for _ in df.columns) + " |"
    body = ["| " + " | ".join(fmt(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join([head, sep, *body])


def style():
    plt.rcParams.update({"font.size": 10, "axes.titlesize": 10, "axes.labelsize": 10, "xtick.labelsize": 9,
                         "ytick.labelsize": 9, "legend.fontsize": 9, "legend.frameon": False,
                         "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300,
                         "savefig.bbox": "tight"})


def fig_sla_curves(test, out):
    # Methods:
    # 1. Test period = the last 25% of complaints by creation time; models trained on the first 60%.
    # 2. Each curve scores every test complaint by predicted probability of missing its SLA target.
    # 3. SLA target per complaint type = 75th percentile of training resolution time.
    fig, (a, b) = plt.subplots(1, 2, figsize=(6.5, 2.9))
    y = test.breach
    for name, col, c in (("Gradient boosting", "p_Gradient boosting", BLUE), ("Logistic regression", "p_Logistic regression", GREY)):
        fpr, tpr, _ = roc_curve(y, test[col]); a.plot(fpr, tpr, color=c, label=name)
        pr, rc, _ = precision_recall_curve(y, test[col]); b.plot(rc, pr, color=c, label=name)
    a.plot([0, 1], [0, 1], ls=":", color="black", lw=0.8)
    b.axhline(y.mean(), ls=":", color="black", lw=0.8)
    a.set(xlabel="False positive rate", ylabel="True positive rate", title="ROC")
    b.set(xlabel="Recall (breaches found)", ylabel="Precision", title="Precision-recall", ylim=(0, 1.02))
    a.legend(loc="lower right")
    fig.savefig(out / "fig_sla_curves.png"); plt.close(fig)


def fig_tradeoff(replays, out):
    # Methods:
    # 1. Replay of the test period: a complaint is escalated at creation when predicted breach risk >= threshold.
    # 2. y = share of actual breaches flagged at creation; x = non-breaching complaints escalated per 100 complaints.
    # 3. Each marker is one threshold (0.20 to 0.90 in steps of 0.05).
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    for name, r in replays.items():
        c = BLUE if name == "Gradient boosting" else GREY
        ax.plot(r.false_alarms_per_100, r.breaches_flagged_early_pct, "-o", ms=3, color=c, label=name)
    ax.set(xlabel="False alarms per 100 complaints", ylabel="Breaches flagged at creation (%)",
           title="Earlier escalation costs extra alarms", ylim=(0, 100))
    ax.legend(loc="lower right")
    fig.savefig(out / "fig_escalation_tradeoff.png"); plt.close(fig)


def fig_importance(imp, out):
    # Methods:
    # 1. Permutation importance of the gradient-boosting breach model on up to 20,000 test complaints.
    # 2. Bar = mean drop in ROC-AUC when one feature is shuffled (5 repeats); line = standard deviation.
    top = imp.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(4.6, 3.4))
    ax.barh(top.feature, top.auc_drop, xerr=top.sd, color=BLUE, error_kw={"lw": 0.8})
    ax.set(xlabel="Drop in ROC-AUC when shuffled", title="What drives breach risk")
    fig.savefig(out / "fig_sla_importance.png"); plt.close(fig)


def fig_dup_pr(dup, out):
    # Methods:
    # 1. Test period = last 25% of complaints by creation time; label = agency closed it as a duplicate.
    # 2. Curves: learned models ranked by predicted probability; markers: fixed rules (one operating point each).
    te = dup["test"]; y = te.is_duplicate
    fig, ax = plt.subplots(figsize=(4.6, 3.2))
    for name, c in (("Gradient boosting", BLUE), ("Logistic regression", GREY)):
        pr, rc, _ = precision_recall_curve(y, te[f"p_{name}"]); ax.plot(rc, pr, color=c, label=name)
    m = dup["metrics"].set_index("model")
    for (name, mk) in zip([k for k in m.index if k.startswith("Rule")], ("s", "^", "D")):
        ax.plot(m.loc[name, "recall"], m.loc[name, "precision"], mk, color=ORANGE, ms=6, label=name)
    ax.axhline(y.mean(), ls=":", color="black", lw=0.8)
    ax.set(xlabel="Recall (duplicates found)", ylabel="Precision", ylim=(0, 1.02), xlim=(0, 1.02),
           title="Learned vs rule-based duplicate detection")
    ax.legend(loc="upper right", fontsize=8)
    fig.savefig(out / "fig_duplicates_pr.png"); plt.close(fig)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", default="results")
    ap.add_argument("--nrows", type=int, default=None)
    args = ap.parse_args(argv)
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    style()
    t0 = time.time()

    df = load(args.data, nrows=args.nrows)
    print(f"Loaded {df.attrs['rows_kept']:,} of {df.attrs['rows_read']:,} rows ({time.time()-t0:.0f}s)")
    cache = out / "features.pkl"
    feat = build_features(df)
    print(f"Features built ({time.time()-t0:.0f}s)")
    with open(cache, "wb") as fh:
        pickle.dump(feat, fh)

    summary = {
        "rows": len(feat), "from": str(feat.created_date.min()), "to": str(feat.created_date.max()),
        "agencies": feat.agency.value_counts().to_dict(),
        "complaint_types": int(feat.complaint_type.nunique()),
        "duplicate_rate": float(feat.is_duplicate.mean()),
        "closed_share": float(feat.resolution_hours.notna().mean()),
        "median_resolution_hours": float(feat.resolution_hours.median()),
    }

    sla = sla_model.run(feat)
    print(f"Experiment 1 done ({time.time()-t0:.0f}s)")
    replays = {n: escalation.replay(sla["test"], f"p_{n}") for n in ("Gradient boosting", "Logistic regression")}
    dup = duplicates.run(feat)
    print(f"Experiment 2 done ({time.time()-t0:.0f}s)")

    sla["metrics"].to_csv(out / "sla_metrics.csv", index=False)
    sla["importance"].to_csv(out / "sla_importance.csv", index=False)
    sla["sla_targets"].to_csv(out / "sla_targets.csv", index=False)
    for n, r in replays.items():
        r.to_csv(out / f"escalation_replay_{n.split()[0].lower()}.csv", index=False)
    dup["metrics"].to_csv(out / "duplicate_metrics.csv", index=False)
    dup["by_agency"].to_csv(out / "duplicate_rate_by_agency.csv", index=False)
    with open(out / "sla_model.pkl", "wb") as fh:
        pickle.dump(sla["model"], fh)
    json.dump({"data": summary, "split": sla["split"]}, open(out / "summary.json", "w"), indent=2)

    fig_sla_curves(sla["test"], out); fig_tradeoff(replays, out); fig_importance(sla["importance"], out); fig_dup_pr(dup, out)

    cols = ["model", "roc_auc", "pr_auc", "precision", "recall", "f1", "brier", "threshold", "base_rate", "n"]
    gb = replays["Gradient boosting"]
    gb_thr = float(sla["metrics"].set_index("model").loc["Gradient boosting", "threshold"])
    pick = escalation.replay(sla["test"], "p_Gradient boosting", thresholds=[gb_thr])
    pick.to_csv(out / "escalation_at_chosen_threshold.csv", index=False)
    report = f"""# CivicAI research results

Data: `{args.data}`: {summary['rows']:,} complaints, {summary['from'][:10]} to {summary['to'][:10]},
{summary['complaint_types']} complaint types; agencies {summary['agencies']}.
Closed as duplicate: {100*summary['duplicate_rate']:.1f}%. Median resolution time: {summary['median_resolution_hours']:.1f} h.

Time-based split (train / validation / test, by creation date): {sla['split']}

## Experiment 1: SLA-breach prediction at creation time

SLA target per type = 75th percentile of training resolution time. Threshold chosen on validation (best F1).
ROC-AUC 95% CI (test, 1,000 bootstraps) is in `sla_metrics.csv`.

{md_table(sla['metrics'][cols])}

![ROC and precision-recall curves](fig_sla_curves.png)

### Predictive escalation replay (gradient boosting)

{md_table(gb, '{:.2f}')}

At the threshold chosen on the validation period ({pick.threshold.iloc[0]:.2f}, best F1),
{pick.breaches_flagged_early_pct.iloc[0]:.1f}% of test breaches are flagged at creation, a median of
{pick.median_hours_earlier.iloc[0]:.1f} hours before deadline-based escalation would fire; {pick.precision_pct.iloc[0]:.1f}% of
these early escalations are real breaches, at {pick.false_alarms_per_100.iloc[0]:.1f} false alarms per 100 complaints.

![Escalation trade-off](fig_escalation_tradeoff.png)

![Feature importance](fig_sla_importance.png)

## Experiment 2: duplicate detection

{md_table(dup['metrics'][cols])}

![Duplicate detection](fig_duplicates_pr.png)

Duplicate rate by agency (test period):

{md_table(dup['by_agency'])}
"""
    (out / "REPORT.md").write_text(report)
    print(f"Finished in {time.time()-t0:.0f}s. Results in {out}/ (open REPORT.md)")


if __name__ == "__main__":
    main()
