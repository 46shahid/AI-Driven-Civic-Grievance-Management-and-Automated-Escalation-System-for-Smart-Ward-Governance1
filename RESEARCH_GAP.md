# Research gap

## Summary

Most individual parts of this project already exist in the literature. The defensible contribution is **putting them into one audited
workflow, and measuring honestly which parts help**. Statements below that something was "not found" refer to the limited search
described in [LITERATURE_REVIEW.md](LITERATURE_REVIEW.md); they are not claims of being first.

Reference numbers point to that document.

## Feature by feature

| # | Feature | Already established | Potential gap | Status here |
|---|---|---|---|---|
| 1 | Silent-ward detection | Estimating under-reporting after the fact [1–4] | Ongoing alerts for a *change* in reporting, inside the complaint system | In the app; tested on real counts with artificial drops in New York and Bengaluru. Improved for small wards, still misses many drops |
| 2 | Early escalation before a breach | Service-time and case-outcome prediction [9, 10] | Leakage-controlled evaluation as an *alert budget* a team can handle | In the app; evaluated on real data |
| 3 | Semantic and geographic duplicates | Bug-report methods [11, 12] | No public civic benchmark found | Learned location and type model evaluated; text embeddings not tested, as NYC 311 publishes no free text |
| 4 | Fairness-aware prioritisation | Theory and policy studies [8, 13–18] | Fairness audit of breach *alerts* by area | Audited on real data; the tested correction did not help |
| 5 | Image and text classification | Shown for Amsterdam [20] | Indian civic complaints, local languages | Gemini path exists in the app; not evaluated |
| 6 | Before-and-after verification | General change detection [24] | No complaint-linked dataset found | Only photo re-use is detected |
| 7 | SHAP explanations | Standard [26, 27] | Whether explanations help officers decide better | In the app; no user study yet |
| 8 | Officer workload | Operations research [30] | Needs real effort data | Synthetic simulation only |
| 9 | Recurrence prediction | Little found that predicts repeats at one place | Recurrence as a repair-quality signal | Evaluated on real data with a proxy label |
| 10 | Resistance to duplicate inflation | Little found for civic queues | Attack-based testing of priority rules | In the app; tested with simulated attacks |

## Research questions

- **RQ1.** With only information available at submission, how well can SLA breaches be ranked, compared with a historical-rate lookup?
- **RQ2.** Under a fixed alert budget, do districts with different poverty levels get equal early-warning recall? Do group thresholds fix a gap?
- **RQ3.** Can unusual drops in a district's reporting be told apart from citywide changes?
- **RQ4.** How far can repeat submissions push a complaint up the queue under different scoring rules?
- **RQ5.** Can repeat reports after closure be predicted at the time of closure?

## What the evidence supports so far

- **RQ1: yes, moderately.** ROC-AUC 0.709 (Queens) and 0.724 (Brooklyn), against 0.636 and 0.638 for the lookup.
  The proposed model beats plain gradient boosting in Queens and trails it in Brooklyn, so no claim of a better model is justified.
  **For short daily lists the answer depends on the borough.** When staff check 10 complaints a day, 66% of the proposed model's picks run late in Queens against
  58% for the lookup, but 52% against 65% in Brooklyn. The model overtakes the lookup in Brooklyn only at 100 a day. Overall ROC-AUC hides this.
- **RQ2: a gap exists, and the correction failed.** Recall differs by 6.0 and 6.5 points between groups. Equal-recall thresholds learned on
  the validation period did not reduce it on later data. The direction also differs: the highest-poverty group does not have the lowest recall in Brooklyn.
- **RQ3: yes in large New York districts, only partly in Bengaluru wards.** In New York, adjusting for citywide change cut false alarms from about 22–25% to
  about 7%, at similar detection of 50% drops. In Bengaluru the same method caught 33–52% of 50% drops. The adjustment clearly lowered false alarms in 2022 and
  2024, but not in 2021, 2023 or 2025. Low report volume explains part of this: wards expecting under 5 reports a week were almost never caught (4–11%), and those
  expecting 20 or more were caught 64–78% of the time. The drops were artificial in both cities.
  **An alert that adds up evidence over 1–4 weeks helps.** Chosen on 2024 and tested once on 2025, it found 60% of halved wards within 4 weeks, against 47% for the rule the
  app used, with slightly fewer alerts. Against the old rule at an equal planned workload, the gain disappeared when only resident channels were counted.
- **RQ4: partly.** Counting distinct residents removes the gain from one person repeating a complaint. It does not stop someone with many accounts.
- **RQ5: yes, but simple methods do nearly as well.** ROC-AUC 0.759 and 0.733 against 0.753 and 0.727 for a lookup.

## Claims to avoid

- "First" or "novel" for any single component.
- That the app improves fairness. The evidence does not show it.
- That a silent-ward alert proves under-reporting, or that no alert means reporting is normal.
- That the silent-ward alert is reliable at Indian ward scale. The improved one still missed 4 in 10 halved wards.
- That cumulative (CUSUM-type) tests are new. They are standard in process monitoring and disease surveillance.
- That the breach model beats a simple lookup for short review lists.
- That New York results carry over to Indian wards. The one that could be tested did not carry over fully.
- Any accuracy figure for image analysis, repair verification or officer assignment.
