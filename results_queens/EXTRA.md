# Extra analyses

## Duplicate gain within DEP (95% paired bootstrap CI)

| comparison | f1_learned | f1_rule | diff | ci_low | ci_high | n |
| --- | --- | --- | --- | --- | --- | --- |
| F1(GB full) - F1(GPS rule), DEP test | 0.710 | 0.550 | 0.161 | 0.147 | 0.176 | 12840 |

## Alerts per day (each day, review the k highest-ranked new complaints)

| reviews_per_day | ranking | reviewed | breaches_caught_per_day | precision | share_of_all_breaches | test_days | breaches_per_day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | Gradient boosting | 500 | 3.420 | 0.684 | 0.029 | 100 | 116.440 |
| 5 | Historical-rate lookup | 500 | 3.070 | 0.614 | 0.026 | 100 | 116.440 |
| 5 | Random | 500 | 1.410 | 0.282 | 0.012 | 100 | 116.440 |
| 10 | Gradient boosting | 1000 | 5.850 | 0.585 | 0.050 | 100 | 116.440 |
| 10 | Historical-rate lookup | 1000 | 5.190 | 0.519 | 0.045 | 100 | 116.440 |
| 10 | Random | 1000 | 2.796 | 0.280 | 0.024 | 100 | 116.440 |
| 20 | Gradient boosting | 2000 | 10.680 | 0.534 | 0.092 | 100 | 116.440 |
| 20 | Historical-rate lookup | 2000 | 8.800 | 0.440 | 0.076 | 100 | 116.440 |
| 20 | Random | 2000 | 5.556 | 0.278 | 0.048 | 100 | 116.440 |
| 50 | Gradient boosting | 4971 | 24.600 | 0.495 | 0.211 | 100 | 116.440 |
| 50 | Historical-rate lookup | 4971 | 19.640 | 0.395 | 0.169 | 100 | 116.440 |
| 50 | Random | 4971 | 13.878 | 0.279 | 0.119 | 100 | 116.440 |
| 100 | Gradient boosting | 9921 | 45.830 | 0.462 | 0.394 | 100 | 116.440 |
| 100 | Historical-rate lookup | 9921 | 37.010 | 0.373 | 0.318 | 100 | 116.440 |
| 100 | Random | 9921 | 27.667 | 0.279 | 0.238 | 100 | 116.440 |
