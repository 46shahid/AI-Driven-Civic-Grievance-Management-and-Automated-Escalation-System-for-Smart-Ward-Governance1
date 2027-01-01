# Experimental design

## 1. Data

| Source | Use | Kind |
|---|---|---|
| [NYC 311 service requests](https://data.cityofnewyork.us/d/erm2-nwe9), Queens 2025, 185,908 usable complaints | All real-data experiments | Real, public |
| Same, Brooklyn 2025, 216,164 usable complaints | Repeat of every experiment | Real, public |
| NYC Planning community district profiles (ACS 2014–2018), `ml/reference/` | Poverty and population by district | Real, public aggregate |
| `ml/synthetic.py` | Tests only | **Synthetic** |

Agencies: transport (DOT), sanitation (DSNY) and environment (DEP). Downloaded 1 January 2027; file hashes are in each `summary.json`.
Live data can change, so a later download may not match these hashes.

**Kinds of evidence.** *Real*: real inputs and real outcomes. *Semi-synthetic*: real data with a simulated change. *Synthetic*: everything invented.
Reports label each section.

## 2. Preventing leakage

| Risk | Control |
|---|---|
| Training on the future | Split by creation time: 60% train, 15% validation, 25% test |
| Labels decided after the cutoff | A row is used only if its deadline fell inside its own period |
| Targets and encodings that see test data | Computed from training data; encodings are cross-fitted |
| Features using later events | Only earlier complaints and closures; checked by test |
| Recurrence labels crossing the split | 30-day gap between periods |
| Tuning on the test period | Thresholds and calibration use validation only; model settings were fixed in advance |

Automated tests change the "future" and confirm that training data stays the same.

## 3. Experiments

| ID | Question | Compared | Measures | Evidence |
|---|---|---|---|---|
| E1 | Breach prediction | Majority, historical rate, logistic regression, gradient boosting, proposed (with and without calibration) | ROC-AUC with 95% CI, PR-AUC, precision, recall, F1, Brier, calibration error, confusion matrix | Real |
| E2 | Which inputs matter | Remove one feature group at a time | Change in ROC-AUC, paired bootstrap CI | Real |
| E3 | Fairness at a 20% alert budget | One threshold, equal-recall thresholds | Recall gap with CI; recall, FPR, precision, calibration error by group | Real |
| E4 | Explanation | TreeSHAP | Mean absolute SHAP; additivity error | Real |
| E5 | Recurrence in 50 m and 30 days | Lookup, logistic regression, gradient boosting | As E1 | Real, proxy label |
| E6 | Silent districts | Adjusted tail test, unadjusted tail test, fixed rule | False alarms; detection of 30, 50 and 70% drops | Semi-synthetic |
| E7 | Duplicate inflation | Raw, capped and distinct-resident counts | Queue percentile gained | Semi-synthetic |
| E8 | Officer assignment | Round robin, fewest open, least expected effort | Late share, workload spread, 40 runs | Synthetic |
| E9 | Duplicate detection | Three rules, logistic regression, gradient boosting | As E1 | Real, weak labels |

E1–E8 run with `ml.run_research`; E9 with `ml.run_all`.

## 4. Main results

| Measure | Queens | Brooklyn |
|---|---|---|
| E1 historical-rate lookup, ROC-AUC | 0.636 (0.630–0.641) | 0.638 (0.633–0.643) |
| E1 gradient boosting, ROC-AUC | 0.698 (0.692–0.703) | 0.731 (0.726–0.735) |
| E1 proposed, ROC-AUC | 0.709 (0.704–0.714) | 0.724 (0.720–0.729) |
| E1 proposed, F1 | 0.518 | 0.565 |
| E1 calibration error, gradient boosting → proposed | 0.073 → 0.040 | 0.070 → 0.016 |
| E3 recall gap, one threshold | 0.060 (0.040–0.081) | 0.065 (0.046–0.082) |
| E3 change with equal-recall thresholds | +0.018 (−0.021 to +0.057) | −0.003 (−0.008 to +0.003) |
| E5 gradient boosting vs lookup, ROC-AUC | 0.759 vs 0.753 | 0.733 vs 0.727 |
| E6 false alarms, adjusted vs unadjusted | 7.5% vs 24.5% | 7.1% vs 21.7% |
| E6 detection of a 50% drop, adjusted | 98.7% | 99.8% |
| E9 gradient boosting vs GPS rule, F1 | 0.682 vs 0.270 | 0.652 vs 0.193 |

Full tables and figures: `research_results/`.

**Reading them.** The proposed model is better calibrated in both boroughs; its ranking gain is not consistent. Group thresholds did not improve
fairness. At a 20% budget, about half of early alerts are real breaches and 30–34% of breaches are caught. All of this is for New York.

## 5. Threats to validity

- **Targets are derived**, not official. Closing a request is not proof of a repair.
- **Duplicates are excluded** from E1 using a label known only after closure. In live use some would be scored.
- **Weak duplicate labels:** in Queens one agency (DEP) applies about 90% of them, so E9 partly learns the agency. `CHECKS.md` repeats it inside DEP, where the
  gap narrows (F1 0.715 vs 0.563).
- **Few districts** (14 and 18), so poverty correlations are weak evidence. Area poverty is from 2014–2018 and says nothing about individuals.
- **Bootstrap intervals** resample complaints as if independent. Complaints cluster in time and place, so real uncertainty is larger.
- **One year**, so seasonal effects and the training period are mixed.
- **E6 cutoffs** target 5% false alarms on training weeks; the later rate was about 7%.

## 6. Work that needs new data

| Experiment | Needed | Minimum design |
|---|---|---|
| Image and text classification | Consented local complaints with photos and checked labels | Three-way comparison; split by time and place; two annotators with agreement reported |
| Repair verification | Before-and-after pairs including failed repairs | Same-place check, then defect still visible; report false approvals first |
| Text-based duplicates | Free-text complaints with duplicate labels | TF-IDF against sentence embeddings, including different wording and languages |
| Officer assignment | Effort and schedule records | Replay, then a staged trial |
| Value of explanations | Officers as participants, ethics approval | Decisions with and without explanations |
| Indian setting | Ward boundaries and complaint history from a municipal partner | Repeat E1–E7 |

## 7. Reproduce

```bash
pip install -r backend/requirements.txt -r requirements-ml.txt
python -m ml.download_nyc311 --borough QUEENS --out data/nyc311_queens.csv.gz
python -m ml.run_research --data data/nyc311_queens.csv.gz --out results/queens                      # E1–E8
python -m ml.run_all --data data/nyc311_queens.csv.gz --out results/queens_original_protocol         # E9
python -m ml.run_research --synthetic --out results/synthetic                                         # pipeline check
```

Seed 42. Library versions are recorded in `summary.json`.
