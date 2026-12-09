# Robustness checks

## A. SLA breach: stronger baseline and ablation (test period)

| model | roc_auc | pr_auc |
| --- | --- | --- |
| Historical rate lookup (type + descriptor) | 0.628 | 0.365 |
| GB: type, descriptor, place, time only | 0.692 | 0.451 |
| GB: full (+ backlog and nearby open complaints) | 0.703 | 0.455 |

Paired bootstrap (1,000 resamples) of ROC-AUC differences:

| comparison | auc_diff | ci_low | ci_high |
| --- | --- | --- | --- |
| Full GB minus Historical rate lookup (type + descriptor) | 0.075 | 0.069 | 0.081 |
| Full GB minus GB: type, descriptor, place, time only | 0.011 | 0.009 | 0.014 |

Full model by agency:

| agency | n | breach_rate | roc_auc_full_gb |
| --- | --- | --- | --- |
| DEP | 10714 | 0.273 | 0.725 |
| DOT | 13719 | 0.299 | 0.695 |
| DSNY | 19693 | 0.235 | 0.687 |

## B. Duplicate detection inside DEP only

| model | precision | recall | f1 | roc_auc | pr_auc | n_test | base_rate |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Rule: GPS (100 m, 30 days) | 0.438 | 0.737 | 0.550 |  |  | 12840 | 0.164 |
| Rule: GPS + same descriptor | 0.424 | 0.442 | 0.433 |  |  | 12840 | 0.164 |
| Rule: same address | 0.505 | 0.369 | 0.426 |  |  | 12840 | 0.164 |
| GB: location and timing only | 0.486 | 0.583 | 0.530 | 0.805 | 0.490 | 12840 | 0.164 |
| GB: full | 0.753 | 0.673 | 0.710 | 0.941 | 0.803 | 12840 | 0.164 |
