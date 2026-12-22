# Literature comparison (stage 5)

Every entry below was verified against OpenAlex on 2026-12-22 using
`resolve_references`: 17 exact matches and one uncertain match. The uncertain
one (Zadrozny 2004) matched on title, year and author, and was flagged only
because the query string was noisy.

| Existing research | Main contribution | Limitation for our question | Difference from this work |
|---|---|---|---|
| **Hamill & Juras 2006** (closest competitor) | Skill scores pooled over samples with different climatologies are inflated; use sample-specific climatology | Statistical heterogeneity of the base rate; no exact identity; no feature-determined support | Our skill gap is a deterministic counterpart. The support-agnostic reference is wrong on items whose feasible support is *known* from features. We give an exact decomposition (Thm C.8) and show empirically that a climatological reference is nearly immune |
| Mason 2004; Weigel et al. 2007 | Choice of reference, and finite-ensemble bias of BSS/RPSS | Concerns the reference's sampling properties | Our issue is the reference's *support*, not its sampling |
| Murphy 1988; Wheatcroft 2019 | Skill-score algebra and its interpretation | No treatment of restricted support | Our closed form is in the same algebraic tradition, applied to support |
| Gneiting & Raftery 2007; Bröcker & Smith 2007 | Proper scoring rules | Assume the full outcome space | Achievable-support score: properness on F and its blind spot (Prop C.7) |
| Ransohoff & Feinstein 1978; Janes & Pepe 2009 | Spectrum / case-mix bias; covariate-specific ROC | Statistical heterogeneity; estimation | Determined units carry *no* information and are *exactly* identifiable; we give certification, not adjustment |
| Hanley & McNeil 1982; DeLong et al. 1988; Hand & Till 2001 | AUC as a pair mean; correlated AUC comparison; multiclass AUC | No notion of determined pairs | Block identity covers OvR and Hand–Till with class-specific ρ_c; applied to real FluSight forecasts |
| Davis & Goadrich 2006; Saito & Rehmsmeier 2015; McDermott et al. 2024 | PR vs ROC behaviour under imbalance | Empirical or descriptive | Prop C.2 proves AUPRC is not a function of block summaries; Prop C.3 gives a tight one-sided P@k bound |
| Northcutt et al. 2021; Recht et al. 2019 | Label errors and test-set reuse change rankings | Require relabelling or re-running models | Determined sets change no label. Our certificates need only published scores |
| Demšar 2006; Bouthillier et al. 2021; Agarwal et al. 2021; Dehghani et al. 2021 | Statistical comparison of models; variance in benchmarks | Sampling variance; no structural bias | Our certificate is a *structural* worst-case guarantee, with a population version (Prop C.6) that combines both |
| Zadrozny 2004; Lipton et al. 2018 | Selection bias; label shift | Distributional shift between train and test | The determined set is not a shift: the evaluation population itself contains units that are not questions |
| Geifman & El-Yaniv 2017 | Selective classification (abstention) | The model chooses what to skip | Here the *benchmark* should skip, by a rule fixed before outcomes |
| Kaufman et al. 2012; Kapoor & Narayanan 2023 | Leakage | Future information in features | Nothing leaks; the label is not a question for these units |
| Reich et al. 2019; Bracher et al. 2021; Cramer et al. 2022; Mathis et al. 2024 | Collaborative epidemic forecast evaluation | Take the hub's score as given | We reproduce a hub's published scores exactly and decompose its skill |

## Novelty position (what survives an expert reader)

- **Not novel:**
  - that a mean over a partition is a weighted mean (Thm C.1);
  - that references matter for skill (Hamill & Juras; Mason).
- **Novel:**
  1. the notion of a feature-determined support as a benchmark-design artefact,
     with an outcome-file falsification test;
  2. the *sharp* prediction-free certificate (Thm C.4): an interval
     characterisation that is sound and optimal among procedures that see
     only published scores, with possible winners, top-k and a population
     version;
  3. the exact decomposition of skill against a support-agnostic reference,
     with evidence across four seasons that published skill in a live hub
     contains it, and that climatological references do not;
  4. real separated orderings (one-vs-rest AUC on FluSight) that reverse once
     determined negatives are removed.
