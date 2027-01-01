# Proposed methodology

**Equity-aware predictive grievance management with multimodal AI and adaptive escalation**

## 1. Framework

```
 Report (text, photo, place)
   │
   ├─ A. Understand    category, severity, safety            Gemini or keyword rules
   ├─ B. Consolidate   duplicates; distinct residents        TF-IDF + distance; saturating count
   ├─ C. Predict       breach risk, calibrated, explained    gradient boosting + Shapley values
   ├─ D. Act           priority, assignment, early warning   weighted score; alert threshold
   └─ E. Close         evidence re-use check, citizen confirms or reopens
                              │
 Monitoring ◄─────────────────┘
   ├─ F. Silent wards  reporting below expectation
   └─ G. Equity audit  outcomes and alert quality by area
```

People stay in charge: a prediction can notify a department head, and cannot close, reject or lower the priority of a complaint.

## 2. Breach prediction (C)

**Target.** For complaint type *k*, the SLA target is the 75th percentile of resolution time among complaints closed before the training
cutoff, limited to 6–720 hours. A complaint breaches if it is not closed by creation time plus target. These are derived targets, not official ones.

**Label maturity.** A complaint enters a period only if creation time + target ≤ the end of that period. Its outcome was then really known.

**Features.** Type, descriptor, agency, district, place, time of report, open backlog, recent volume, and nearby open complaints, all at creation time.

**Model.** Histogram gradient boosting on cross-fitted target encodings. Encoding makes every input numeric, so exact TreeSHAP applies.
Isotonic regression fitted on the validation period calibrates the output.

## 3. Equity (D, G)

Let *g* be the poverty tertile of a complaint's district and *B* the share of complaints that can be reviewed early.

- **Audit:** recall, false-positive rate, precision and calibration error for each *g*.
- **Intervention tested:** thresholds *t_g* such that recall is equal across *g* on validation data, with the total alert share equal to *B*.
- **Poverty is never a model input.** It is used only to audit and to set thresholds.

The intervention did not reduce the gap on later data, so it is **not** used in the app. Next candidates are periodic re-estimation, shrinking
group thresholds towards the common one, and reserving part of the alert budget.

## 4. Silent wards (F)

For ward *d* and week *w*, with the other wards as *−d*:

```
expected(d, w) = mean(count_d over the previous 8 weeks) × count_−d(w) / mean(count_−d over the previous 8 weeks)
p = P(NegBin(mean = expected, dispersion = α_d) ≤ observed)
```

The ratio removes effects that hit everyone, such as holidays. With less than 48 weeks of history, the app raises a signal at p < 0.01 and only if at least 5 reports were expected.
The response should be outreach. A drop may also mean that the problem was fixed.

**Limit at ward scale.** In Bengaluru this alert caught only 18–38% of weeks with halved reporting, because many wards expect few reports.

**Sustained alert.** With 48 or more full weeks of history, the app uses this instead. The baseline is the 26 weeks that end 4 weeks ago, and the dispersion α is the mean of the
ward's own estimate and the citywide one.

```
LLR(d, w) = log P(observed | 0.5 × expected, α) − log P(observed | expected, α)
E(d, w)   = max over j = 1..4 of the sum of LLR over the last j weeks
alert if E(d, w) ≥ 2.945
```

The cutoff was set on Bengaluru 2021–2024. In the 2025 test it found 60% of halved wards within 4 weeks, against 47% for the weekly rule. It is slower in the first week, raised about
4 alerts a week instead of the planned 2, and showed a smaller gain when only resident channels were counted. Another city should set its own cutoff.

## 5. Inflation-resistant recurrence (B)

With *n* other residents reporting the same issue nearby: `recurrence(n) = 1 − 0.7·exp(−0.45·n)`.

It equals the previous rule at n = 0, is close to it at n = 1, rises with each resident, and levels off. Repeat submissions by one account add nothing.

## 6. Explanation (C)

- **Research:** TreeSHAP on the proposed model, with the additivity error reported.
- **App:** exact Shapley values over all 2¹⁰ feature sets against 30 past complaints, shown in probability points.

Both explain the model's output. They do not show what caused a delay.

## 7. Evidence and repair verification (E)

**Now:** a 64-bit difference hash finds evidence photos that match the citizen's photo or earlier evidence.

**Planned:** (1) check that both photos show the same place; (2) detect whether the reported defect is still visible; (3) send uncertain cases to a person.
This needs consented, labelled before-and-after pairs.

## 8. Multimodal classification (A)

**Now:** in live mode, Gemini receives the photo and text together. Its accuracy has not been measured.

**Planned:** compare text only, image only and late fusion on a labelled local dataset, with faces and number plates blurred before storage.

## 9. Officer assignment (D)

The app assigns the officer with the fewest open complaints. A synthetic simulation suggests that weighting by expected effort helps a little;
that needs real effort records before it should change the app.

## 10. Privacy

- Public 311 data has no reporter identity. Row-level files stay in `data/` and `results/`, which Git ignores.
  One older file, `results_queens/features.pkl`, holds row-level public data and is already in the history.
- The Bengaluru file contains staff names and remarks. The pipeline never reads those columns, and the file is not committed.
- Equity groups describe districts, not people.
- The map endpoint returns no citizen details, and detail pages are limited to the people involved.
- Photos may show people or vehicles. Blur them before using any for research.
