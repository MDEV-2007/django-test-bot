# Scientific References (spec B §8)

What each source supports, and where IlmIldizi only makes an engineering choice. DOIs are given only where known with confidence; otherwise the venue is listed. Labels: **[SCI]** the source establishes it · **[ENG]** our implementation choice, not claimed by the source · **[HYP]** IlmIldizi hypothesis to be tested.

## Learner modelling

| Source | Supports | Used in |
|---|---|---|
| Corbett, A. T., & Anderson, J. R. (1995). Knowledge tracing: Modeling the acquisition of procedural knowledge. *User Modeling and User-Adapted Interaction*, 4(4), 253–278. doi:10.1007/BF01099821 | BKT equations (L0, T, G, S) [SCI] | `models_math/bkt.py` |
| Baker, R. S. J. d., Corbett, A. T., & Aleven, V. (2008). More accurate student modeling through contextual estimation of slip and guess probabilities in Bayesian knowledge tracing. *ITS 2008*, LNCS 5091, 406–415. doi:10.1007/978-3-540-69132-7_44 | Guess/slip degeneracy; why G + S < 1 is required [SCI] | `BKTParams` validation |
| Pavlik, P. I., Cen, H., & Koedinger, K. R. (2009). Performance Factors Analysis — a new alternative to knowledge tracing. *AIED 2009*, 531–538 (IOS Press). | PFA logistic model [SCI]. Shared γ/ρ on log1p counts is [ENG] | `models_math/pfa.py` |
| Pelánek, R. (2017). Bayesian knowledge tracing, logistic models, and beyond: an overview of learner modeling techniques. *UMUAI*, 27, 313–350. doi:10.1007/s11257-017-9193-2 | Comparing BKT/PFA, evaluation pitfalls (time split, leakage) [SCI] | `intel_benchmark` |
| Piech, C., et al. (2015). Deep knowledge tracing. *NeurIPS 28*. | DKT exists; deferred (data volume) | not implemented |
| Khajah, M., Lindsey, R. V., & Mozer, M. C. (2016). How deep is knowledge tracing? *EDM 2016*. | Simple models can match DKT — reason to start with BKT/PFA [SCI] | model priority |

## Item response theory and cognitive diagnosis

| Source | Supports | Used in |
|---|---|---|
| Rasch, G. (1960). *Probabilistic models for some intelligence and attainment tests.* Copenhagen: Danish Institute for Educational Research. | 1PL model [SCI] | `tests_app/services/rasch.py` (existing) |
| Lord, F. M. (1980). *Applications of item response theory to practical testing problems.* Hillsdale, NJ: Erlbaum. | 2PL/3PL, information, SE [SCI] | deferred (data) |
| Junker, B. W., & Sijtsma, K. (2001). Cognitive assessment models with few assumptions, and connections with nonparametric item response theory. *Applied Psychological Measurement*, 25(3), 258–272. doi:10.1177/01466210122032064 | DINA [SCI] | blocked (no Q-matrix) |
| Templin, J. L., & Henson, R. A. (2006). Measurement of psychological disorders using cognitive diagnosis models. *Psychological Methods*, 11(3), 287–305. doi:10.1037/1082-989X.11.3.287 | DINO [SCI] | blocked |

## Memory and learning science

| Source | Supports | Used in |
|---|---|---|
| Ebbinghaus, H. (1885). *Über das Gedächtnis.* Leipzig: Duncker & Humblot. | Forgetting curve [SCI]; exponential form is an approximation [ENG] | `models_math/forgetting.py` |
| Murre, J. M. J., & Dros, J. (2015). Replication and analysis of Ebbinghaus' forgetting curve. *PLoS ONE*, 10(7), e0120644. doi:10.1371/journal.pone.0120644 | Curve shape replicates; simple exponential fits only roughly [SCI] | why λ must be fitted |
| Settles, B., & Meeder, B. (2016). A trainable spaced repetition model for language learning. *ACL 2016*, 1848–1858. doi:10.18653/v1/P16-1174 | Half-life regression; learned per-item forgetting [SCI]. Our spacing term is [HYP] | forgetting λ_n, future scheduler |
| Cepeda, N. J., Pashler, H., Vul, E., Wixted, J. T., & Rohrer, D. (2006). Distributed practice in verbal recall tasks. *Psychological Bulletin*, 132(3), 354–380. doi:10.1037/0033-2909.132.3.354 | Spaced practice beats massed [SCI] | revision scheduling |
| Roediger, H. L., & Karpicke, J. D. (2006). Test-enhanced learning. *Psychological Science*, 17(3), 249–255. doi:10.1111/j.1467-9280.2006.01693.x | Retrieval practice [SCI] | tests, Sprint, revision |
| Rohrer, D., & Taylor, K. (2007). The shuffling of mathematics problems improves learning. *Instructional Science*, 35(6), 481–498. doi:10.1007/s11251-007-9015-8 | Interleaving [SCI] (math; other subjects [HYP]) | NBA "mixed" |
| Dunlosky, J., Rawson, K. A., Marsh, E. J., Nathan, M. J., & Willingham, D. T. (2013). Improving students' learning with effective learning techniques. *Psychological Science in the Public Interest*, 14(1), 4–58. doi:10.1177/1529100612453266 | Practice testing and distributed practice rated high utility [SCI] | design rationale |
| Bloom, B. S. (1984). The 2 sigma problem. *Educational Researcher*, 13(6), 4–16. doi:10.3102/0013189X013006004 | Mastery learning / tutoring effect [SCI] | product rationale only |
| Hattie, J., & Timperley, H. (2007). The power of feedback. *Review of Educational Research*, 77(1), 81–112. doi:10.3102/003465430298487 | Feedback effects depend on type [SCI] | explanations |

## Evaluation and decision-making

| Source | Supports | Used in |
|---|---|---|
| Brier, G. W. (1950). Verification of forecasts expressed in terms of probability. *Monthly Weather Review*, 78(1), 1–3. doi:10.1175/1520-0493(1950)078<0001:VOFEIT>2.0.CO;2 | Brier score [SCI] | `models_math/evaluation.py` |
| Hanley, J. A., & McNeil, B. J. (1982). The meaning and use of the area under a receiver operating characteristic (ROC) curve. *Radiology*, 143(1), 29–36. doi:10.1148/radiology.143.1.7063747 | AUC as rank statistic [SCI] | `evaluation.auc` |
| Guo, C., Pleiss, G., Sun, Y., & Weinberger, K. Q. (2017). On calibration of modern neural networks. *ICML 2017* (PMLR 70). | Expected calibration error [SCI] | `evaluation.calibration` |
| Auer, P., Cesa-Bianchi, N., & Fischer, P. (2002). Finite-time analysis of the multiarmed bandit problem. *Machine Learning*, 47, 235–256. doi:10.1023/A:1013689704352 | UCB [SCI] | not implemented (P3) |
| Li, L., Chu, W., Langford, J., & Schapire, R. E. (2010). A contextual-bandit approach to personalized news article recommendation. *WWW 2010*, 661–670. doi:10.1145/1772690.1772758 | LinUCB contextual bandits [SCI] | not implemented (P3) |

## IlmIldizi choices that are NOT backed by a source

- BKT default priors (L0 0.2, T 0.1, G 0.2, S 0.1), confidence threshold 0.4, mastery threshold 0.6, "O'zlashtirilgan" at 95 % [ENG] — to be checked with `intel_benchmark` and calibration.
- Beta-evidence confidence as "1 − width of the 95 % interval" [ENG] — Beta-binomial posterior is standard; using its width as a UI confidence is our choice.
- NBA rule order and the utility formula U(a) [HYP].
- Two-run agreement as a quality filter for AI topic tagging [ENG]; checked only by manual review of samples.
