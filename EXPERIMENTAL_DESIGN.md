# Experimental design

## 1. Data

| Source | Use | Kind |
|---|---|---|
| [NYC 311 service requests](https://data.cityofnewyork.us/d/erm2-nwe9), Queens 2025, 185,908 usable complaints | All real-data experiments | Real, public |
| Same, Brooklyn 2025, 216,164 usable complaints | Repeat of every experiment | Real, public |
| NYC Planning community district profiles (ACS 2014–2018), `ml/reference/` | Poverty and population by district | Real, public aggregate |
| [BBMP grievances](https://github.com/Vonter/bbmp-citizen-grievances), Bengaluru 2021–2025, 198 wards, 872,882 complaints | E10 only: it has no closing date | Real, public, ODbL 1.0 |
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
| E10 | Silent wards in Bengaluru | As E6, unchanged, plus the app's own alert rule | As E6, with CI over wards and weeks; results by ward size | Semi-synthetic |
| E11 | Daily review list of 5 to 100 complaints | Lookup, gradient boosting, proposed, random order | Precision; difference from lookup with CI over days | Real |
| E12 | Alert for small wards, for drops lasting 4 weeks | 28 designs and the current rule, at the same alert budget | Drops found within 4 weeks, alerts per week, chance level, CI over wards and weeks | Semi-synthetic |

E1–E8 run with `ml.run_research`, E9 with `ml.run_all`, E10 with `ml.bengaluru`, E11 with `ml.daily` and E12 with `ml.small_wards`.

**E10 protocol.** Fixed before any result was seen: method not retuned, the 198 wards in use in 2021, every full year from 2021 to 2025 reported on its own, 2025 as the
headline because it matches New York, and one check that keeps only the helpline, app and WhatsApp. Wards were redrawn in 2026, so that year is left out.
**E11** was added after the main results, because the older pipeline had shown the lookup ahead in Brooklyn.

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
| E11 precision at 10 a day, proposed vs lookup | 66.1% vs 58.2% | 51.8% vs 65.0% |
| E11 difference, percentage points | +7.9 (+3.9 to +11.6) | −13.1 (−18.6 to −7.9) |
| E11 difference at 100 a day | +6.7 (+5.2 to +8.3) | +3.6 (+1.3 to +6.0) |

**Silent wards in Bengaluru (E10)**

| Year | Median reports per ward-week | False alarms, adjusted vs unadjusted | Difference, percentage points | 50% drops caught, adjusted | App alert: 50% drops caught |
|---|---|---|---|---|---|
| 2021 | 7 | 6.4% vs 6.0% | −1.4 to +2.3 | 33.4% | 18.4% |
| 2022 | 8 | 4.9% vs 6.9% | −4.0 to −0.2 | 36.9% | 20.5% |
| 2023 | 8 | 5.1% vs 5.9% | −2.2 to +0.6 | 38.9% | 21.3% |
| 2024 | 13 | 5.4% vs 11.8% | −10.9 to −2.2 | 47.7% | 23.5% |
| **2025** | 21 | 8.2% vs 12.3% | −9.5 to +1.5 | 52.0% | 38.2% |
| 2025, three resident channels | 16 | 6.6% vs 10.5% | −9.5 to +3.0 | 42.1% | 32.6% |

Ranges are 95% intervals. The unadjusted method catches more drops in some years, but it also raises more false alarms, so those figures are not a like-for-like comparison.

Full tables and figures: `research_results/`.

**Reading them.** The proposed model is better calibrated in both boroughs; its ranking gain is not consistent. Group thresholds did not improve
fairness. At a 20% budget, about half of early alerts are real breaches and 30–34% of breaches are caught. For short daily lists the simple lookup is better in Brooklyn, so the model should
not replace it there without local testing. The silent-ward method is far weaker in Bengaluru than in New York; results by ward size show that low volume is part of the reason.

**An alert for small wards (E12).** The protocol, and then the chosen design, were committed to Git before the 2025 test. Cutoffs came from 2021–2023 and the design
from 2024. It adds up the evidence for a halving of reports over the last 1–4 weeks, against a 26-week baseline that leaves out the newest 4 weeks.

| 2025 test | New alert | Current rule, same budget | Rule the app used |
|---|---|---|---|
| 50% drops found within 4 weeks, all channels | **60.4%** | 51.4% | 47.2% |
| Found by chance, with no drop | 6.7% | 10.6% | 8.7% |
| New alerts a week in 198 wards (budget: 2) | 3.9 | 5.4 | 4.5 |
| Found within the first week | 15.3% | 35.4% | 32.7% |
| Wards expecting 5 to 10 reports a week | 48.4% | 24.5% | 20.2% |
| Resident channels only, 50% drops found | 47.9% | 49.0% | 41.0% |

- Against the rule the app used, the gain is 13.2 points (95% CI 7.6 to 18.8), or 6.9 points (0.4 to 13.6) with resident channels only.
- Against the current rule at the same budget, the gain is 9.0 points (3.1 to 14.7). With resident channels only there is **no gain** (−1.1, −7.9 to +5.6),
  though the new alert raised fewer alerts there (4.3 against 5.8 a week).
- **The workload budget did not hold.** Cutoffs set for 2 alerts a week gave about 4 in 2025, when complaints rose sharply. Holding 2025 to 2 a week, the new alert
  finds 44% of drops and the current rule 25%.
- **The new alert is slower.** In the first week the current rule finds more. At the same planned budget they are level by the third week, and the new one is ahead in the fourth.

## 5. Threats to validity

- **Targets are derived**, not official. Closing a request is not proof of a repair.
- **Duplicates are excluded** from E1 using a label known only after closure. In live use some would be scored.
- **Weak duplicate labels:** in Queens one agency (DEP) applies about 90% of them, so E9 partly learns the agency. `CHECKS.md` repeats it inside DEP, where the
  gap narrows (F1 0.715 vs 0.563).
- **Few districts** (14 and 18), so poverty correlations are weak evidence. Area poverty is from 2014–2018 and says nothing about individuals.
- **Bootstrap intervals** resample complaints as if independent. Complaints cluster in time and place, so real uncertainty is larger.
- **One year**, so seasonal effects and the training period are mixed.
- **E12 drops last exactly 4 weeks and start suddenly.** Slow declines and longer drops were not tested. After 4 weeks a drop begins to lower its own baseline.
- **E12 was tuned and tested in one city** with 198 wards. In a town with few wards, one silent ward distorts the comparison with the others.
- **E10 tests one week at a time.** E12 covers lasting drops. Intake channels also changed between years.
- **E6 cutoffs** target 5% false alarms on training weeks; the later rate was about 7%.

## 6. Work that needs new data

| Experiment | Needed | Minimum design |
|---|---|---|
| Image and text classification | Consented local complaints with photos and checked labels | Three-way comparison; split by time and place; two annotators with agreement reported |
| Repair verification | Before-and-after pairs including failed repairs | Same-place check, then defect still visible; report false approvals first |
| Text-based duplicates | Free-text complaints with duplicate labels | TF-IDF against sentence embeddings, including different wording and languages |
| Officer assignment | Effort and schedule records | Replay, then a staged trial |
| Value of explanations | Officers as participants, ethics approval | Decisions with and without explanations |
| Indian setting beyond E10 | Complaint history **with closing dates**, and ward boundaries, from a municipal partner | Repeat E1–E5 and E7 |

## 7. Reproduce

```bash
pip install -r backend/requirements.txt -r requirements-ml.txt
python -m ml.download_nyc311 --borough QUEENS --out data/nyc311_queens.csv.gz
python -m ml.run_research --data data/nyc311_queens.csv.gz --out results/queens                      # E1–E8
python -m ml.run_all --data data/nyc311_queens.csv.gz --out results/queens_original_protocol         # E9
python -m ml.daily --features results/queens/features_<hash>.pkl --out results/queens                 # E11, after E1–E8
python -m ml.bengaluru --download --data data/bengaluru.csv.gz                                        # E10, pinned version
for y in 2021 2022 2023 2024 2025; do python -m ml.bengaluru --data data/bengaluru.csv.gz --year $y --out results/bengaluru; done
python -m ml.bengaluru --data data/bengaluru.csv.gz --year 2025 --channels resident --report --out results/bengaluru
python -m ml.small_wards --stage select && python -m ml.small_wards --stage test                       # E12
python -m ml.run_research --synthetic --out results/synthetic                                         # pipeline check
```

Seed 42. Library versions are recorded in `summary.json`.
