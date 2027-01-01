# Daily review list (real data)

Each test day, staff check the k complaints ranked riskiest at submission. `precision` is the share that really ran late.
`precision_minus_lookup` has a 95% bootstrap interval over days. Ties are averaged exactly. Overall late rate 0.310.

| reviews_per_day | ranking | precision | breaches_caught_per_day | share_of_all_breaches | precision_minus_lookup | ci_low | ci_high | test_days |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | Historical-rate lookup | 0.699 | 3.496 | 0.021 | 0.000 | 0.000 | 0.000 | 99 |
| 5 | Gradient boosting | 0.624 | 3.121 | 0.019 | -0.075 | -0.141 | -0.009 | 99 |
| 5 | Proposed model | 0.582 | 2.909 | 0.018 | -0.117 | -0.180 | -0.058 | 99 |
| 5 | Random order | 0.327 | 1.636 | 0.010 | -0.372 | -0.415 | -0.330 | 99 |
| 10 | Historical-rate lookup | 0.650 | 6.495 | 0.040 | 0.000 | 0.000 | 0.000 | 99 |
| 10 | Gradient boosting | 0.575 | 5.747 | 0.035 | -0.075 | -0.129 | -0.020 | 99 |
| 10 | Proposed model | 0.518 | 5.182 | 0.032 | -0.131 | -0.186 | -0.079 | 99 |
| 10 | Random order | 0.327 | 3.271 | 0.020 | -0.322 | -0.356 | -0.291 | 99 |
| 20 | Historical-rate lookup | 0.605 | 12.093 | 0.074 | 0.000 | 0.000 | 0.000 | 99 |
| 20 | Gradient boosting | 0.531 | 10.626 | 0.065 | -0.073 | -0.120 | -0.027 | 99 |
| 20 | Proposed model | 0.465 | 9.293 | 0.057 | -0.140 | -0.186 | -0.094 | 99 |
| 20 | Random order | 0.327 | 6.542 | 0.040 | -0.278 | -0.309 | -0.248 | 99 |
| 50 | Historical-rate lookup | 0.508 | 25.388 | 0.156 | 0.000 | 0.000 | 0.000 | 99 |
| 50 | Gradient boosting | 0.499 | 24.939 | 0.153 | -0.009 | -0.044 | 0.024 | 99 |
| 50 | Proposed model | 0.484 | 24.212 | 0.149 | -0.024 | -0.057 | 0.010 | 99 |
| 50 | Random order | 0.327 | 16.355 | 0.100 | -0.181 | -0.203 | -0.159 | 99 |
| 100 | Historical-rate lookup | 0.469 | 46.939 | 0.288 | 0.000 | 0.000 | 0.000 | 99 |
| 100 | Gradient boosting | 0.522 | 52.162 | 0.320 | 0.052 | 0.027 | 0.076 | 99 |
| 100 | Proposed model | 0.505 | 50.545 | 0.310 | 0.036 | 0.013 | 0.060 | 99 |
| 100 | Random order | 0.327 | 32.710 | 0.201 | -0.142 | -0.161 | -0.124 | 99 |
