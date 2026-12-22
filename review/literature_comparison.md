# Literature comparison (revision 4)

Every reference below was verified with OpenAlex `resolve_references` (exact matches) or was
already in the verified bibliography.

| Area | Representative work | What it establishes | What it cannot establish here | Our position |
|---|---|---|---|---|
| Partial identification | Manski (2003); Tamer (2010) | Identified sets when data do not point-identify a parameter | Nothing specific to rankings of many models that share an evaluation set | We use the framework. Lemma 2 is an instance |
| Contaminated / corrupted data | Horowitz & Manski (1995) | Sharp bounds on a component distribution's functionals when the observed distribution is a mixture with known (or bounded) contamination weight | It treats one parameter, not orderings among K parameters. It does not use membership that is known by count but whose block scores are unobserved | **Lemma 2 is their bound specialised to kernel means.** We claim no novelty for it. Theorem 1 lifts it to rankings |
| Inference on identified sets | Imbens & Manski (2004); Stoye (2009); Romano & Shaikh (2010) | Confidence regions for partially identified parameters or sets; uniformity issues when the interval width is estimated | They test points or sets of one parameter, not the sign of a difference whose identified half-width is known | Proposition 5 is a simple test of 0 ∉ identified set with known width. We note why their uniformity issue does not arise |
| Statistical decision theory / minimax | standard | Minimax estimators on identified sets (midpoints) | – | Corollary (minimax) is standard |
| Interval orders, linear extensions | Fishburn (1970); Brightwell & Winkler (1991) | The structure of orders induced by intervals; counting linear extensions is #P-complete | Nothing about which orders data identify | Theorem 1 shows the identified rankings are exactly the linear extensions of an interval order. Counting by DP for K ≤ 22 |
| ROC / AUC geometry and uncertainty | Hanley & McNeil (1982); DeLong et al. (1988); Fawcett (2006); Cortes & Mohri (2004) | AUC estimation and variance; ROC geometry; AUC distribution given an error rate | Nothing about determined units or published-score-only reasoning | **Theorem 3.4 (two threshold counts) is the classical range of AUC given one operating point; cited.** Theorem 3.1–3.3 (K-level lower bound) are new |
| AUC decompositions | McClish (1989); Hand & Till (2001); subgroup or within-group AUC (Zhu et al. 2017; Zhou et al. 2018) | Partial AUC; multiclass AUC; group-wise AUC | No identification from aggregates; no determined subsets | Lemma 1 is elementary; we cite these works |
| Ranking stability / authority | Hall & Miller (2009); Hansen et al. (2011) model confidence set | Bootstrap uncertainty in empirical rankings; sets of models not significantly worse | Sampling uncertainty only, not structural partial identification from aggregates | Complementary. Proposition 5 combines both |
| Proper scoring rules and skill | Gneiting & Raftery (2007); Bröcker & Smith (2007); Murphy (1988); Hamill & Juras (2006); Mason (2004) | Properness; skill-score reference choice; climatology pooling | Feasible support known from features, and how much of a skill score is arithmetic | Proposition (conditional properness) and Theorems (skill) are modest; framed as a consequence |
| Benchmark evaluation audits | Northcutt et al. (2021); Recht et al. (2019); Bouthillier et al. (2021); Agarwal et al. (2021); Dehghani et al. (2021); Kapoor & Narayanan (2023); Kaufman et al. (2012) | Label errors, reuse, variance, leakage | These need predictions or re-runs; none treats determined outcomes | Our certificates need only published scores |
| Model-selection certification | Hansen et al. (2011); Demšar (2006) | Significance-based selection sets | Not robust to structural contamination | Our L0/L1 sets are structural; Proposition 5 adds sampling |
| Constrained / selective prediction | Geifman & El-Yaniv (2017); covariate shift (Zadrozny 2004; Lipton et al. 2018); spectrum bias (Ransohoff & Feinstein 1978) | Abstention; shift; case-mix | Feature-determined impossible outcomes inside the scored population | We isolate a deterministic counterpart |
| Multiple testing | Holm (1979); Benjamini & Hochberg (1995) | FWER and FDR control | – | Used as primary (Holm) and secondary (BH) corrections |

## What existing theory can and cannot do for this problem

- **It can:** bound one model's honest score from its reported score (Horowitz–Manski); bound
  AUC from one operating point (ROC geometry); provide inference on identified sets
  (Imbens–Manski, Stoye).
- **It cannot (and we add):**
  1. Which *rankings* of K models are identified from their published scores alone. This is a
     characterisation via linear extensions of an interval order (Theorem 1).
  2. That published scores *never* identify a reversal, whatever the shares (Theorem 2.1). This
     corrects our own revision 3.
  3. How much prediction-free disclosure is necessary and sufficient to identify an order:
     Θ(log(ρ/((1−ρ)g))) bits per model, attained by quantised A_det (Theorem 3).
  4. How membership errors in the feasibility rule (revised data, empirical rules) enter
     sharply: only through the honest share. False flags are free; misses cost 1/N
     (Theorem 4).

We do not claim deep mathematics. The contribution is a complete, sharp answer to a question
benchmark users face, together with evidence about when the answer matters.
