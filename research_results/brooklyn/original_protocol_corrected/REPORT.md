# CivicAI research results

Data: `data/nyc311_brooklyn.csv.gz`: 216,164 complaints, 2025-01-01 to 2025-12-31,
62 complaint types; agencies {'DSNY': 104439, 'DOT': 57517, 'DEP': 54208}.
Closed as duplicate: 4.4%. Median resolution time: 43.1 h.

Time-based split (train / validation / test, by creation date): {'train': ('2025-01-01 00:39:00', '2025-08-01 17:33:57', 123500), 'validation': ('2025-08-01 17:35:00', '2025-09-24 12:02:19', 31083), 'test': ('2025-09-24 12:03:04', '2025-12-31 23:34:00', 52011)}

## Experiment 1: SLA-breach prediction at creation time

SLA target per type = 75th percentile of training resolution time. Threshold chosen on validation (best F1).
ROC-AUC 95% CI (test, 1,000 bootstraps) is in `sla_metrics.csv`.

| model | roc_auc | pr_auc | precision | recall | f1 | brier | threshold | base_rate | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Majority class | 0.500 | 0.270 | 0.000 | 0.000 | 0.000 | 0.197 | 0.500 | 0.270 | 52011 |
| Logistic regression | 0.701 | 0.446 | 0.363 | 0.797 | 0.499 | 0.240 | 0.490 | 0.270 | 52011 |
| Gradient boosting | 0.722 | 0.419 | 0.406 | 0.753 | 0.528 | 0.190 | 0.250 | 0.270 | 52011 |

![ROC and precision-recall curves](fig_sla_curves.png)

### Predictive escalation replay (gradient boosting)

| threshold | breaches_flagged_early_pct | precision_pct | false_alarms_per_100 | escalations_per_day | median_hours_earlier | total_hours_earlier |
| --- | --- | --- | --- | --- | --- | --- |
| 0.20 | 83.10 | 38.96 | 35.15 | 304.15 | 75.70 | 1883098.04 |
| 0.25 | 75.30 | 40.63 | 29.70 | 264.24 | 87.76 | 1722529.08 |
| 0.30 | 67.16 | 42.29 | 24.74 | 226.45 | 87.76 | 1545583.92 |
| 0.35 | 58.80 | 43.68 | 20.47 | 191.95 | 87.76 | 1329449.32 |
| 0.40 | 51.09 | 44.73 | 17.04 | 162.86 | 87.76 | 1109377.13 |
| 0.45 | 43.94 | 45.32 | 14.31 | 138.25 | 87.76 | 919730.56 |
| 0.50 | 36.95 | 45.47 | 11.96 | 115.87 | 87.76 | 752457.45 |
| 0.55 | 30.33 | 44.95 | 10.03 | 96.22 | 87.76 | 610683.60 |
| 0.60 | 24.71 | 44.14 | 8.44 | 79.82 | 87.76 | 498527.79 |
| 0.65 | 19.73 | 43.24 | 6.99 | 65.05 | 93.81 | 405249.14 |
| 0.70 | 15.00 | 41.96 | 5.60 | 51.00 | 125.25 | 324868.75 |
| 0.75 | 10.85 | 41.25 | 4.17 | 37.49 | 165.37 | 248986.96 |
| 0.80 | 6.72 | 39.60 | 2.77 | 24.21 | 165.37 | 172098.11 |
| 0.85 | 3.61 | 39.64 | 1.48 | 12.99 | 169.50 | 109096.13 |
| 0.90 | 1.56 | 42.28 | 0.57 | 5.26 | 187.44 | 57377.83 |

At the threshold chosen on the validation period (0.25, best F1),
75.3% of test breaches are flagged at creation, a median of
87.8 hours before deadline-based escalation would fire; 40.6% of
these early escalations are real breaches, at 29.7 false alarms per 100 complaints.

![Escalation trade-off](fig_escalation_tradeoff.png)

![Feature importance](fig_sla_importance.png)

## Experiment 2: duplicate detection

| model | roc_auc | pr_auc | precision | recall | f1 | brier | threshold | base_rate | n |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Rule: GPS (100 m, 30 days) |  |  | 0.112 | 0.711 | 0.193 | 0.219 | 0.500 | 0.037 | 54041 |
| Rule: GPS + same descriptor |  |  | 0.096 | 0.463 | 0.158 | 0.182 | 0.500 | 0.037 | 54041 |
| Rule: same address |  |  | 0.197 | 0.404 | 0.265 | 0.083 | 0.500 | 0.037 | 54041 |
| Logistic regression | 0.979 | 0.682 | 0.640 | 0.623 | 0.631 | 0.054 | 0.930 | 0.037 | 54041 |
| Gradient boosting | 0.980 | 0.703 | 0.685 | 0.621 | 0.652 | 0.018 | 0.350 | 0.037 | 54041 |

![Duplicate detection](fig_duplicates_pr.png)

Duplicate rate by agency (test period):

| agency | duplicate_rate | n |
| --- | --- | --- |
| DEP | 0.139 | 14124 |
| DOT | 0.002 | 13824 |
| DSNY | 0.000 | 26093 |
