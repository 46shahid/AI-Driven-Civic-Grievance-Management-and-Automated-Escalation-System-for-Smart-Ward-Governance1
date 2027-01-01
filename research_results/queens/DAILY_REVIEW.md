# Daily review list (real data)

Each test day, staff check the k complaints ranked riskiest at submission. `precision` is the share that really ran late.
`precision_minus_lookup` has a 95% bootstrap interval over days. Ties are averaged exactly. Overall late rate 0.283.

| reviews_per_day | ranking | precision | breaches_caught_per_day | share_of_all_breaches | precision_minus_lookup | ci_low | ci_high | test_days |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 5 | Historical-rate lookup | 0.655 | 3.273 | 0.026 | 0.000 | 0.000 | 0.000 | 100 |
| 5 | Gradient boosting | 0.708 | 3.540 | 0.028 | 0.053 | -0.007 | 0.115 | 100 |
| 5 | Proposed model | 0.750 | 3.750 | 0.030 | 0.095 | 0.049 | 0.143 | 100 |
| 5 | Random order | 0.299 | 1.494 | 0.012 | -0.356 | -0.402 | -0.312 | 100 |
| 10 | Historical-rate lookup | 0.582 | 5.822 | 0.047 | 0.000 | 0.000 | 0.000 | 100 |
| 10 | Gradient boosting | 0.622 | 6.220 | 0.050 | 0.040 | -0.011 | 0.087 | 100 |
| 10 | Proposed model | 0.661 | 6.610 | 0.053 | 0.079 | 0.039 | 0.116 | 100 |
| 10 | Random order | 0.299 | 2.988 | 0.024 | -0.283 | -0.322 | -0.246 | 100 |
| 20 | Historical-rate lookup | 0.483 | 9.652 | 0.077 | 0.000 | 0.000 | 0.000 | 100 |
| 20 | Gradient boosting | 0.590 | 11.790 | 0.094 | 0.107 | 0.068 | 0.148 | 100 |
| 20 | Proposed model | 0.610 | 12.190 | 0.097 | 0.127 | 0.095 | 0.162 | 100 |
| 20 | Random order | 0.299 | 5.976 | 0.048 | -0.184 | -0.215 | -0.152 | 100 |
| 50 | Historical-rate lookup | 0.438 | 21.765 | 0.174 | 0.000 | 0.000 | 0.000 | 100 |
| 50 | Gradient boosting | 0.557 | 27.690 | 0.221 | 0.119 | 0.094 | 0.146 | 100 |
| 50 | Proposed model | 0.543 | 27.010 | 0.216 | 0.106 | 0.084 | 0.128 | 100 |
| 50 | Random order | 0.299 | 14.843 | 0.119 | -0.139 | -0.159 | -0.119 | 100 |
| 100 | Historical-rate lookup | 0.411 | 40.803 | 0.326 | 0.000 | 0.000 | 0.000 | 100 |
| 100 | Gradient boosting | 0.488 | 48.390 | 0.387 | 0.076 | 0.061 | 0.093 | 100 |
| 100 | Proposed model | 0.478 | 47.420 | 0.379 | 0.067 | 0.052 | 0.083 | 100 |
| 100 | Random order | 0.299 | 29.615 | 0.237 | -0.113 | -0.126 | -0.099 | 100 |
