# CivicAI research results

Data: `data/nyc311_queens.csv.gz`: 185,908 complaints, 2025-01-01 to 2025-12-31,
59 complaint types; agencies {'DSNY': 80774, 'DOT': 53749, 'DEP': 51385}.
Closed as duplicate: 5.4%. Median resolution time: 29.5 h.

Time-based split (train / validation / test, by creation date): {'train': ('2025-01-01 00:02:00', '2025-08-04 21:22:00', 105078), 'validation': ('2025-08-04 21:23:00', '2025-09-23 21:47:00', 26535), 'test': ('2025-09-23 21:53:23', '2025-12-31 23:51:04', 44130)}

## Experiment 1: SLA-breach prediction at creation time

SLA target per type = 75th percentile of training resolution time. Threshold chosen on validation (best F1).
ROC-AUC 95% CI (test, 1,000 bootstraps) is in `sla_metrics.csv`.

| model | roc_auc | pr_auc | precision | recall | f1 | brier | threshold | base_rate | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Majority class | 0.500 | 0.264 | 0.000 | 0.000 | 0.000 | 0.194 | 0.500 | 0.264 | 44130 |
| Logistic regression | 0.663 | 0.398 | 0.338 | 0.777 | 0.472 | 0.253 | 0.480 | 0.264 | 44130 |
| Gradient boosting | 0.709 | 0.474 | 0.379 | 0.713 | 0.495 | 0.182 | 0.260 | 0.264 | 44130 |

![ROC and precision-recall curves](fig_sla_curves.png)

### Predictive escalation replay (gradient boosting)

| threshold | breaches_flagged_early_pct | precision_pct | false_alarms_per_100 | escalations_per_day | median_hours_earlier | total_hours_earlier |
| --- | --- | --- | --- | --- | --- | --- |
| 0.20 | 79.98 | 35.36 | 38.59 | 265.91 | 69.72 | 1369255.65 |
| 0.25 | 72.59 | 37.45 | 32.01 | 227.88 | 69.72 | 1273690.11 |
| 0.30 | 65.71 | 39.34 | 26.74 | 196.34 | 69.72 | 1170414.59 |
| 0.35 | 59.39 | 41.28 | 22.30 | 169.15 | 69.72 | 1077371.06 |
| 0.40 | 53.39 | 43.50 | 18.30 | 144.28 | 69.72 | 972824.85 |
| 0.45 | 47.00 | 45.86 | 14.65 | 120.50 | 69.72 | 860458.76 |
| 0.50 | 40.55 | 48.16 | 11.52 | 98.97 | 69.72 | 747447.24 |
| 0.55 | 34.02 | 50.42 | 8.83 | 79.33 | 69.72 | 645519.45 |
| 0.60 | 27.00 | 52.03 | 6.57 | 61.01 | 69.72 | 517726.65 |
| 0.65 | 20.92 | 54.94 | 4.53 | 44.77 | 69.72 | 408066.83 |
| 0.70 | 15.32 | 58.84 | 2.83 | 30.60 | 69.72 | 297773.41 |
| 0.75 | 11.07 | 65.68 | 1.53 | 19.82 | 69.72 | 212968.95 |
| 0.80 | 7.63 | 73.47 | 0.73 | 12.21 | 69.72 | 142450.45 |
| 0.85 | 4.70 | 82.53 | 0.26 | 6.70 | 93.50 | 84588.20 |
| 0.90 | 2.68 | 88.14 | 0.10 | 3.57 | 93.50 | 41433.72 |

At the threshold chosen on the validation period (0.26, best F1),
71.3% of test breaches are flagged at creation, a median of
69.7 hours before deadline-based escalation would fire; 37.9% of
these early escalations are real breaches, at 30.9 false alarms per 100 complaints.

![Escalation trade-off](fig_escalation_tradeoff.png)

![Feature importance](fig_sla_importance.png)

## Experiment 2: duplicate detection

| model | roc_auc | pr_auc | precision | recall | f1 | brier | threshold | base_rate | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Rule: GPS (100 m, 30 days) |  |  | 0.166 | 0.716 | 0.270 | 0.192 | 0.500 | 0.050 | 46477 |
| Rule: GPS + same descriptor |  |  | 0.146 | 0.463 | 0.222 | 0.161 | 0.500 | 0.050 | 46477 |
| Rule: same address |  |  | 0.222 | 0.332 | 0.266 | 0.091 | 0.500 | 0.050 | 46477 |
| Logistic regression | 0.978 | 0.757 | 0.658 | 0.679 | 0.668 | 0.053 | 0.870 | 0.050 | 46477 |
| Gradient boosting | 0.976 | 0.765 | 0.757 | 0.621 | 0.682 | 0.022 | 0.330 | 0.050 | 46477 |

![Duplicate detection](fig_duplicates_pr.png)

Duplicate rate by agency (test period):

| agency | duplicate_rate | n |
| --- | --- | --- |
| DEP | 0.164 | 12840 |
| DOT | 0.014 | 13937 |
| DSNY | 0.000 | 19700 |
