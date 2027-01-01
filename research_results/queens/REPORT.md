# Equity-aware predictive grievance management: results

Input `nyc311_queens.csv.gz` (SHA-256 `a6db1ce02a814e28…`): 185,908 complaints, 2025-01-01 to 2025-12-31.
Train 102,395 / validation 24,113 / test 44,172, split by time; every label was observable at its period's end.
Test breach rate 0.283. Seed 42.

## 1. SLA-breach prediction (real data)

Thresholds maximise F1 on validation. `ece` = expected calibration error (10 equal-count bins).

| model | roc_auc | auc_ci_low | auc_ci_high | pr_auc | precision | recall | f1 | brier | ece | threshold |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Historical-rate lookup | 0.636 | 0.630 | 0.641 | 0.402 | 0.323 | 0.910 | 0.477 | 0.192 | 0.059 | 0.220 |
| Majority class | 0.500 |  |  | 0.283 | 0.000 | 0.000 | 0.000 | 0.203 | 0.042 | 0.500 |
| Logistic regression | 0.677 | 0.671 | 0.682 | 0.438 | 0.372 | 0.751 | 0.498 | 0.246 | 0.228 | 0.490 |
| Gradient boosting | 0.698 | 0.692 | 0.703 | 0.483 | 0.395 | 0.687 | 0.502 | 0.189 | 0.073 | 0.230 |
| Target-encoded GB (uncalibrated) | 0.710 | 0.704 | 0.715 | 0.493 | 0.398 | 0.743 | 0.518 | 0.182 | 0.037 | 0.250 |
| Proposed: target-encoded GB + calibration | 0.709 | 0.704 | 0.714 | 0.483 | 0.393 | 0.757 | 0.518 | 0.181 | 0.040 | 0.290 |

Confusion matrices at those thresholds:

| model | true_negative | false_positive | false_negative | true_positive |
| --- | --- | --- | --- | --- |
| Historical-rate lookup | 7780 | 23872 | 1126 | 11394 |
| Majority class | 31652 | 0 | 12520 | 0 |
| Logistic regression | 15813 | 15839 | 3120 | 9400 |
| Gradient boosting | 18488 | 13164 | 3918 | 8602 |
| Target-encoded GB (uncalibrated) | 17558 | 14094 | 3217 | 9303 |
| Proposed: target-encoded GB + calibration | 17023 | 14629 | 3037 | 9483 |

![Calibration](fig_calibration.png)

### Ablation: change in ROC-AUC when a feature group is removed (uncalibrated model, 95% paired bootstrap CI)

| variant | roc_auc | change | ci_low | ci_high |
| --- | --- | --- | --- | --- |
| all features | 0.7095 | 0.0000 | 0.0000 | 0.0000 |
| without operational load | 0.6985 | -0.0110 | -0.0135 | -0.0087 |
| without location | 0.7036 | -0.0059 | -0.0086 | -0.0032 |
| without issue detail | 0.6652 | -0.0443 | -0.0481 | -0.0411 |
| without time of report | 0.6477 | -0.0618 | -0.0655 | -0.0581 |

## 2. Fairness across district poverty tertiles (real data)

Early alerts for 20% of complaints (budget fixed on validation). `recall_gap` = largest minus smallest group recall.

| policy | alert_rate | recall | precision | recall_gap | gap_ci_low | gap_ci_high |
| --- | --- | --- | --- | --- | --- | --- |
| One threshold for all | 0.193 | 0.340 | 0.499 | 0.060 | 0.040 | 0.081 |
| Equal-recall thresholds | 0.194 | 0.344 | 0.504 | 0.078 | 0.059 | 0.099 |

Change in recall gap with equal-recall thresholds: +0.018 (95% CI -0.021 to +0.057).

One threshold for all:

| group | n | breach_rate | alert_rate | recall | false_positive_rate | precision | ece |
| --- | --- | --- | --- | --- | --- | --- | --- |
| lower poverty | 15430 | 0.283 | 0.192 | 0.328 | 0.138 | 0.485 | 0.043 |
| middle | 14151 | 0.311 | 0.230 | 0.374 | 0.166 | 0.504 | 0.038 |
| higher poverty | 14268 | 0.257 | 0.159 | 0.314 | 0.105 | 0.508 | 0.038 |

Equal-recall thresholds:

| group | n | breach_rate | alert_rate | recall | false_positive_rate | precision | ece |
| --- | --- | --- | --- | --- | --- | --- | --- |
| lower poverty | 15430 | 0.283 | 0.192 | 0.328 | 0.138 | 0.485 | 0.043 |
| middle | 14151 | 0.311 | 0.181 | 0.316 | 0.119 | 0.544 | 0.038 |
| higher poverty | 14268 | 0.257 | 0.209 | 0.395 | 0.144 | 0.487 | 0.038 |

![Recall by group](fig_fairness.png)

## 3. Explainability (real data)

Exact TreeSHAP on 3,000 test complaints; largest additivity error 3.1e-14 log-odds.

| feature | mean_abs_shap |
| --- | --- |
| descriptor | 0.671 |
| dow | 0.278 |
| community_board | 0.184 |
| backlog_type | 0.116 |
| sla_hours | 0.115 |
| recent_type_cell_7d | 0.100 |
| agency | 0.091 |
| backlog_agency | 0.073 |
| backlog_agency_board | 0.070 |
| location_type | 0.069 |
| month | 0.068 |
| complaint_type | 0.058 |

![SHAP](fig_shap.png)

## 4. Recurrence within 50 m and 30 days of closure (real data, proxy label)

| model | roc_auc | pr_auc | precision | recall | f1 | brier | threshold | base_rate | n | n_train |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Type + prior-count lookup | 0.753 | 0.559 | 0.407 | 0.751 | 0.528 | 0.162 | 0.260 | 0.264 | 39068 | 77657 |
| Logistic regression | 0.764 | 0.611 | 0.483 | 0.630 | 0.546 | 0.183 | 0.490 | 0.264 | 39068 | 77657 |
| Gradient boosting | 0.759 | 0.606 | 0.483 | 0.608 | 0.538 | 0.155 | 0.300 | 0.264 | 39068 | 77657 |

## 5. Silent-district detection (SEMI-SYNTHETIC: artificial drops injected into real weekly counts)

| method | false_alarm_rate_test | detected_at_30pct_drop | detected_at_50pct_drop | detected_at_70pct_drop | district_weeks_tested |
| --- | --- | --- | --- | --- | --- |
| Proposed: NB tail, citywide-adjusted | 0.075 | 0.808 | 0.987 | 1.000 | 294 |
| NB tail, own history only | 0.245 | 0.848 | 0.968 | 1.000 | 294 |
| Rule: share of 8-week mean | 0.235 | 0.879 | 0.971 | 1.000 | 294 |

Real data, descriptive only: rank correlation between district poverty and reports per 1,000 residents
= -0.48 (p = 0.08, 14 districts). This cannot separate fewer problems from less reporting.

## 6. Duplicate inflation (SEMI-SYNTHETIC attack on real risk scores)

Mean gain in queue percentile for a low-risk complaint.

| rule | attack | copies | mean_percentile_gain |
| --- | --- | --- | --- |
| Raw count (uncapped, 0.25 per copy) | one person, repeat copies | 1 | 6.5 |
| Raw count (uncapped, 0.25 per copy) | different accounts | 1 | 6.5 |
| Raw count (uncapped, 0.25 per copy) | one person, repeat copies | 3 | 21.6 |
| Raw count (uncapped, 0.25 per copy) | different accounts | 3 | 21.6 |
| Raw count (uncapped, 0.25 per copy) | one person, repeat copies | 10 | 62.8 |
| Raw count (uncapped, 0.25 per copy) | different accounts | 10 | 62.8 |
| Capped count (CivicAI before) | one person, repeat copies | 1 | 6.5 |
| Capped count (CivicAI before) | different accounts | 1 | 6.5 |
| Capped count (CivicAI before) | one person, repeat copies | 3 | 20.2 |
| Capped count (CivicAI before) | different accounts | 3 | 20.2 |
| Capped count (CivicAI before) | one person, repeat copies | 10 | 20.2 |
| Capped count (CivicAI before) | different accounts | 10 | 20.2 |
| Distinct reporters, saturating (CivicAI now) | one person, repeat copies | 1 | 0.0 |
| Distinct reporters, saturating (CivicAI now) | different accounts | 1 | 6.5 |
| Distinct reporters, saturating (CivicAI now) | one person, repeat copies | 3 | 0.0 |
| Distinct reporters, saturating (CivicAI now) | different accounts | 3 | 14.4 |
| Distinct reporters, saturating (CivicAI now) | one person, repeat copies | 10 | 0.0 |
| Distinct reporters, saturating (CivicAI now) | different accounts | 10 | 20.0 |

## 7. Officer assignment (FULLY SYNTHETIC simulation)

| policy | late_pct | workload_cv | late_pct_sd | runs |
| --- | --- | --- | --- | --- |
| round robin | 19.248 | 0.071 | 8.433 | 40 |
| fewest open (current) | 2.775 | 0.063 | 3.878 | 40 |
| least expected effort | 2.087 | 0.049 | 3.636 | 40 |
