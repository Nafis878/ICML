# Theorem audit (revision 4)

Every revision-3 result was re-derived from scratch. Each one now has a numerical check in
`code/test_supportaudit.py`: exhaustive enumeration for small cases, plus random search.
Numbering follows the revision-3 PDF (Appendix A). The full revised statements and proofs are
in `paper/theory_appendix.tex`.

**Novelty scale:**
- **none** — a textbook fact or a direct specialisation of a known result;
- **low** — an easy consequence, useful in context;
- **moderate** — new in this setting, with a non-obvious step;
- **substantive** — a new characterisation or bound.

## Audit table

| Result (rev. 3) | Correctness | Novelty | Missing assumptions / problems | Revision (rev. 4) |
|---|---|---|---|---|
| A.1 Block identity | Correct | none (mean over a partition) | – | Demoted to **Lemma 1**, presented as elementary |
| A.2 Three behaviours | Correct (AP counterexample verified) | low | – | Kept (Prop. *Three behaviours*) |
| A.3 Precision@k bound | Correct, both ends attained | low | – | Kept |
| A.4 Sharp certificate, part 1 | **Incorrect clause**: "with model-specific shares it can certify a reversal" | – | Every interval contains its own reported score, so U_i ≥ M_i > M_j ≥ L_j whatever the shares. A reversal can never be certified from published scores. | Clause removed; replaced by **Theorem 2.1** (impossibility), with proof and test `test_T2_no_shares_ever_identify_a_reversal_but_disclosure_can` |
| A.4, parts 2–3 (optimality) | Correct | none per model: the per-model interval is the Horowitz–Manski (1995) contaminated-sampling bound with a known share | The lattice remark was imprecise: the spacing is 1/(2Pm) with ties, and the endpoints are attained **exactly**, not "up to granularity" | **Lemma 2** (exact lattice segment, cited to Horowitz–Manski), test `test_L2_lattice_segment_exact_with_ties`. The ranking-level content moved to **Theorem 1** |
| A.5 Winners / top-k / Kendall bound | Correct; (iii) is weak (a Kendall bound only) | low | – | Replaced by **Theorem 1**: a ranking is consistent iff it is a linear extension of the interval order; N&S results for the leader, top-k sets and every model's rank range. Brute-force tests `test_T1_*` |
| A.6 Macro averages | Correct, sufficient only | low | It was already flagged as not sharp | Kept, labelled "sufficient condition" |
| A.7 Population orderings | Correct by the union bound | low | (a) no stated dependence/bootstrap assumptions; (b) "Holm on the pairwise intervals" is not well defined, since Holm needs p-values; (c) 1−α₁−α₂ is conservative | Replaced by **Proposition 5**: a test with explicit assumptions (asymptotic normality uniform over the null; cluster or block bootstrap under independence or stationarity and mixing; ρ̄ ≥ ρ). It gives p-values; Holm controls FWER under any dependence. Size test `test_P5_population_test_size_at_the_boundary` |
| A.8 Misidentified rules | Correct | low | Missed the sharp fact that at L0 the certificate depends on membership **only through ρ**: false flags cost nothing and each miss costs 1/N. No probabilistic version; no sharpness | Replaced by **Theorem 4**: nesting, sharp robust certificate, membership errors, a probabilistic (audit) version, a robustness radius, and a corrected-score error bound. Tests `test_T4_*` and the synthetic study E27 |
| A.9 Achievable-support Brier | Correct (bound m(2+m) re-derived) | low | "Proper" needs qualification: strictly proper for the conditional forecast q, but blind to the impossible mass m and to errors in F. Requires s > 0 | Restated as *conditional properness* with an explicit blindness clause |
| A.10 Skill vs uniform reference | Correct | low | Needs R_F > 0 (some item with k ≥ 2); "zero iff full support" also needs BS_sup > 0 | Assumptions added |
| A.11 Minimax | Correct | none (standard partial identification) | – | Now a corollary of Theorem 1 |
| A.12 Disclosure ladder | Correct and sharp | **none for the per-model bound**: it is the classical range of the area under an ROC curve through one operating point | Notation clash (q was both a count and a share). The claim "provides new identification results" was overstated | Became **Theorem 3, part 4**, cited. The new content is Theorem 3, parts 1–3: any K-level disclosure leaves width ≥ (⌈n/K⌉−1)δ (pigeonhole); quantised A_det attains it; certification needs about log₂(ρ/((1−ρ)g)) bits per model, with matching upper and lower bounds up to a factor of 2 |
| A.13 Skill vs any reference | Correct | low | Needs R_rep, R_sup > 0. The "vanishes iff" clause was circular | Restated: the deflation term vanishes iff R_sup = R_rep, which holds in particular when m_r = 0 |
| A.14 Log-score corollary | Correct | low | Needs p_y > 0 (s > 0) | Assumption stated |
| A.15 When rankings reverse | Correct | low | – | Became **Theorem 2.4** |
| Prop. E.1 (ε-determined) | Identity correct; expectation clause imprecise | low | E[π] ≤ ε\|D\|/P divides by a random P | Restated in counts: E[#positives in D] ≤ ε\|D\|; the prediction-free version uses w = (1−π)(1−ρ) (Lemma 2, Theorem 4.3) |

## New results (rev. 4) and what they establish

| Result | Type | What it answers |
|---|---|---|
| Lemma 2 | optimality (known) | What one published score identifies about one model |
| Theorem 1 | characterisation | Which rankings, leaders, top-k sets and ranks are identified; uniqueness iff the intervals are pairwise disjoint |
| Theorem 2 | impossibility + characterisation | Published scores never identify a reversal; when a reversal is possible; when disclosure identifies one |
| Theorem 3 | minimax optimality + lower bound | The smallest extra information that identifies an order: Θ(log(ρ/((1−ρ)g))) bits per model |
| Theorem 4 | characterisation (sharp) | How membership errors (Categories II and III) and prevalence uncertainty affect the guarantees |
| Proposition 5 | asymptotic test | Population certificates with family-wise control |

## Edge cases checked

- **Ties.** AUC counts ties as ½. The lattice is 1/(2Pm), and the endpoints are exact
  (exhaustive enumeration for P ≤ 3 and at most 2+2 negatives).
- **Clipping.** The intervals are clipped to [a, b]. Theorem 2.1 survives clipping. The
  common-share criterion |Δ| > ρB holds without clipping; with clipping, disjointness of the
  clipped intervals is the criterion.
- **Touching intervals** (L_i = U_j). The order is identified only weakly, as H_i ≥ H_j; a
  strict order is not identified. Theorem 1 is stated for weak orders.
- **ρ = 0.** The intervals reduce to points and every order is identified.
- **ρ → 1.** The intervals become [a, b] and nothing is identified (Corollary: minimax).
- **K > 22.** The linear-extension count is not computed (counting is #P-complete for general
  orders). Possible winners and rank ranges are still exact.
- **Determined positives.** Lemma 2's endpoints are attained by the extreme placements. Theorem 3
  is stated for determined negatives only.

## Corrections made during the rev. 4 write-up

- **Theorem 3.3, converse.** The draft proof chose "a disclosure that pins H_j", but the
  disclosure is fixed by the scheme. The corrected step: whatever message j sends, its
  interval contains H_j, which lies inside i's interval, so the two intervals meet. The
  statement is unchanged.
- **Theorem 2.3.** The clause "no clipping" was added to the main-text statement, matching
  the appendix.
- **Prop. E.1.** Restated in counts, as in the table above.

## What is still elementary (stated in the paper)

Lemma 1 and Lemma 2 are not new. Theorem 1 is a short argument once the product structure is
seen. Its value is that the answer is a complete characterisation, not a sufficient condition.
Theorems 2.1, 3.1–3.3 and 4 are the results we consider new in this setting; none of them is
technically deep.
