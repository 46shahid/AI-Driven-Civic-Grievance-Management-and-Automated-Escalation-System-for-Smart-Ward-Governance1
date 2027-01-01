# Robustness checks

## A. SLA breach: stronger baseline and ablation (test period)

| model | roc_auc | pr_auc |
| --- | --- | --- |
| Historical rate lookup (type + descriptor) | 0.631 | 0.399 |
| GB: type, descriptor, place, time only | 0.709 | 0.416 |
| GB: full (+ backlog and nearby open complaints) | 0.722 | 0.419 |

Paired bootstrap (1,000 resamples) of ROC-AUC differences:

| comparison | auc_diff | ci_low | ci_high |
| --- | --- | --- | --- |
| Full GB minus Historical rate lookup (type + descriptor) | 0.091 | 0.086 | 0.097 |
| Full GB minus GB: type, descriptor, place, time only | 0.014 | 0.012 | 0.016 |

Full model by agency:

| agency | n | breach_rate | roc_auc_full_gb |
| --- | --- | --- | --- |
| DEP | 12147 | 0.385 | 0.745 |
| DOT | 13784 | 0.282 | 0.755 |
| DSNY | 26080 | 0.210 | 0.708 |

## B. Duplicate detection inside DEP only

| model | precision | recall | f1 | roc_auc | pr_auc | n_test | base_rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Rule: GPS (100 m, 30 days) | 0.408 | 0.712 | 0.519 |  |  | 14124 | 0.139 |
| Rule: GPS + same descriptor | 0.420 | 0.463 | 0.441 |  |  | 14124 | 0.139 |
| Rule: same address | 0.528 | 0.409 | 0.461 |  |  | 14124 | 0.139 |
| GB: location and timing only | 0.476 | 0.637 | 0.545 | 0.828 | 0.503 | 14124 | 0.139 |
| GB: full | 0.679 | 0.631 | 0.655 | 0.917 | 0.709 | 14124 | 0.139 |
