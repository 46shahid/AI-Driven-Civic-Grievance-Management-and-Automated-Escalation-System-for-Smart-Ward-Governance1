# Research pipeline (paper experiments)

> **Two pipelines.** `ml.run_research` is the current one: leakage-controlled, with calibration, fairness, silent-district and
> recurrence experiments. See [EXPERIMENTAL_DESIGN.md](../EXPERIMENTAL_DESIGN.md). `ml.run_all`, described below, is the original
> two-experiment pipeline, kept for comparison and for the duplicate experiment.

Two experiments on real NYC 311 complaints:

1. **Predictive escalation.** At the moment a complaint is created, predict whether it will
   miss its SLA target, and escalate early when the risk is high. Compared with majority-class
   and logistic-regression baselines, then replayed against deadline-based escalation.
2. **Duplicate detection.** Predict whether a new complaint duplicates an open earlier one, using
   the agencies' own "closed as duplicate" labels. Compared with fixed GPS, GPS + descriptor and
   same-address rules (the kind of rule CivicAI uses today).

All features use only information available at creation time, and models are trained on earlier
months and tested on later months (no look-ahead).

## Run it

```bash
pip install -r backend/requirements.txt -r requirements-ml.txt
python -m ml.download_nyc311                       # Brooklyn, 2025, DOT + DSNY + DEP -> data/nyc311.csv.gz
python -m ml.run_all --data data/nyc311.csv.gz --out results
```

Open `results/REPORT.md` for the tables and figures. Other slices:
`python -m ml.download_nyc311 --borough QUEENS --start 2024-01-01 --end 2024-12-31`.

## Files

| File | What it does |
| --- | --- |
| `download_nyc311.py` | Downloads a filtered slice from NYC Open Data (standard library only) |
| `nyc311.py` | Loads and cleans the CSV; adds `is_duplicate` and `resolution_hours` |
| `features.py` | Creation-time features: backlog, recent volume, nearby open complaints |
| `sla_model.py` | Experiment 1: SLA targets, breach labels, models, metrics, importance |
| `escalation.py` | Replay of predictive vs deadline-based escalation over thresholds |
| `duplicates.py` | Experiment 2: rules vs learned models |
| `run_all.py` | Runs everything; writes CSVs, figures and `REPORT.md` |
| `daily.py` | Daily review list: model against a simple lookup (E11) |
| `bengaluru.py` | Silent-ward method on 198 Bengaluru wards (E10) |
| `small_wards.py` | Alert for small wards: protocol, selection on 2024, test on 2025 (E12) |
| `synthetic.py` | Fake 311-style data for tests only; never report results from it |

## Definitions (state these in the paper)

- **SLA target** for a complaint type = 75th percentile of its resolution time in the training period
  (between 6 hours and 30 days). **Breach** = resolved later than the target, or still open past it.
- **Duplicate** = the agency's resolution description says it was closed as a duplicate (weak label).
- **Split** = first 60% of complaints by creation time train, next 15% validate, last 25% test.
