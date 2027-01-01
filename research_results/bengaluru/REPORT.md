# Silent-ward detection in Bengaluru

**SEMI-SYNTHETIC: real weekly complaint counts with artificial drops.** There is no record of real drops in reporting.

Data: BBMP Sahaaya 2.0 grievances compiled by V. Mathew ([source](https://github.com/Vonter/bbmp-citizen-grievances), commit `d5f684c452`,
SHA-256 `cd7c20690a52e7a6…`), Open Database License 1.0. Only date, ward and channel were read. The data has no closing date.

Same method and code as New York (`ml/silent.py`), not retuned. 198 wards, each year on its own, first 60% of weeks for setting cutoffs
(target: 5% false alarms) and the rest for testing. `resident` keeps only the helpline, app and WhatsApp. Seed 42.

## Methods compared

| year | channels | method | false_alarm_rate_test | detected_at_30pct_drop | detected_at_50pct_drop | detected_at_70pct_drop | district_weeks_tested |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2021 | all | Proposed: NB tail, citywide-adjusted | 0.064 | 0.180 | 0.334 | 0.536 | 4158 |
| 2021 | all | NB tail, own history only | 0.060 | 0.163 | 0.308 | 0.505 | 4158 |
| 2021 | all | Rule: share of 8-week mean | 0.052 | 0.105 | 0.194 | 0.417 | 4158 |
| 2022 | all | Proposed: NB tail, citywide-adjusted | 0.049 | 0.191 | 0.369 | 0.586 | 4158 |
| 2022 | all | NB tail, own history only | 0.069 | 0.216 | 0.405 | 0.623 | 4158 |
| 2022 | all | Rule: share of 8-week mean | 0.038 | 0.102 | 0.209 | 0.483 | 4158 |
| 2023 | all | Proposed: NB tail, citywide-adjusted | 0.051 | 0.193 | 0.389 | 0.617 | 4158 |
| 2023 | all | NB tail, own history only | 0.059 | 0.209 | 0.395 | 0.609 | 4158 |
| 2023 | all | Rule: share of 8-week mean | 0.027 | 0.078 | 0.173 | 0.440 | 4158 |
| 2024 | all | Proposed: NB tail, citywide-adjusted | 0.054 | 0.232 | 0.477 | 0.728 | 4158 |
| 2024 | all | NB tail, own history only | 0.118 | 0.327 | 0.552 | 0.771 | 4158 |
| 2024 | all | Rule: share of 8-week mean | 0.067 | 0.192 | 0.418 | 0.778 | 4158 |
| 2025 | all | Proposed: NB tail, citywide-adjusted | 0.082 | 0.279 | 0.520 | 0.747 | 4158 |
| 2025 | all | NB tail, own history only | 0.123 | 0.415 | 0.664 | 0.830 | 4158 |
| 2025 | all | Rule: share of 8-week mean | 0.129 | 0.330 | 0.665 | 0.929 | 4158 |
| 2025 | resident | Proposed: NB tail, citywide-adjusted | 0.066 | 0.209 | 0.421 | 0.668 | 4158 |
| 2025 | resident | NB tail, own history only | 0.105 | 0.359 | 0.592 | 0.768 | 4158 |
| 2025 | resident | Rule: share of 8-week mean | 0.124 | 0.291 | 0.573 | 0.889 | 4158 |

## False-alarm intervals

95% bootstrap over wards and weeks. `difference` is adjusted minus unadjusted; below zero favours the adjustment.

| year | channels | wards | complaints | median_reports_per_ward_week | adjusted_95ci | unadjusted_95ci | difference_95ci |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2021 | all | 198 | 101759 | 7.000 | [0.050, 0.079] | [0.043, 0.080] | [-0.014, 0.023] |
| 2022 | all | 198 | 116069 | 8.000 | [0.038, 0.061] | [0.052, 0.090] | [-0.040, -0.002] |
| 2023 | all | 198 | 116754 | 8.000 | [0.040, 0.063] | [0.044, 0.074] | [-0.022, 0.006] |
| 2024 | all | 198 | 203310 | 13.000 | [0.039, 0.072] | [0.075, 0.164] | [-0.109, -0.022] |
| 2025 | all | 198 | 334990 | 21.000 | [0.046, 0.128] | [0.095, 0.159] | [-0.095, 0.015] |
| 2025 | resident | 198 | 256490 | 16.000 | [0.030, 0.120] | [0.076, 0.139] | [-0.095, 0.030] |

## Proposed method by ward size

| year | channels | expected_reports_per_week | ward_weeks | false_alarm_rate | detected_at_30pct_drop | detected_at_50pct_drop | detected_at_70pct_drop |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2021 | all | 0 to 5 | 1261 | 0.025 | 0.055 | 0.090 | 0.170 |
| 2021 | all | 5 to 10 | 1445 | 0.063 | 0.146 | 0.280 | 0.525 |
| 2021 | all | 10 to 20 | 885 | 0.089 | 0.251 | 0.482 | 0.805 |
| 2021 | all | 20+ | 567 | 0.113 | 0.434 | 0.782 | 0.956 |
| 2022 | all | 0 to 5 | 1156 | 0.024 | 0.060 | 0.105 | 0.202 |
| 2022 | all | 5 to 10 | 1358 | 0.049 | 0.145 | 0.296 | 0.555 |
| 2022 | all | 10 to 20 | 960 | 0.071 | 0.243 | 0.505 | 0.825 |
| 2022 | all | 20+ | 684 | 0.060 | 0.429 | 0.772 | 0.964 |
| 2023 | all | 0 to 5 | 893 | 0.029 | 0.062 | 0.109 | 0.215 |
| 2023 | all | 5 to 10 | 1443 | 0.046 | 0.145 | 0.294 | 0.553 |
| 2023 | all | 10 to 20 | 1002 | 0.061 | 0.240 | 0.487 | 0.790 |
| 2023 | all | 20+ | 820 | 0.071 | 0.362 | 0.740 | 0.954 |
| 2024 | all | 0 to 5 | 273 | 0.018 | 0.042 | 0.087 | 0.174 |
| 2024 | all | 5 to 10 | 967 | 0.039 | 0.121 | 0.244 | 0.470 |
| 2024 | all | 10 to 20 | 1292 | 0.047 | 0.197 | 0.442 | 0.764 |
| 2024 | all | 20+ | 1626 | 0.074 | 0.356 | 0.710 | 0.947 |
| 2025 | all | 0 to 5 | 27 | 0.000 | 0.011 | 0.037 | 0.063 |
| 2025 | all | 5 to 10 | 347 | 0.029 | 0.064 | 0.146 | 0.336 |
| 2025 | all | 10 to 20 | 1118 | 0.042 | 0.158 | 0.355 | 0.658 |
| 2025 | all | 20+ | 2666 | 0.106 | 0.360 | 0.642 | 0.846 |
| 2025 | resident | 0 to 5 | 168 | 0.006 | 0.009 | 0.019 | 0.050 |
| 2025 | resident | 5 to 10 | 720 | 0.019 | 0.060 | 0.149 | 0.368 |
| 2025 | resident | 10 to 20 | 1317 | 0.051 | 0.165 | 0.363 | 0.686 |
| 2025 | resident | 20+ | 1953 | 0.099 | 0.310 | 0.596 | 0.819 |

## The alert rule used in the app

Flags p < 0.01 when at least 5 reports were expected, with nothing learned beforehand. Rates cover ward-weeks with enough data.

| year | channels | share_of_ward_weeks_with_enough_data | false_alarm_rate | false_alarms_per_week_citywide | detected_at_30pct_drop | detected_at_50pct_drop | detected_at_70pct_drop |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2021 | all | 0.649 | 0.013 | 1.628 | 0.067 | 0.184 | 0.402 |
| 2022 | all | 0.720 | 0.011 | 1.558 | 0.070 | 0.205 | 0.442 |
| 2023 | all | 0.717 | 0.010 | 1.488 | 0.073 | 0.213 | 0.446 |
| 2024 | all | 0.897 | 0.012 | 2.070 | 0.082 | 0.235 | 0.495 |
| 2025 | all | 0.975 | 0.034 | 6.535 | 0.164 | 0.382 | 0.644 |
| 2025 | resident | 0.949 | 0.036 | 6.698 | 0.139 | 0.326 | 0.588 |
