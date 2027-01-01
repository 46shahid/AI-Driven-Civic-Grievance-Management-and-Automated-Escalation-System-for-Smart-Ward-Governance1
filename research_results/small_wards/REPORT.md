# A reporting-drop alert for small wards

**SEMI-SYNTHETIC: real Bengaluru counts with artificial 4-week drops.** The protocol is at the top of `ml/small_wards.py`.
Source data: V. Mathew, [bbmp-citizen-grievances](https://github.com/Vonter/bbmp-citizen-grievances), Open Database License 1.0. Seed 42.

Chosen on 2024: **cusum 50, L=26**. Tested once on 2025.

## 2025, all channels

### Detection and workload

| method | cutoff | alerts_per_week_2025 | chance_level | detected_30pct_in_4_weeks | detected_50pct_in_4_weeks | detected_70pct_in_4_weeks |
| --- | --- | --- | --- | --- | --- | --- |
| cusum 50, L=26 | -2.945 | 3.941 | 0.067 | 0.273 | 0.604 | 0.823 |
| current weekly rule | 0.014 | 5.431 | 0.106 | 0.298 | 0.514 | 0.720 |
| current rule as in the app (p < 0.01) | 0.010 | 4.529 | 0.087 | 0.261 | 0.472 | 0.689 |
| cusum 50, L=26 [matched on 2025] | -4.602 | 2.000 | 0.037 | 0.171 | 0.444 | 0.761 |
| current weekly rule [matched on 2025] | 0.001 | 2.000 | 0.038 | 0.111 | 0.254 | 0.476 |

### Differences in 50% drops detected (95% bootstrap over weeks and wards)

| comparison | difference_50pct | ci_low | ci_high |
| --- | --- | --- | --- |
| cusum 50, L=26 minus current weekly rule | 0.090 | 0.031 | 0.147 |
| cusum 50, L=26 minus current rule as in the app (p < 0.01) | 0.132 | 0.076 | 0.188 |
| cusum 50, L=26 [matched on 2025] minus current weekly rule [matched on 2025] | 0.190 | 0.128 | 0.254 |

### How soon a 50% drop is detected

| method | within_1_weeks | within_2_weeks | within_3_weeks | within_4_weeks |
| --- | --- | --- | --- | --- |
| cusum 50, L=26 | 0.153 | 0.347 | 0.498 | 0.604 |
| current weekly rule | 0.354 | 0.446 | 0.489 | 0.514 |
| current rule as in the app (p < 0.01) | 0.327 | 0.410 | 0.450 | 0.472 |
| cusum 50, L=26 [matched on 2025] | 0.069 | 0.210 | 0.335 | 0.444 |
| current weekly rule [matched on 2025] | 0.190 | 0.231 | 0.246 | 0.254 |

### By ward size

| method | expected_per_week | cases | detected_50pct |
| --- | --- | --- | --- |
| cusum 50, L=26 | 0 to 5 | 220 | 0.379 |
| cusum 50, L=26 | 5 to 10 | 1282 | 0.484 |
| cusum 50, L=26 | 10 to 20 | 2778 | 0.561 |
| cusum 50, L=26 | 20+ | 5224 | 0.665 |
| current weekly rule | 0 to 5 | 220 | 0.025 |
| current weekly rule | 5 to 10 | 1282 | 0.245 |
| current weekly rule | 10 to 20 | 2778 | 0.410 |
| current weekly rule | 20+ | 5224 | 0.655 |
| current rule as in the app (p < 0.01) | 0 to 5 | 220 | 0.019 |
| current rule as in the app (p < 0.01) | 5 to 10 | 1282 | 0.202 |
| current rule as in the app (p < 0.01) | 10 to 20 | 2778 | 0.356 |
| current rule as in the app (p < 0.01) | 20+ | 5224 | 0.618 |
| cusum 50, L=26 [matched on 2025] | 0 to 5 | 220 | 0.112 |
| cusum 50, L=26 [matched on 2025] | 5 to 10 | 1282 | 0.245 |
| cusum 50, L=26 [matched on 2025] | 10 to 20 | 2778 | 0.375 |
| cusum 50, L=26 [matched on 2025] | 20+ | 5224 | 0.544 |
| current weekly rule [matched on 2025] | 0 to 5 | 220 | 0.000 |
| current weekly rule [matched on 2025] | 5 to 10 | 1282 | 0.048 |
| current weekly rule [matched on 2025] | 10 to 20 | 2778 | 0.118 |
| current weekly rule [matched on 2025] | 20+ | 5224 | 0.388 |

## 2025, helpline, app and WhatsApp only

### Detection and workload

| method | cutoff | alerts_per_week_2025 | chance_level | detected_30pct_in_4_weeks | detected_50pct_in_4_weeks | detected_70pct_in_4_weeks |
| --- | --- | --- | --- | --- | --- | --- |
| cusum 50, L=26 | -2.816 | 4.314 | 0.074 | 0.230 | 0.479 | 0.744 |
| current weekly rule | 0.018 | 5.804 | 0.122 | 0.294 | 0.490 | 0.688 |
| current rule as in the app (p < 0.01) | 0.010 | 4.353 | 0.092 | 0.232 | 0.410 | 0.625 |
| cusum 50, L=26 [matched on 2025] | -5.868 | 2.000 | 0.039 | 0.111 | 0.270 | 0.477 |
| current weekly rule [matched on 2025] | 0.002 | 2.000 | 0.043 | 0.115 | 0.235 | 0.434 |

### Differences in 50% drops detected (95% bootstrap over weeks and wards)

| comparison | difference_50pct | ci_low | ci_high |
| --- | --- | --- | --- |
| cusum 50, L=26 minus current weekly rule | -0.011 | -0.079 | 0.056 |
| cusum 50, L=26 minus current rule as in the app (p < 0.01) | 0.069 | 0.004 | 0.136 |
| cusum 50, L=26 [matched on 2025] minus current weekly rule [matched on 2025] | 0.035 | -0.010 | 0.084 |

### How soon a 50% drop is detected

| method | within_1_weeks | within_2_weeks | within_3_weeks | within_4_weeks |
| --- | --- | --- | --- | --- |
| cusum 50, L=26 | 0.124 | 0.281 | 0.394 | 0.479 |
| current weekly rule | 0.330 | 0.421 | 0.465 | 0.490 |
| current rule as in the app (p < 0.01) | 0.279 | 0.355 | 0.391 | 0.410 |
| cusum 50, L=26 [matched on 2025] | 0.037 | 0.114 | 0.198 | 0.270 |
| current weekly rule [matched on 2025] | 0.171 | 0.211 | 0.227 | 0.235 |

### By ward size

| method | expected_per_week | cases | detected_50pct |
| --- | --- | --- | --- |
| cusum 50, L=26 | 0 to 5 | 497 | 0.235 |
| cusum 50, L=26 | 5 to 10 | 1825 | 0.354 |
| cusum 50, L=26 | 10 to 20 | 3039 | 0.474 |
| cusum 50, L=26 | 20+ | 4143 | 0.567 |
| current weekly rule | 0 to 5 | 497 | 0.049 |
| current weekly rule | 5 to 10 | 1825 | 0.303 |
| current weekly rule | 10 to 20 | 3039 | 0.446 |
| current weekly rule | 20+ | 4143 | 0.658 |
| current rule as in the app (p < 0.01) | 0 to 5 | 497 | 0.030 |
| current rule as in the app (p < 0.01) | 5 to 10 | 1825 | 0.219 |
| current rule as in the app (p < 0.01) | 10 to 20 | 3039 | 0.343 |
| current rule as in the app (p < 0.01) | 20+ | 4143 | 0.590 |
| cusum 50, L=26 [matched on 2025] | 0 to 5 | 497 | 0.002 |
| cusum 50, L=26 [matched on 2025] | 5 to 10 | 1825 | 0.072 |
| cusum 50, L=26 [matched on 2025] | 10 to 20 | 3039 | 0.208 |
| cusum 50, L=26 [matched on 2025] | 20+ | 4143 | 0.436 |
| current weekly rule [matched on 2025] | 0 to 5 | 497 | 0.001 |
| current weekly rule [matched on 2025] | 5 to 10 | 1825 | 0.066 |
| current weekly rule [matched on 2025] | 10 to 20 | 3039 | 0.143 |
| current weekly rule [matched on 2025] | 20+ | 4143 | 0.406 |

## Selection on 2024

| design | alerts_per_week_2021_2023 | alerts_per_week_2024 | chance_level_2024 | detected_30pct_2024 | detected_50pct_2024 | detected_70pct_2024 |
| --- | --- | --- | --- | --- | --- | --- |
| cusum 50, L=26 | 2.000 | 2.154 | 0.039 | 0.266 | 0.640 | 0.887 |
| cusum 50, L=8, ranked | 2.000 | 2.827 | 0.052 | 0.274 | 0.638 | 0.881 |
| cusum 30, L=26 | 2.000 | 2.423 | 0.043 | 0.307 | 0.627 | 0.846 |
| cusum 50, L=26, ranked | 2.000 | 1.942 | 0.036 | 0.251 | 0.625 | 0.881 |
| cusum 50, L=8 | 2.000 | 2.481 | 0.046 | 0.251 | 0.615 | 0.872 |
| cusum 30, L=8, ranked | 2.000 | 2.577 | 0.047 | 0.290 | 0.605 | 0.826 |
| cusum 30, L=8 | 2.000 | 2.481 | 0.045 | 0.281 | 0.599 | 0.824 |
| cusum 30, L=26, ranked | 2.000 | 1.923 | 0.036 | 0.275 | 0.597 | 0.832 |
| pool 4, L=8, ranked | 1.994 | 2.173 | 0.044 | 0.229 | 0.584 | 0.880 |
| pool 4, L=26 | 2.000 | 1.596 | 0.031 | 0.197 | 0.571 | 0.886 |
| pool 4, L=26, ranked | 2.000 | 1.558 | 0.029 | 0.199 | 0.569 | 0.884 |
| pool 3, L=8, ranked | 2.000 | 2.077 | 0.040 | 0.223 | 0.566 | 0.863 |
| scan, L=8, ranked | 2.000 | 2.308 | 0.043 | 0.222 | 0.562 | 0.859 |
| pool 2, L=26 | 2.000 | 2.115 | 0.041 | 0.213 | 0.555 | 0.859 |
| pool 3, L=26 | 2.000 | 1.808 | 0.035 | 0.200 | 0.554 | 0.872 |
| scan, L=26 | 2.000 | 1.885 | 0.034 | 0.200 | 0.553 | 0.871 |
| pool 2, L=8, ranked | 2.000 | 2.346 | 0.044 | 0.217 | 0.547 | 0.844 |
| pool 3, L=26, ranked | 2.000 | 1.673 | 0.032 | 0.188 | 0.535 | 0.862 |
| pool 2, L=8 | 2.000 | 2.212 | 0.041 | 0.200 | 0.527 | 0.836 |
| scan, L=26, ranked | 2.000 | 1.519 | 0.028 | 0.182 | 0.527 | 0.861 |
| pool 4, L=8 | 2.000 | 1.692 | 0.033 | 0.184 | 0.526 | 0.860 |
| pool 1, L=26 | 2.000 | 2.115 | 0.041 | 0.219 | 0.523 | 0.798 |
| pool 3, L=8 | 2.000 | 1.692 | 0.032 | 0.186 | 0.520 | 0.844 |
| pool 2, L=26, ranked | 2.000 | 1.654 | 0.031 | 0.186 | 0.516 | 0.840 |
| scan, L=8 | 2.000 | 1.885 | 0.036 | 0.187 | 0.513 | 0.841 |
| pool 1, L=8, ranked | 1.987 | 2.231 | 0.044 | 0.212 | 0.508 | 0.778 |
| pool 1, L=8 | 2.000 | 2.135 | 0.042 | 0.200 | 0.492 | 0.772 |
| pool 1, L=26, ranked | 1.994 | 1.731 | 0.033 | 0.185 | 0.478 | 0.770 |
| current weekly rule | 2.000 | 2.365 | 0.049 | 0.200 | 0.381 | 0.588 |
