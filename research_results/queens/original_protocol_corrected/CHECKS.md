# Robustness checks

## A. SLA breach: stronger baseline and ablation (test period)

| model | roc_auc | pr_auc |
| --- | --- | --- |
| Historical rate lookup (type + descriptor) | 0.628 | 0.366 |
| GB: type, descriptor, place, time only | 0.694 | 0.451 |
| GB: full (+ backlog and nearby open complaints) | 0.709 | 0.474 |

Paired bootstrap (1,000 resamples) of ROC-AUC differences:

| comparison | auc_diff | ci_low | ci_high |
| --- | --- | --- | --- |
| Full GB minus Historical rate lookup (type + descriptor) | 0.081 | 0.075 | 0.086 |
| Full GB minus GB: type, descriptor, place, time only | 0.015 | 0.012 | 0.017 |

Full model by agency:

| agency | n | breach_rate | roc_auc_full_gb |
| --- | --- | --- | --- |
| DEP | 10715 | 0.273 | 0.736 |
| DOT | 13722 | 0.299 | 0.709 |
| DSNY | 19693 | 0.235 | 0.684 |

## B. Duplicate detection inside DEP only

| model | precision | recall | f1 | roc_auc | pr_auc | n_test | base_rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Rule: GPS (100 m, 30 days) | 0.464 | 0.714 | 0.563 |  |  | 12840 | 0.164 |
| Rule: GPS + same descriptor | 0.439 | 0.441 | 0.440 |  |  | 12840 | 0.164 |
| Rule: same address | 0.509 | 0.359 | 0.421 |  |  | 12840 | 0.164 |
| GB: location and timing only | 0.501 | 0.640 | 0.562 | 0.836 | 0.565 | 12840 | 0.164 |
| GB: full | 0.777 | 0.662 | 0.715 | 0.936 | 0.805 | 12840 | 0.164 |
