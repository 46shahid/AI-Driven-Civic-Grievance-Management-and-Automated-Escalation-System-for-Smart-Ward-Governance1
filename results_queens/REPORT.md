# CivicAI research results

Data: `data/nyc311_queens.csv.gz`: 185,908 complaints, 2025-01-01 to 2025-12-31,
59 complaint types; agencies {'DSNY': 80774, 'DOT': 53749, 'DEP': 51385}.
Closed as duplicate: 5.4%. Median resolution time: 29.5 h.

Time-based split (train / validation / test, by creation date): {'train': ('2025-01-01 00:02:00', '2025-08-04 21:22:00', 105078), 'validation': ('2025-08-04 21:23:00', '2025-09-23 21:47:00', 26535), 'test': ('2025-09-23 21:53:23', '2025-12-31 23:51:04', 44126)}

## Experiment 1: SLA-breach prediction at creation time

SLA target per type = 75th percentile of training resolution time. Threshold chosen on validation (best F1).
ROC-AUC 95% CI (test, 1,000 bootstraps) is in `sla_metrics.csv`.

| model | roc_auc | pr_auc | precision | recall | f1 | brier | threshold | base_rate | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Majority class | 0.500 | 0.264 | 0.000 | 0.000 | 0.000 | 0.194 | 0.500 | 0.264 | 44126 |
| Logistic regression | 0.654 | 0.389 | 0.336 | 0.748 | 0.464 | 0.255 | 0.490 | 0.264 | 44126 |
| Gradient boosting | 0.703 | 0.455 | 0.374 | 0.706 | 0.489 | 0.184 | 0.260 | 0.264 | 44126 |

![ROC and precision-recall curves](fig_sla_curves.png)

### Predictive escalation replay (gradient boosting)

| threshold | breaches_flagged_early_pct | precision_pct | false_alarms_per_100 | escalations_per_day | median_hours_earlier | total_hours_earlier |
| --- | --- | --- | --- | --- | --- | --- |
| 0.20 | 79.41 | 35.13 | 38.69 | 265.65 | 69.72 | 1355206.89 |
| 0.25 | 72.15 | 37.07 | 32.32 | 228.73 | 69.72 | 1258856.39 |
| 0.30 | 64.87 | 39.14 | 26.62 | 194.77 | 69.72 | 1154775.09 |
| 0.35 | 57.63 | 41.31 | 21.61 | 163.96 | 69.72 | 1042255.41 |
| 0.40 | 50.39 | 43.26 | 17.44 | 136.88 | 69.72 | 922315.99 |
| 0.45 | 44.08 | 45.59 | 13.88 | 113.62 | 69.72 | 815288.90 |
| 0.50 | 37.66 | 47.84 | 10.83 | 92.51 | 69.72 | 705075.43 |
| 0.55 | 31.47 | 49.78 | 8.38 | 74.28 | 69.72 | 596753.89 |
| 0.60 | 25.30 | 52.27 | 6.10 | 56.88 | 69.72 | 482654.34 |
| 0.65 | 19.55 | 54.16 | 4.36 | 42.41 | 69.72 | 372514.19 |
| 0.70 | 14.45 | 56.07 | 2.99 | 30.28 | 69.72 | 272786.53 |
| 0.75 | 10.31 | 58.48 | 1.93 | 20.71 | 69.72 | 195700.20 |
| 0.80 | 6.78 | 61.91 | 1.10 | 12.88 | 93.50 | 130228.50 |
| 0.85 | 4.16 | 70.76 | 0.45 | 6.90 | 93.50 | 72289.84 |
| 0.90 | 2.48 | 84.01 | 0.12 | 3.47 | 93.50 | 34368.08 |

At the threshold chosen on the validation period (0.26, best F1),
70.6% of test breaches are flagged at creation, a median of
69.7 hours before deadline-based escalation would fire; 37.4% of
these early escalations are real breaches, at 31.1 false alarms per 100 complaints.

![Escalation trade-off](fig_escalation_tradeoff.png)

![Feature importance](fig_sla_importance.png)

## Experiment 2: duplicate detection

| model | roc_auc | pr_auc | precision | recall | f1 | brier | threshold | base_rate | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Rule: GPS (100 m, 30 days) |  |  | 0.149 | 0.745 | 0.248 | 0.224 | 0.500 | 0.050 | 46477 |
| Rule: GPS + same descriptor |  |  | 0.134 | 0.473 | 0.208 | 0.178 | 0.500 | 0.050 | 46477 |
| Rule: same address |  |  | 0.215 | 0.341 | 0.264 | 0.094 | 0.500 | 0.050 | 46477 |
| Logistic regression | 0.976 | 0.736 | 0.665 | 0.631 | 0.647 | 0.060 | 0.900 | 0.050 | 46477 |
| Gradient boosting | 0.977 | 0.758 | 0.738 | 0.616 | 0.671 | 0.022 | 0.340 | 0.050 | 46477 |

![Duplicate detection](fig_duplicates_pr.png)

Duplicate rate by agency (test period):

| agency | duplicate_rate | n |
| --- | --- | --- |
| DEP | 0.164 | 12840 |
| DOT | 0.014 | 13937 |
| DSNY | 0.000 | 19700 |
