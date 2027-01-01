# Extra analyses

## Duplicate gain within DEP (95% paired bootstrap CI)

| comparison | f1_learned | f1_rule | diff | ci_low | ci_high | n |
| --- | --- | --- | --- | --- | --- | --- |
| F1(GB full) - F1(GPS rule), DEP test | 0.715 | 0.563 | 0.152 | 0.136 | 0.168 | 12840 |

## Alerts per day (each day, review the k highest-ranked new complaints)

| reviews_per_day | ranking | reviewed | breaches_caught_per_day | precision | share_of_all_breaches | test_days | breaches_per_day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | Gradient boosting | 500 | 3.560 | 0.712 | 0.031 | 100 | 116.480 |
| 5 | Historical-rate lookup | 500 | 3.150 | 0.630 | 0.027 | 100 | 116.480 |
| 5 | Random | 500 | 1.408 | 0.282 | 0.012 | 100 | 116.480 |
| 10 | Gradient boosting | 1000 | 6.250 | 0.625 | 0.054 | 100 | 116.480 |
| 10 | Historical-rate lookup | 1000 | 5.350 | 0.535 | 0.046 | 100 | 116.480 |
| 10 | Random | 1000 | 2.795 | 0.280 | 0.024 | 100 | 116.480 |
| 20 | Gradient boosting | 2000 | 11.470 | 0.574 | 0.098 | 100 | 116.480 |
| 20 | Historical-rate lookup | 2000 | 8.810 | 0.441 | 0.076 | 100 | 116.480 |
| 20 | Random | 2000 | 5.557 | 0.278 | 0.048 | 100 | 116.480 |
| 50 | Gradient boosting | 4971 | 26.100 | 0.525 | 0.224 | 100 | 116.480 |
| 50 | Historical-rate lookup | 4971 | 19.700 | 0.396 | 0.169 | 100 | 116.480 |
| 50 | Random | 4971 | 13.885 | 0.279 | 0.119 | 100 | 116.480 |
| 100 | Gradient boosting | 9921 | 46.900 | 0.473 | 0.403 | 100 | 116.480 |
| 100 | Historical-rate lookup | 9921 | 37.150 | 0.374 | 0.319 | 100 | 116.480 |
| 100 | Random | 9921 | 27.680 | 0.279 | 0.238 | 100 | 116.480 |
