# Literature review

## How this review was done

Searches were run on the open web on 1 January 2027, and bibliographic details were checked against Crossref and arXiv. For most
papers only the **abstract and metadata** were read, not the full text. Read the full paper before citing a detailed claim.
This is a focused review and not a systematic one: paywalled databases such as Scopus and IEEE Xplore were not searched.

## 1. Who reports, and who stays silent

- Kontokosta, Hong and Korsberg [1] and Kontokosta and Hong [2] study how the tendency to complain varies with the
  socio-economic make-up of an area, in New York and Kansas City, and argue that decisions built on complaint data inherit that bias.
- Liu, Bhandaram and Garg [3] separate "fewer incidents" from "less reporting" without ground truth, using the rate of duplicate
  reports about the same incident. They find substantial spatial and socio-economic differences in New York and Chicago.
- Boxer et al. [4] estimate reporting bias in 311 data statistically.
- White and Trump [5], Clark, Brudney and Jang [6] and O'Brien, Sampson and Winship [7] examine what 311 data can and cannot measure.

**Relevance:** under-reporting is well studied for US cities after the fact. Our silent-ward check is a simpler, ongoing monitor of
*change* in a ward's reporting. It does not estimate the true level of under-reporting as [3] does.

## 2. Service targets, response time and early escalation

- Liu and Garg [8] design service-level agreements under equity and efficiency goals with a queueing model, using New York data.
- Asif et al. [9] predict municipal service time with a multi-view spatial-temporal-type model.
- Teinemaa et al. [10] review outcome-oriented predictive process monitoring, the general problem of predicting early whether a
  running case will end badly. SLA-breach prediction is one instance.

**Relevance:** predicting service time, and predicting case outcomes, are both established. Breach prediction alone is not new.

## 3. Duplicate detection

- Work on duplicate reports is most developed for software bugs. Jahan and Rahman [11] show that common techniques do worse when
  duplicates use different words. Sentence-BERT [12] gives sentence embeddings suited to such comparisons.
- In 311 research, duplicates appear mainly as a *signal* of reporting rates [3].

**Relevance:** we did not find a published benchmark for semantic plus geographic duplicate detection of civic complaints.

## 4. Fairness in public-sector prediction

- Hardt, Price and Srebro [13] define equality of opportunity (equal recall across groups) and a post-processing method.
- Chouldechova [14] and Kleinberg, Mullainathan and Raghavan [15] show that common fairness goals conflict when base rates differ.
- Obermeyer et al. [16] show how a convenient proxy label can build in bias.
- Rodolfa, Lamba and Ghani [17] find small fairness-accuracy trade-offs in several public-policy problems.
- Singh et al. [18] study fairness in food-inspection scheduling. Aldridge et al. [19] propose equity-centred reinforcement learning for
  intake of New York building complaints.

## 5. Images and text together

- Sukel, Rudinac and Worring [20] classify citizen reports from Amsterdam with text, images, time and place; combining modalities works best.
- Kumar et al. [21] describe civic-issue images as scene graphs; Vrabie [22] studies image analysis in e-government.
- RDD2022 [23] offers 47,420 annotated road images from six countries including India. It has road damage only, and no complaint text.

## 6. Verifying repairs

- ViewDelta [24] detects changes between two views under a text prompt. RoadBench [25] pairs road images with text.
- We found no public dataset of before-and-after photos linked to civic complaints.

## 7. Explanation, calibration and assignment

- SHAP [26] and TreeSHAP [27] attribute a prediction to its inputs. They explain the *model* and not the cause of a delay.
- Niculescu-Mizil and Caruana [28] and Guo et al. [29] show why predicted probabilities need calibration checks.
- Stratman, Boutilier and Albert [30] combine prediction with optimisation to assign workers.

## 8. Practice in India

The national grievance portal CPGRAMS reports using AI and machine learning for analysis of grievances [31]. Sources we found are official
or promotional; we did not find a peer-reviewed evaluation of ward-level escalation in India.

Public complaint records do exist for Bengaluru: about 1.3 million BBMP grievances since 2020, with ward, category, status and some citizen ratings, but no closing date [32].
We use them to test the silent-ward method.

## References

1. C. Kontokosta, B. Hong, K. Korsberg. Equity in 311 Reporting: Understanding Socio-Spatial Differentials in the Propensity to Complain. 2017. [arXiv:1710.02452](https://arxiv.org/abs/1710.02452)
2. C. E. Kontokosta, B. Hong. Bias in smart city governance. *Sustainable Cities and Society* 64, 102503, 2021. [doi:10.1016/j.scs.2020.102503](https://doi.org/10.1016/j.scs.2020.102503)
3. Z. Liu, U. Bhandaram, N. Garg. Quantifying spatial under-reporting disparities in resident crowdsourcing. *Nature Computational Science* 4, 57–65, 2024. [doi:10.1038/s43588-023-00572-6](https://doi.org/10.1038/s43588-023-00572-6)
4. Boxer, Hong, Kontokosta, Neill. Estimating reporting bias in 311 complaint data. *Annals of Applied Statistics* 19, 1691–1713, 2025. [doi:10.1214/24-aoas2003](https://doi.org/10.1214/24-aoas2003)
5. White, Trump. The Promises and Pitfalls of 311 Data. *Urban Affairs Review* 54, 794–823 (online 2016). [doi:10.1177/1078087416673202](https://doi.org/10.1177/1078087416673202)
6. Clark, Brudney, Jang. Coproduction of Government Services and the New Information Technology. *Public Administration Review* 73, 687–701, 2013. [doi:10.1111/puar.12092](https://doi.org/10.1111/puar.12092)
7. O'Brien, Sampson, Winship. Ecometrics in the Age of Big Data. *Sociological Methodology* 45, 101–147, 2015. [doi:10.1177/0081175015576601](https://doi.org/10.1177/0081175015576601)
8. Z. Liu, N. Garg. Redesigning Service Level Agreements: Equity and Efficiency in City Government Operations. 2024. [arXiv:2410.14825](https://arxiv.org/abs/2410.14825)
9. N. Asif et al. MuST2-Learn: Multi-view Spatial-Temporal-Type Learning for Heterogeneous Municipal Service Time Estimation. 2025. [arXiv:2508.16503](https://arxiv.org/abs/2508.16503)
10. Teinemaa, Dumas, La Rosa, Maggi. Outcome-Oriented Predictive Process Monitoring. *ACM TKDD* 13, 1–57, 2019. [doi:10.1145/3301300](https://doi.org/10.1145/3301300)
11. S. Jahan, M. M. Rahman. Towards Understanding the Impacts of Textual Dissimilarity on Duplicate Bug Report Detection. *SANER* 2023, 25–36. [doi:10.1109/saner56733.2023.00013](https://doi.org/10.1109/saner56733.2023.00013)
12. N. Reimers, I. Gurevych. Sentence-BERT. 2019. [arXiv:1908.10084](https://arxiv.org/abs/1908.10084)
13. M. Hardt, E. Price, N. Srebro. Equality of Opportunity in Supervised Learning. 2016. [arXiv:1610.02413](https://arxiv.org/abs/1610.02413)
14. Chouldechova. Fair Prediction with Disparate Impact. *Big Data* 5, 153–163, 2017. [doi:10.1089/big.2016.0047](https://doi.org/10.1089/big.2016.0047)
15. J. Kleinberg, S. Mullainathan, M. Raghavan. Inherent Trade-Offs in the Fair Determination of Risk Scores. 2016. [arXiv:1609.05807](https://arxiv.org/abs/1609.05807)
16. Obermeyer, Powers, Vogeli, Mullainathan. Dissecting racial bias in an algorithm used to manage the health of populations. *Science* 366, 447–453, 2019. [doi:10.1126/science.aax2342](https://doi.org/10.1126/science.aax2342)
17. K. T. Rodolfa, H. Lamba, R. Ghani. Empirical observation of negligible fairness–accuracy trade-offs in machine learning for public policy. *Nature Machine Intelligence* 3, 896–904, 2021. [doi:10.1038/s42256-021-00396-x](https://doi.org/10.1038/s42256-021-00396-x)
18. Singh, Shah, Kanich, Kash. Fair Decision-Making for Food Inspections. *EAAMO* 2022, 1–11. [doi:10.1145/3551624.3555289](https://doi.org/10.1145/3551624.3555289)
19. I. Aldridge et al. Scaling the Queue: Reinforcement Learning for Equitable Call Classification Capacity in NYC Municipal Complaint Systems. 2026. [arXiv:2605.06482](https://arxiv.org/abs/2605.06482)
20. M. Sukel, S. Rudinac, M. Worring. Multimodal Classification of Urban Micro-Events. *ACM Multimedia* 2019, 1455–1463. [doi:10.1145/3343031.3350967](https://doi.org/10.1145/3343031.3350967)
21. S. Kumar, S. Atreja, A. Singh, M. Jain. Adversarial Adaptation of Scene Graph Models for Understanding Civic Issues. 2019. [arXiv:1901.10124](https://arxiv.org/abs/1901.10124)
22. C. Vrabie. Improving municipal responsiveness through AI-powered image analysis in E-Government. 2025. [arXiv:2504.08972](https://arxiv.org/abs/2504.08972)
23. D. Arya et al. RDD2022: A multi-national image dataset for automatic road damage detection. *Geoscience Data Journal*, 2024. [doi:10.1002/gdj3.260](https://doi.org/10.1002/gdj3.260)
24. S. Varghese, J. Gao, V. Hoskere. ViewDelta: Scaling Scene Change Detection through Text-Conditioning. 2024. [arXiv:2412.07612](https://arxiv.org/abs/2412.07612)
25. X. Xiao et al. RoadBench: A Vision-Language Foundation Model and Benchmark for Road Damage Understanding. 2025. [arXiv:2507.17353](https://arxiv.org/abs/2507.17353)
26. S. Lundberg, S.-I. Lee. A Unified Approach to Interpreting Model Predictions. 2017. [arXiv:1705.07874](https://arxiv.org/abs/1705.07874)
27. S. Lundberg et al. From local explanations to global understanding with explainable AI for trees. *Nature Machine Intelligence* 2, 56–67, 2020. [doi:10.1038/s42256-019-0138-9](https://doi.org/10.1038/s42256-019-0138-9)
28. Niculescu-Mizil, Caruana. Predicting good probabilities with supervised learning. *ICML* 2005, 625–632. [doi:10.1145/1102351.1102430](https://doi.org/10.1145/1102351.1102430)
29. C. Guo, G. Pleiss, Y. Sun, K. Q. Weinberger. On Calibration of Modern Neural Networks. 2017. [arXiv:1706.04599](https://arxiv.org/abs/1706.04599)
30. E. G. Stratman, J. J. Boutilier, L. A. Albert. Decision-Aware Predictive Model Selection for Workforce Allocation. 2024. [arXiv:2410.07932](https://arxiv.org/abs/2410.07932)
31. Press Information Bureau, Government of India. Backgrounder on public grievance redressal. [PIB](https://pib.gov.in/PressReleasePage.aspx?PRID=2296724) (seen as a search extract only)
32. V. Mathew. bbmp-citizen-grievances (dataset), Open Database License 1.0, commit d5f684c452, 2026. [GitHub](https://github.com/Vonter/bbmp-citizen-grievances)
