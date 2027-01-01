# Equity-aware predictive grievance management: results

Input `nyc311_brooklyn.csv.gz` (SHA-256 `e48a5a5800a5f6ff…`): 216,164 complaints, 2025-01-01 to 2025-12-31.
Train 119,783 / validation 27,847 / test 52,047, split by time; every label was observable at its period's end.
Test breach rate 0.310. Seed 42.

## 1. SLA-breach prediction (real data)

Thresholds maximise F1 on validation. `ece` = expected calibration error (10 equal-count bins).

| model | roc_auc | auc_ci_low | auc_ci_high | pr_auc | precision | recall | f1 | brier | ece | threshold |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Historical-rate lookup | 0.638 | 0.633 | 0.643 | 0.436 | 0.346 | 0.966 | 0.510 | 0.199 | 0.049 | 0.210 |
| Majority class | 0.500 |  |  | 0.310 | 0.000 | 0.000 | 0.000 | 0.215 | 0.056 | 0.500 |
| Logistic regression | 0.703 | 0.698 | 0.707 | 0.488 | 0.415 | 0.788 | 0.543 | 0.233 | 0.198 | 0.490 |
| Gradient boosting | 0.731 | 0.726 | 0.735 | 0.495 | 0.477 | 0.671 | 0.558 | 0.197 | 0.070 | 0.320 |
| Target-encoded GB (uncalibrated) | 0.723 | 0.718 | 0.728 | 0.477 | 0.435 | 0.800 | 0.564 | 0.195 | 0.042 | 0.280 |
| Proposed: target-encoded GB + calibration | 0.724 | 0.720 | 0.729 | 0.482 | 0.444 | 0.777 | 0.565 | 0.186 | 0.016 | 0.290 |

Confusion matrices at those thresholds:

| model | true_negative | false_positive | false_negative | true_positive |
| --- | --- | --- | --- | --- |
| Historical-rate lookup | 6505 | 29421 | 546 | 15575 |
| Majority class | 35926 | 0 | 16121 | 0 |
| Logistic regression | 18000 | 17926 | 3419 | 12702 |
| Gradient boosting | 24087 | 11839 | 5304 | 10817 |
| Target-encoded GB (uncalibrated) | 19188 | 16738 | 3223 | 12898 |
| Proposed: target-encoded GB + calibration | 20222 | 15704 | 3590 | 12531 |

![Calibration](fig_calibration.png)

### Ablation: change in ROC-AUC when a feature group is removed (uncalibrated model, 95% paired bootstrap CI)

| variant | roc_auc | change | ci_low | ci_high |
| --- | --- | --- | --- | --- |
| all features | 0.7230 | 0.0000 | 0.0000 | 0.0000 |
| without operational load | 0.7164 | -0.0066 | -0.0082 | -0.0049 |
| without location | 0.7128 | -0.0101 | -0.0128 | -0.0078 |
| without issue detail | 0.6615 | -0.0614 | -0.0645 | -0.0585 |
| without time of report | 0.6818 | -0.0411 | -0.0444 | -0.0378 |

## 2. Fairness across district poverty tertiles (real data)

Early alerts for 20% of complaints (budget fixed on validation). `recall_gap` = largest minus smallest group recall.

| policy | alert_rate | recall | precision | recall_gap | gap_ci_low | gap_ci_high |
| --- | --- | --- | --- | --- | --- | --- |
| One threshold for all | 0.181 | 0.301 | 0.516 | 0.065 | 0.046 | 0.082 |
| Equal-recall thresholds | 0.169 | 0.279 | 0.514 | 0.062 | 0.043 | 0.078 |

Change in recall gap with equal-recall thresholds: -0.003 (95% CI -0.008 to +0.003).

One threshold for all:

| group | n | breach_rate | alert_rate | recall | false_positive_rate | precision | ece |
| --- | --- | --- | --- | --- | --- | --- | --- |
| lower poverty | 21285 | 0.331 | 0.170 | 0.295 | 0.108 | 0.575 | 0.021 |
| middle | 15981 | 0.291 | 0.164 | 0.274 | 0.118 | 0.487 | 0.023 |
| higher poverty | 14496 | 0.301 | 0.216 | 0.339 | 0.163 | 0.472 | 0.033 |

Equal-recall thresholds:

| group | n | breach_rate | alert_rate | recall | false_positive_rate | precision | ece |
| --- | --- | --- | --- | --- | --- | --- | --- |
| lower poverty | 21285 | 0.331 | 0.159 | 0.276 | 0.100 | 0.576 | 0.021 |
| middle | 15981 | 0.291 | 0.151 | 0.252 | 0.110 | 0.485 | 0.023 |
| higher poverty | 14496 | 0.301 | 0.203 | 0.314 | 0.155 | 0.466 | 0.033 |

![Recall by group](fig_fairness.png)

## 3. Explainability (real data)

Exact TreeSHAP on 3,000 test complaints; largest additivity error 2.5e-14 log-odds.

| feature | mean_abs_shap |
| --- | --- |
| descriptor | 0.574 |
| month | 0.285 |
| community_board | 0.277 |
| dow | 0.175 |
| backlog_type | 0.147 |
| sla_hours | 0.143 |
| complaint_type | 0.124 |
| backlog_agency_board | 0.101 |
| hour | 0.082 |
| agency | 0.071 |
| recent_type_cell_7d | 0.064 |
| location_type | 0.063 |

![SHAP](fig_shap.png)

## 4. Recurrence within 50 m and 30 days of closure (real data, proxy label)

| model | roc_auc | pr_auc | precision | recall | f1 | brier | threshold | base_rate | n | n_train |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Type + prior-count lookup | 0.727 | 0.505 | 0.449 | 0.604 | 0.515 | 0.172 | 0.350 | 0.264 | 46435 | 93169 |
| Logistic regression | 0.738 | 0.543 | 0.495 | 0.532 | 0.513 | 0.190 | 0.540 | 0.264 | 46435 | 93169 |
| Gradient boosting | 0.733 | 0.542 | 0.498 | 0.542 | 0.519 | 0.165 | 0.340 | 0.264 | 46435 | 93169 |

## 5. Silent-district detection (SEMI-SYNTHETIC: artificial drops injected into real weekly counts)

| method | false_alarm_rate_test | detected_at_30pct_drop | detected_at_50pct_drop | detected_at_70pct_drop | district_weeks_tested |
| --- | --- | --- | --- | --- | --- |
| Proposed: NB tail, citywide-adjusted | 0.071 | 0.809 | 0.998 | 1.000 | 378 |
| NB tail, own history only | 0.217 | 0.831 | 0.970 | 1.000 | 378 |
| Rule: share of 8-week mean | 0.249 | 0.878 | 0.976 | 1.000 | 378 |

Real data, descriptive only: rank correlation between district poverty and reports per 1,000 residents
= -0.34 (p = 0.17, 18 districts). This cannot separate fewer problems from less reporting.

## 6. Duplicate inflation (SEMI-SYNTHETIC attack on real risk scores)

Mean gain in queue percentile for a low-risk complaint.

| rule | attack | copies | mean_percentile_gain |
| --- | --- | --- | --- |
| Raw count (uncapped, 0.25 per copy) | one person, repeat copies | 1 | 6.0 |
| Raw count (uncapped, 0.25 per copy) | different accounts | 1 | 6.0 |
| Raw count (uncapped, 0.25 per copy) | one person, repeat copies | 3 | 20.0 |
| Raw count (uncapped, 0.25 per copy) | different accounts | 3 | 20.0 |
| Raw count (uncapped, 0.25 per copy) | one person, repeat copies | 10 | 66.8 |
| Raw count (uncapped, 0.25 per copy) | different accounts | 10 | 66.8 |
| Capped count (CivicAI before) | one person, repeat copies | 1 | 6.0 |
| Capped count (CivicAI before) | different accounts | 1 | 6.0 |
| Capped count (CivicAI before) | one person, repeat copies | 3 | 18.3 |
| Capped count (CivicAI before) | different accounts | 3 | 18.3 |
| Capped count (CivicAI before) | one person, repeat copies | 10 | 18.3 |
| Capped count (CivicAI before) | different accounts | 10 | 18.3 |
| Distinct reporters, saturating (CivicAI now) | one person, repeat copies | 1 | 0.0 |
| Distinct reporters, saturating (CivicAI now) | different accounts | 1 | 6.1 |
| Distinct reporters, saturating (CivicAI now) | one person, repeat copies | 3 | 0.0 |
| Distinct reporters, saturating (CivicAI now) | different accounts | 3 | 13.2 |
| Distinct reporters, saturating (CivicAI now) | one person, repeat copies | 10 | 0.0 |
| Distinct reporters, saturating (CivicAI now) | different accounts | 10 | 17.9 |

## 7. Officer assignment (FULLY SYNTHETIC simulation)

| policy | late_pct | workload_cv | late_pct_sd | runs |
| --- | --- | --- | --- | --- |
| round robin | 19.248 | 0.071 | 8.433 | 40 |
| fewest open (current) | 2.775 | 0.063 | 3.878 | 40 |
| least expected effort | 2.087 | 0.049 | 3.636 | 40 |
