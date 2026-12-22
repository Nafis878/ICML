# Final internal review — fourth revision

These are internal, simulated reviews written adversarially against the rev. 4 manuscript
(`paper/paper.tex`). They are not real ICML reviews. Scores use the ICML 1–10 scale and are
our honest estimate. **We do not assign a 9.** Every number cited is in
`raw_materials/experimental_log.md` (E1–E36); the audits are in `review/theorem_audit.md`,
`review/feasibility_audit.md` and `review/literature_comparison.md`.

## What revision 4 changed, against the master prompt

| Issue (prompt) | What was done | Status |
|---|---|---|
| 1. Theoretical novelty | The per-model interval is credited to Horowitz–Manski (1995) as known. The novelty moved to rankings:<br>• Thm 1: identified rankings = linear extensions of an interval order, with N&S conditions for pair, full ranking, leaders, top-k and rank ranges, plus exact counting;<br>• Thm 2: published scores never identify a reversal (impossibility);<br>• Thm 3: K-level disclosure minimax, Θ(log) bits;<br>• Thm 4: sharp robustness to membership errors;<br>• Prop 5: population test.<br>Each result is labelled identity / sufficient / N&S / optimality / impossibility. | Done. The techniques are elementary; the answers are complete. |
| 2. Exact vs approximate feasibility | Formal Category I/II/III (E, T); `review/feasibility_audit.md`; Table 1 and Appendix B.<br>• FluSight measured against its own `as_of` vintages: Category II, 29 of 24,984 real-time flags wrong, and the robust certificate still never wrong.<br>• FSN, all 99 region-seasons from ILINet vintages: Category II, 61 of 6,677 real-time flags wrong; full rerun with real-time membership gives 173 Holm-significant reversals (230 on final data), 0 certified-and-reversed.<br>• Grid electricity from OWID's git history: 0 of 475 auditable memberships change (origins 2020–22 only).<br>• Lineages from 9.4M submission dates: 33 of 43,189 memberships change, 0 of 97 real-time flags wrong. | Done for both hubs and the lineages; electricity only for origins 2020–22 (earlier first publications are not archived). |
| 3. Classification study | 5 UCI datasets × 6 families × 3 configurations × 5 seeds, protocol fixed in advance:<br>• documented rules only where they exist;<br>• one pre-specified, train-only rule search (Category III), validated on test;<br>• Credit: none found, reported as such;<br>• AUC/AP/P@k, paired cluster or stratified bootstrap, Holm/BH. | Done. The effects are small, and reported as small. |
| 4. Practical consequences | Winner, validation selection, family and hyperparameter selection, Kendall τ, significance status before and after, the apparent improvement from the disposition feature, and prevalence sensitivity. | Done. Selection never changes; significance and gain sizes do. |
| LLM leaderboard (added after rev. 4) | Prophet Arena (ICLR 2026; 23 LLMs + market, Brier on Kalshi markets). Rule: market settled before the benchmark's snapshot (Kalshi's public settlement times; Category I; 854/854 results match the recorded outcome). Event-weighted ρ = 0.018 in the leaderboard's window (sample of 3,000 events). On the published table: 102 of 276 pairs ordered, 17 of 24 possible leaders, no LLM ordered above the market. Settled markets add 0.012 to the market baseline's Brier in the sample's window (the best LLM beats it by 0.003). | Done, with two caveats in the paper: ρ is from the public sample, and the released evaluator's default liquidity filter (not described in the leaderboard paper) removes nearly all settled markets. |
| Deep tabular models (added after rev. 4) | TabResNet and FT-Transformer (Gorishniy et al., 2021), 3 configurations each, same splits and seeds; CPU, 3.0 h (E35). The six original families reproduce the pre-registered run to within 1.8e-7 AUC (pair-level counts identical). With 24 configurations: 0 winner, validation-selection or family changes; no deep configuration wins any board (best deep median rank 7th–11th of 24); A_det ≥ 0.97 and bias 0.006 on readmission; 17–27% of the disposition gain; 44 of 6,900 pairs reverse (24 involve a deep model), 0 Holm-significant, 0 certified-and-reversed. | Done. Confirms the classification result for small deep models; it does not cover large pretrained models. |
| 5. Proof audit | `review/theorem_audit.md`: A.4(1) was **false** and is removed and replaced by Thm 2.1; the lattice remark was corrected; missing assumptions were added to A.7, A.10, A.13 and E.1. Tests: 39/39 pass. | Done. |

## Corrections made during this revision

1. **Rev. 3 Thm A.4(1) was false.** Model-specific shares cannot certify a reversal from
   published scores. Found by a failing randomized test; replaced by an impossibility theorem.
2. **"Reversal" counts on the second hub included ties.**
   - 41 of the 1,049 "reordered" pairs, and 33 of the 263 Holm-significant ones, are exact
     honest ties, not reversals.
   - Corrected counts: 1,004 strict reversals, 230 Holm-significant.
   - The 99.6% mechanism figure is unchanged.
   - Logged as "Correction (rev. 4)".
3. **Hyperparameter-selection cost.** A draft sentence claimed an honest cost below 1e-4. The
   two changed selections actually differ by 0.001–0.002, with the honest-selected configuration
   *worse* on test (noise). The text was corrected before submission.

## Reviewer 1 — theory and statistics (score 6)

**Summary.** The paper studies the identified set of honest rankings when reported scores are
contaminated by a block of units of known size but unknown content.

**Strengths.**
- The paper is candid that Lemma 2 is Horowitz–Manski.
- The interval-order characterisation (Thm 1) is the right object and is complete: pairwise
  order, leaders, top-k sets and rank ranges are all N&S.
- The reversal impossibility (Thm 2.1) is a crisp, useful fact.
- Thm 3 gives a matching lower and upper bound on the disclosure needed.
- Thm 4's observation that false flags are free and misses cost 1/N is simple but sharp, and it
  matters in practice.
- Every statement is tested by exhaustive enumeration.

**Weaknesses.**
- Technically shallow. Thm 1 follows in a paragraph once the product structure (A3) is seen;
  Thm 3 is a pigeonhole argument.
- Thm 3 is proved for AUC with determined negatives only; the general-kernel version is stated
  only implicitly.
- (A3), that remainders are unrelated across models, fails for ensembles that share members.
  The paper notes this but does not quantify it.
- Prop 5 is asymptotic. Its uniformity over |Δ| ≤ ρB is assumed, not shown for the week-block
  bootstrap.
- Joint disclosures across models (rather than per model) are not analysed; they could be cheaper.

**Questions.**
- Can Thm 3 be stated for any kernel with a finite lattice?
- What happens to Thm 1 under (A3) violations?

**Score: 6 (weak accept).** **Confidence: 4.**

## Reviewer 2 — experiments (score 6)

**Strengths.**
- The feasibility audit is the most convincing part: a real-time audit of a CDC hub from its own
  vintages, with measured error and a robust certificate that stays correct.
- The classification protocol is pre-specified, does not invent rules, and reports a dataset with
  none (Credit).
- Strict reversals are now separated from ties, and the earlier counts are corrected in the open.
- The disclosure analysis on real boards (E31) directly tests Thm 3: 1 bit gives 2,375 certified
  pairs vs 70; 3 bits give 3,642, more than the threshold counts.
- Negative findings are prominent: FluSight alone has no significant reversal; classification
  never changes a selection.

**Weaknesses.**
- The classification study mostly shows that nothing happens. Determined support in tabular
  benchmarks is rare (ρ ≤ 0.06), and the learned rules (age ≤ 18, call duration ≤ 36 s,
  elevation ≥ 3,438 m) are near-trivial Category III regularities.
- The one large effect (230 Holm-significant reversals) comes from a single hub. It holds with
  the real-time determined set from all 99 region-seasons, but shrinks to 173: part of the
  final-data effect depends on revisions made after the forecasts.
- No image benchmarks. One LLM leaderboard (Prophet Arena) is now covered, but only from published
  scores and a public sample, and its effect hinges on an undescribed evaluator filter. Deep
  tabular models (E35) are small, CPU-trained, and change nothing, which strengthens the "rarely
  matters in tabular classification" finding rather than adding a new effect.
- The adversarial membership simulation is worst case by design; it shows the failure mode
  exists, not how often it occurs.

**Requested.**
- A benchmark family outside forecasting with large ρ (e.g. structured prediction with
  infeasible labels, or LLM multiple-choice with impossible options).
- ~~A full FSN vintage audit~~ (done in rev. 4, E32).

**Score: 6 (weak accept).** **Confidence: 4.**

## Reviewer 3 — significance for ML (score 5–6)

**Strengths.**
- The question (what can a leaderboard reader conclude?) is well posed and relevant to
  benchmark culture.
- The recommendations (report ρ and the category; never read a reversal from scores; publish a
  few bits per model) are concrete and cheap.

**Weaknesses.**
- The practical significance is concentrated in categorical forecasting hubs. For mainstream ML
  classification the paper's own evidence says the issue rarely changes decisions.
- A reader may see the contribution as an application of partial identification to a narrow
  setting.

**Score: 5–6 (borderline).** **Confidence: 3.**

## Area chair meta-review

- **Consensus.** A careful, honest paper with a complete, if elementary, identification theory
  and an unusually thorough audit of its own evidence. The main open risk is significance: the
  theory is general, but the demonstrated consequences are large only on forecasting hubs.
- **Recommendation:** weak accept / borderline (about 6). Main-track acceptance is plausible but
  not likely to be strong; it would depend on the reviewer pool's weight on rigour versus breadth.
- **Not a 9.** A 9 would need at least two of the following:
  - (a) a non-forecasting ML benchmark family where determined support is large and changes
    conclusions;
  - (b) a deeper theoretical result, e.g. optimal joint disclosure, or identification under
    dependent remainders (A3 relaxed);
  - (c) adoption of the disclosure by a hub. (The complete Category II audit of the second hub,
    listed here before, is now done: E32.)

## Rejection risks

1. "Partial identification applied to leaderboards; technically elementary." (Reviewer 1 type)
2. "Effects are small outside forecasting." (Reviewer 2/3 type)
3. Real-time revisions matter on the second hub: 61 real-time flags are wrong and the
   significant-reversal count falls from 230 to 173. Reported, but a reviewer may weigh it.
4. Page pressure: the main text compresses five theorems; proofs are in the appendix.

## Unresolved gaps (honest list)

- Electricity timing can be audited only for origins 2020–22 (first publications before the
  data's git history began are not archived). FSN and lineage timing are fully audited (E32, E34).
- The vaccination rule as specified is falsified; no evaluated unit is affected, and it is reported
  as a finding.
- Neural coverage is limited: two small deep tabular families (E35, CPU) and one LLM leaderboard
  from published scores only (E36; no per-event LLM predictions are public, so no honest scores
  or reversals can be computed there). No image benchmark; no budget for APIs.
- (A3) violations (shared ensemble members) are not quantified.

## Internal scores

| | rev. 3 | rev. 4 |
|---|---|---|
| Theory (novelty × correctness) | 5 | 6 |
| Empirical rigour | 6 | 7 |
| Significance | 5 | 5–6 |
| Clarity | 6 | 6–7 |
| **Overall (ICML scale)** | **6** | **6–6.5** |
