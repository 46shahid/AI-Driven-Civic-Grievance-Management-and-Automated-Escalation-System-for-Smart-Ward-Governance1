# Extra analyses

## Duplicate gain within DEP (95% paired bootstrap CI)

| comparison | f1_learned | f1_rule | diff | ci_low | ci_high | n |
| --- | --- | --- | --- | --- | --- | --- |
| F1(GB full) - F1(GPS rule), DEP test | 0.655 | 0.519 | 0.136 | 0.123 | 0.148 | 14124 |

## Alerts per day (each day, review the k highest-ranked new complaints)

| reviews_per_day | ranking | reviewed | breaches_caught_per_day | precision | share_of_all_breaches | test_days | breaches_per_day |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | Gradient boosting | 495 | 2.253 | 0.451 | 0.016 | 99 | 141.848 |
| 5 | Historical-rate lookup | 495 | 3.394 | 0.679 | 0.024 | 99 | 141.848 |
| 5 | Random | 495 | 1.439 | 0.288 | 0.010 | 99 | 141.848 |
| 10 | Gradient boosting | 990 | 4.131 | 0.413 | 0.029 | 99 | 141.848 |
| 10 | Historical-rate lookup | 990 | 6.394 | 0.639 | 0.045 | 99 | 141.848 |
| 10 | Random | 990 | 2.865 | 0.286 | 0.020 | 99 | 141.848 |
| 20 | Gradient boosting | 1980 | 8.020 | 0.401 | 0.057 | 99 | 141.848 |
| 20 | Historical-rate lookup | 1980 | 11.465 | 0.573 | 0.081 | 99 | 141.848 |
| 20 | Random | 1980 | 5.712 | 0.286 | 0.040 | 99 | 141.848 |
| 50 | Gradient boosting | 4950 | 20.747 | 0.415 | 0.146 | 99 | 141.848 |
| 50 | Historical-rate lookup | 4950 | 24.768 | 0.495 | 0.175 | 99 | 141.848 |
| 50 | Random | 4950 | 14.282 | 0.286 | 0.101 | 99 | 141.848 |
| 100 | Gradient boosting | 9900 | 44.424 | 0.444 | 0.313 | 99 | 141.848 |
| 100 | Historical-rate lookup | 9900 | 44.253 | 0.443 | 0.312 | 99 | 141.848 |
| 100 | Random | 9900 | 28.556 | 0.286 | 0.201 | 99 | 141.848 |
