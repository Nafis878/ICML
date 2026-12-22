# Stage 1 audit of the current revision (paper.tex as of 2026-12-21)

Written as three adversarial reviewers and an area chair would read it. The
scores are internal judgements on a 1–10 scale. They are not an ICML review
form.

---

## Reviewer 1 — theory

**Summary.** Pairwise-linear metrics are written as convex blends over a
determined block. An exact reordering condition and a stability certificate
follow, plus a predictions-free certificate |Δrep| > ρB.

**Correctness.**
- Thm 3.2 (blend), Thm 4.1 (reordering iff) and Thm 4.2 (stability) are correct.
- The proof of Thm 4.3 is correct for its stated claim.
- The ε-determined bound (Prop F.1) is correct, but loose: it adds π additively.

**Assumptions that are implicit and must be stated.**
1. *Common evaluation set.* Thm 4.3 needs every model scored on the same items
   with the same ρ. Benchmarks where models submit different item sets
   (FluSight) violate this unless a balanced panel is used. The paper uses
   one, but does not say the theorem needs it.
2. *B is the kernel range, not the metric range.* For per-row Brier B = 1.
   For the multi-category item Brier the range is 2. The paper's
   FluSight row (B = 1, per-row Brier, φ) mixes the row-level and item-level
   scales that §5.2 warns against.
3. *ρ for a pair, not per model.* With model-specific ρ_i the condition
   |Δrep| > ρB is undefined. The interval version is the correct object, and
   the paper does not state when interval disjointness is necessary.
4. Thm 4.3 "tightness" is shown for the difference only. The paper does not
   show that the interval endpoints are jointly attainable by valid score
   vectors. They are, by an independent choice of each model's determined
   block, but this needs a sentence.

**Triviality.**
- Thm 3.2 is a size-weighted mean over a disjoint union. Thm 4.1 is one line
  of algebra. A theory-minded reader will say so.
- What is *not* trivial is a different question: which conclusions can be
  certified from published numbers alone, and is the published-score
  certificate the best possible? That needs an optimality statement ("no
  procedure that sees only (M_rep, ρ) can certify more pairs"). The paper
  does not have one.

**Missing results that would make the theory a theory.**
- A sharp characterisation of certifiability from published scores
  (necessity and sufficiency), extended from pairs to top-1, top-k and full
  rankings (worst-case distortion).
- A statement of which metric families decompose exactly. "AUPRC has implied
  weight 1.056" is a numeric observation, not a theorem.
- A theory for the skill-score effect, which is the headline empirical
  result. At present it is only measured. A closed-form decomposition of the
  skill gap would explain *why* it grows with horizon.
- Uncertainty: the certificate is about the realised sample. A reader wants a
  statement about the population ordering.
- Properness of the achievable-support score is asserted with a citation, not
  proved. It also has a cost the paper does not mention: renormalisation
  forgives mass placed on impossible categories, so BS_sup alone is not a
  complete evaluation.

**Score:** correctness 8, depth 4.

---

## Reviewer 2 — experiments

**Strengths.**
- Exact reproduction of a live hub's published scores (28/28).
- Item-level scoring that keeps the denominator fixed.
- Week-block bootstrap.
- An honest list of negative results.

**Weaknesses.**
1. **One evaluation window of one benchmark** carries the main real-world
   claim. The hub archive covers four seasons (2023-10 → 2026-12). No
   per-season replication is shown.
2. **The grid has no generating code**, and its protocol scorers include a
   duplicate. The paper's grid numbers cannot be reproduced from the
   artifact.
3. **Uncertainty.**
   - The FluSight bootstrap resamples weeks but not locations.
   - The grid ranking experiment used B = 600, against the protocol's 1000.
   - Readmission results have no intervals at all.
4. **Model classes.** Grid and readmission models are LR, RF, GB and MLP,
   with no modern boosted-tree baselines (LightGBM/XGBoost). The FluSight
   teams are whoever submitted, which is fine.
5. **Feasibility-rule robustness is untested.**
   - Population vintage, threshold perturbations and baseline lag could all
     move the determined set.
   - It is not shown what happens when the rule is wrong.
6. **Reference choice.** Only two references are shown: the hub's uniform-5
   reference and uniform-on-support. Climatological references are standard
   in forecast verification and are absent.
7. **No multiclass or ranking-metric evaluation on real data.** FluSight is
   naturally multiclass, and a one-vs-rest AUC analysis would give a real
   multiclass test of the pairwise theory at no data cost.

**Score:** rigour 6, generality 4.

---

## Reviewer 3 — novelty and significance

**Prior work that overlaps in idea.**
- Spectrum and case-mix bias (Ransohoff & Feinstein 1978).
- Covariate-specific ROC (Janes & Pepe 2009).
- Label-error audits (Northcutt et al. 2021).
- Skill-score reference choice in forecast verification, i.e. whether a
  climatology or a persistence reference is used. The paper does not cite
  this literature; it is its closest competitor for the skill result.

**What is new.**
- Determined sets as a label-design artefact.
- Prediction-free certification.
- The demonstration that a live hub's skill is partly arithmetic.

**Significance risk.** No leaderboard ordering changes. A reviewer may
conclude that "the problem exists but does not matter". The paper's answer
(skill and horizon profiles change) is real but narrower than the title
promises.

**Score:** novelty 5, significance 5.

---

## Area chair synthesis
- **Today:** borderline (about 5–6). The writing is clean and the reproduction
  is exemplary. The theory is thin, and the evidence rests on one window.
- **The highest-leverage fixes,** in order:
  1. sharp certifiability theory: interval characterisation, top-k, possible
     winners, uncertainty, misidentified rules;
  2. a closed-form skill-gap theorem;
  3. FluSight replicated across 4 seasons with a location bootstrap and rule
     sensitivity;
  4. a rebuilt, reproducible grid with modern models under the frozen
     protocol;
  5. real-data multiclass AUC on FluSight;
  6. the forecast-verification literature on reference forecasts.
- **What cannot be fixed by work:** the identities stay elementary. The paper
  should own that and put the weight on (i) optimality of the
  predictions-free certificate and (ii) evidence.

## Mathematical error report (items to fix in the manuscript)
| location | issue | fix |
|---|---|---|
| Table 2, FluSight row | B = 1 with per-row Brier, while §5.2 argues for item level | report the item-level certificate with B = 2 |
| Thm 4.3 | common item set and common ρ assumed silently | state it; give the interval version for model-specific ρ |
| §5.2 "proper on that support" | not proved; BS_sup ignores mass on impossible categories | prove it; report Δ = BS_rep − BS_sup as the support-error term; note Δ can be negative per item |
| Prop F.1 | bound is additive in π | keep it, and add a misidentification bound |
| App. A | "AUPRC no fixed weight" is shown numerically only | prove it by counterexample |
