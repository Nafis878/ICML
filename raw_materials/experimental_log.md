# Experimental log (ground truth for every number in the manuscript)

Every value below was produced by a script in `code/` and is stored in the named CSV in
`results/`. Values marked [orig] come from the original artifact's result files and
were re-checked against those files during the revision.

## E1. FluSight determined set (code/flusight_analysis.py; snapshot 2026-12-18, HEAD 6218ff52)
- Scored categorical rows in the archive: 175,495. Determined (large_decrease or
  decrease impossible): 46,146 (26.3%). Counterexamples in the hub's oracle-output.csv: 0.
- large_decrease rows: 35,099; determined 27,627 (78.7%). By horizon: h0 6,016/8,861
  (67.9%), h1 6,849/8,804 (77.8%), h2 7,258/8,746 (83.0%), h3 7,504/8,688 (86.4%);
  0 counterexamples at every horizon.
- Forecast items with >= 1 impossible category: 78.7% of 35,099 archive items.
- Team forecast rows placed on impossible categories: 336,304; 32.1% carry non-zero probability.
- 62 models, 1,964,285 joined forecast rows, 392,857 complete (model, item) forecasts.

## E2. Reproducing the hub's published report (fix 3; code/flusight_support.py;
results/exp_fix3_reconcile.csv, exp_fix3_reconcile.json)
- Report: FluSight_Categorical_eval2026-12-17.html. oracle-output.csv live on the report
  date = commit 7132791b (2026-12-16); the same commit is used in all analyses.
- Evaluation window recovered by item counts: reference_date >= 2026-10-10,
  target_end_date <= 2026-12-12; item counts match for 28/28 models.
- The report contains an RPS table first and a Brier table second. The original script
  parsed the first table (RPS) and compared it with a per-row Brier mean: mean
  difference +0.0209, max |diff| 0.0326, equal at 2 dp for 2/28, Spearman 0.952.
  This, not revisions, is the "near-constant offset" of the original manuscript.
- Published RPS reproduced by the item-level RPS (1/4) sum (F_hat - F)^2: equal at the
  report's 2-decimal precision for 28/28 models (max |diff| 0.0045, mean diff -0.0003).
- Published Brier reproduced by the item-level multi-category Brier divided by 2:
  equal at 2 dp for 28/28 (max |diff| 0.0049, mean diff +0.0004). The report's printed
  formula, sum_c (p_c - o_c)^2, omits this factor 1/2 (published FluSight-equal_cat = 0.40,
  unhalved = 0.8000).
- Published "Raw Brier Skill Score" reproduced as 1 - BS / BS(FluSight-equal_cat): equal at
  2 dp for 28/28 (max |diff| 0.0049). The "hub reference" skill in E4 is this quantity.

## E3. Item-level scoring on achievable support (fix 1; results/exp_fix1_team.csv)
Balanced panel: 10 teams x 15,863 identical items (793,150 rows). BS = multi-category
Brier per item (unhalved); BS_sup = Brier on the feasible categories with the forecast
renormalised over them; mass_imp = mean probability on impossible categories;
items_imp = share of items with any mass on an impossible category.

| team | BS_rep | BS_sup | delta | delta/BS_sup | mass_imp | items_imp | rank (both) |
|---|---|---|---|---|---|---|---|
| FluSight-ensemble | 0.5796 | 0.5777 | 0.0019 | 0.32% | 0.0111 | 59.7% | 1 |
| FluSight-ens_q_cat | 0.5868 | 0.5866 | 0.0002 | 0.03% | 0.0002 | 0.9% | 2 |
| PSI-PROF | 0.6055 | 0.6050 | 0.0005 | 0.08% | 0.0007 | 0.5% | 3 |
| CU-ensemble | 0.6161 | 0.6143 | 0.0018 | 0.29% | 0.0044 | 59.2% | 4 |
| CEPH-Rtrend_fluH | 0.6247 | 0.6174 | 0.0073 | 1.18% | 0.0092 | 2.8% | 5 |
| UMass-trends_ensemble | 0.7109 | 0.7108 | 0.0001 | 0.02% | 0.0010 | 14.7% | 6 |
| UVAFluX-Ensemble | 0.7488 | 0.7237 | 0.0251 | 3.47% | 0.0418 | 59.7% | 7 |
| FluSight-equal_cat | 0.8000 | 0.7528 | 0.0472 | 6.27% | 0.1610 | 59.7% | 8 |
| UGA_flucast-Copycat | 0.8341 | 0.8340 | 0.0001 | 0.01% | 0.0001 | 0.2% | 9 |
| FluSight-baseline_cat | 0.8534 | 0.8534 | 0.0000 | 0.00% | 0.0003 | 0.3% | 10 |

- Ranking identical under both scores (10/10 positions). CEPH-Rtrend_fluH has 6 items
  with all probability on impossible categories.
- Panel: share of items with at least one impossible category 59.7% (h0 41.7%, h1 57.9%,
  h2 66.6%, h3 72.7%); mean feasible categories 4.46, 4.24, 4.10, 3.97 for h = 0..3.
- WITHDRAWN original headline: the per-row "inflation" of 12.6-16.1% (exp_flusight_det_both.csv)
  divides the same squared errors by fewer rows; with M_det ~ 0 the ratio M_rep/M_att is
  ~ 1 - phi with phi = 0.161 for every team. At item level the determined categories do
  not flatter any team; they cost teams in proportion to the mass placed on them.

## E4. Skill and horizon (fix 1; results/exp_fix1_horizon_slopes.csv, exp_fix1_horizon.csv)
Skill = 1 - mean BS / mean BS_ref. Hub reference: uniform over all 5 categories
(= FluSight-equal_cat, the hub's reference). Support-aware reference: uniform over each
item's feasible categories (teams scored on achievable support). 95% intervals from
2,000 block-bootstrap resamples over reference weeks.

Skill, hub reference -> support-aware reference [95% CI]:
- FluSight-ensemble: h0 0.302 [0.233,0.369] -> 0.275 [0.208,0.341]; h1 0.281 -> 0.242;
  h2 0.235 -> 0.184; h3 0.284 [0.184,0.382] -> 0.228 [0.120,0.334].
  Gap 0.027, 0.039, 0.051, 0.056; share of reported skill 9%, 14%, 22%, 20%.
- FluSight-ens_q_cat: gap 0.028, 0.039, 0.055, 0.063; share 10%, 13%, 25%, 26%.
- PSI-PROF: gap 0.029, 0.041, 0.056, 0.063; share 11%, 15%, 28%, 27%.
- CU-ensemble: gap 0.026, 0.043, 0.055, 0.060; share 11%, 20%, 27%, 22%.
- CEPH-Rtrend_fluH: gap 0.029, 0.043, 0.046, 0.039.
- UMass-trends_ensemble: gap 0.033, 0.049, 0.067, 0.077. h2 0.049 [-0.077,0.175] ->
  -0.017 [-0.147,0.111]; h3 0.067 [-0.078,0.205] -> -0.010 [-0.163,0.135]
  (sign changes but neither interval excludes zero under either reference: NOT a claim).
- UVAFluX-Ensemble: gap 0.009, 0.021, 0.034, 0.041.
- UGA_flucast-Copycat: gap 0.038, 0.063, 0.081, 0.083; h1 -0.090 [-0.208,0.036] ->
  -0.153 [-0.271,-0.027].
- FluSight-baseline_cat: gap 0.042, 0.062, 0.077, 0.088. Hub reference: -0.048
  [-0.156,0.059], -0.069 [-0.181,0.037], -0.091 [-0.205,0.016], -0.059 [-0.181,0.056]
  (no horizon distinguishable from the reference). Support-aware: -0.090 [-0.195,0.014],
  -0.131 [-0.239,-0.025], -0.168 [-0.281,-0.058], -0.147 [-0.275,-0.029]
  (significantly worse than the reference at h1, h2, h3).
- The gap is positive for every team at every horizon (excluding equal_cat, which is the
  hub reference itself) and grows from h0 to h3 for every team except CEPH-Rtrend_fluH.

Slope of skill against horizon (per week), hub -> support-aware, difference [95% CI]:
FluSight-ensemble -0.0101 -> -0.0200, diff -0.0099 [-0.0131,-0.0072];
FluSight-ens_q_cat -0.0257 -> -0.0376, [-0.0155,-0.0089];
PSI-PROF -0.0183 -> -0.0299, [-0.0148,-0.0088];
FluSight-baseline_cat -0.0054 -> -0.0206, [-0.0184,-0.0125];
CEPH-Rtrend_fluH +0.0143 -> +0.0110, [-0.0077,+0.0013] (not significant);
CU-ensemble +0.0111 -> -0.0003, [-0.0142,-0.0091];
UMass-trends_ensemble -0.0424 -> -0.0575, [-0.0189,-0.0119];
UVAFluX-Ensemble -0.0357 -> -0.0467, [-0.0168,-0.0052];
UGA_flucast-Copycat -0.0260 -> -0.0414, [-0.0190,-0.0122].
Steeper decline for 9 of 9 non-reference teams in point estimate; interval excludes zero
for 8 of 9. CU-ensemble's reported skill rises with horizon; against the support-aware
reference it is flat.

## E5. Published-score certificate (fix 2; code/published_score_bound.py;
results/exp_published_bound.csv, exp_published_bound_grid.csv)
Bound: |d_rep| > rho * B certifies the pair (B = 1).
- Synthetic grid, 7 scorers (original): 609 pairs, 259 certified (42.5%), 31 reordered,
  0 certified-and-reordered. 6 scorers (neg_cur_freq removed): 435 pairs, 197 certified
  (45.3%), 19 reordered, 0 certified-and-reordered.
- ICLR LLM reviewers: rho = 87/316 = 0.2753; 15 pairs; 0 certified; 2 reordered.
- Maher label: rho = 229/19,058 = 0.0120; 15 pairs; 14 certified; 0 reordered.
- UCI readmission: rho = 0.0184; 6 pairs; 5 certified; 0 reordered.
- FluSight (per-row Brier, phi = 0.161): 45 pairs; 0 certified (max |d_rep| = 0.0548); 0 reordered.
- Per-scorer interval from the published AUC alone, (A_rep - rho)/(1 - rho) <= A_att <=
  A_rep/(1 - rho): contains the corrected AUC for all 16 scorers on ICLR, Maher, UCI.
- Synthetic check (exp_synthetic_identities.csv): 0 violations in 200,000 random draws;
  among 118,082 uncertified draws a reversing d_det exists in 100% (tightness).

## E6. Synthetic grid, four domains (exploratory vs protocol)
- Domains: influenza HA clade frequencies (16,126 rows, 27 origins), SARS-CoV-2 lineages
  (8,768 rows, 79 origins), electricity generation share (40,793 rows, 36), vaccination
  coverage (3,065 rows, 40). Floors {0.02,0.05,0.10}, growth {1.10,1.25,1.50}; 29 of 36
  combinations evaluable; 42,971 determined row-instances over 7,377 distinct rows, 0
  positive [orig, exp_determinism.csv]. rho from 0.0006 to 0.683.
- Protocol (protocol/protocol.json, frozen 2026-12-16, no public timestamp) covers ONLY
  electricity and vaccination; influenza and SARS-CoV-2 were analysed before it was
  written and are exploratory. The ranking experiment (exp_ranking_change.csv) used
  B = 600, not the protocol's 1,000.
- Stability certificate, 6 scorers (results/exp_stability_certificate_6scorers.csv):
  22 preserved, 7 perturbed, certificate agrees 29/29 (algebraic; confirms code).
  Perturbed: electricity 0.05/1.50 (rho 0.2406 vs rho_crit 0.1188); influenza 0.02/1.50,
  0.05/1.10, 0.05/1.25, 0.05/1.50, 0.10/1.10, 0.10/1.50. With the 7-scorer set the count
  was 14 preserved / 15 perturbed; 8 settings were perturbed only through neg_cur_freq.
- Reversals, 6 scorers: 19 of 435 pairs; 15 learned-vs-heuristic, 3 heuristic-vs-heuristic,
  1 learned-vs-learned (gbm vs mlp).
- Dose-response (exp_dose_response.csv; top-1 flip probability, 1,000 block bootstrap):
  influenza g 1.10 -> 1.90, flip probability 0.08 -> 0.98 (max 0.981 at g = 1.60), rho
  0.170 -> 0.476; vaccination rho up to 0.597, flip probability <= 0.006, rho* >= 0.947.
- Named families (exp_families.csv; influenza; LR and GB each): reported winner differs
  from corrected winner in 2 of 3 settings; naive frequency at rho = 0.683: 0.856 -> 0.551
  (LR), 0.787 -> 0.372 (GB). Some families score below 0.5 AUC at floor 0.05, g 1.25
  (epitope/site LR 0.302 reported; biophysical LR 0.282): these families are anti-predictive
  in that setting [no explanation established; report as observed].
- Grouped leaderboard (exp_grouped_leaderboard.csv, influenza rho = 0.683, pair-count
  weights, 11 methods after removing the duplicate neg_cur_freq row): reported leader
  frequency trajectory (GB) 0.966; corrected leader combined (GB) 0.908; naive frequency
  (GB) 0.809 -> 0.394; reweighting channel from -0.104 (slope) to +0.189 (naive frequency GB).
- Grouped weightings with domain-level cluster bootstrap (B = 2000; exp_cluster_bootstrap.csv):
  baseline-dependent scorer: pair +0.055 [+0.007,+0.098], rows +0.062 [+0.010,+0.118],
  positives +0.078 [+0.004,+0.165], unweighted +0.099 [+0.010,+0.219]; baseline-independent:
  +0.006 [-0.014,+0.018], +0.001 [-0.024,+0.018], +0.010 [+0.002,+0.024], +0.004 [-0.001,+0.007].
  Reweighting term 0.0000 for positives and unweighted (both scorers).
- Pooled AUC bias over 29 settings (exp_remedies_both.csv): baseline-dependent +0.061,
  baseline-independent -0.002.
- Masking (exp_remedies_both.csv, exp_masking.csv): baseline-independent mean bias -0.0021
  -> +0.0413, worse in 24 of 29 settings; baseline-dependent unchanged in 29 of 29.
  Identity bias_masked = rho(1 - A_att) holds to 8.5e-17.

## E7. Synthetic identity checks (code/synthetic_identities.py, seed 20261221;
results/exp_synthetic_identities.csv)
- Blend identity, 400 random configurations per kernel, max residual: concordance 2.2e-16,
  logistic 3.3e-16, clipped margin 3.3e-16, squared gap 2.2e-16.
- Additive metrics: Brier and log loss residual 0 with weight phi; with rho the residuals
  are 0.058 and 0.162 (phi = 0.445, rho = 0.575 in that configuration).
- AUPRC: implied convex weight 1.056 (outside [0,1]); residual at weight rho 0.233.
- Four-block identity with determined positives: 1,500 configurations, max residual 2.2e-16.
- Grouped attribution: over 400 random grouped configurations the two one-at-a-time
  attributions of the weight channel differ by up to 0.250 (median 0.023); Shapley
  efficiency residual 5.6e-17.

## E8. Published label of Maher et al. (exp_maher_leaderboard.csv) [orig]
Nextstrain lineage counts, 134 countries, 2019-2026, three-month windows, 78 origins:
19,496 lineage-origin examples, 438 positive (2.2%), 229 determined, 0 positive;
rho = 0.0120. Reported -> corrected AUC (A_det): Gradient Boosting 0.9409 -> 0.9402
(0.999); countries present 0.9076 -> 0.9071 (0.949); Logistic Regression 0.9028 -> 0.9017
(1.000); max country freq. 0.6645 -> 0.6716 (0.082); Epi-Score 0.6395 -> 0.6383 (0.739);
global frequency 0.5205 -> 0.5192 (0.632). 0 of 15 pairs reorder.

## E9. ICLR review benchmark (exp_aiscientist_*.csv) [orig]
500 submissions; 87 with maximum rating <= 5, none accepted (empirically determined,
epsilon estimated 0); rho = 87/316 = 0.275. Six rating-derived statistics: rho_crit 0.353
> rho; ordering preserved. Six released LLM-reviewer configurations, reported -> corrected AUC:
gpt-4o_fewshot_1_reflect_5_ensemble_5 0.6915 -> 0.6599; gpt-4o_reflect_5_ensemble_5 0.6645 ->
0.6273; gpt-4o_reflect_5 0.6583 -> 0.6301; gpt-4o-mini_fewshot_1_reflect_5_ensemble_5 0.6240 ->
0.5830; claude-3-5-sonnet_reflect_5_ensemble_5 0.6209 -> 0.5840; gpt-4o 0.6006 -> 0.5748.
Drops 0.026-0.041. rho_crit 0.070 < rho; 2 of 15 pairs reorder. Stratified bootstrap: the two
pairs flip in 13.8% and 9.7% of resamples; before correction Pr[A > B] = 0.58 and 0.46
(never separated).

## E10. Readmission (UCI Diabetes 130-US; exp_uci_published.csv, exp_eps_hospice.csv) [orig]
101,766 encounters; 1,652 expired, 0 readmitted; rho = 0.0184. Patient-grouped 5-fold CV.
Reported -> corrected (A_det): LR 0.6408 -> 0.6454 (0.395); RF 0.6638 -> 0.6626 (0.728);
GB 0.6716 -> 0.6660 (0.972); MLP 0.6149 -> 0.6119 (0.778). 0 of 6 pairs reorder; RF vs GB:
rho 0.0184 > rho* 0.0135 but d_att -0.0033 and d_det -0.2435 share a sign.
Removing discharge disposition: every bias within +-0.002.
Hospice as epsilon-determined set: 771 encounters, 43 positive, epsilon = 0.056 vs base rate
0.114; pi = 0.0038, rho = 0.0082; observed |A_rep - A_att| 0.0001-0.0020 vs bound 0.0039-0.0066;
bound holds for all four models.

## E11. Drop or keep (exp_drop_or_keep.csv) [orig]
Hanley-McNeil variance, P = 200, q = 800, A = 0.75: break-even Delta* = 0.048 at rho = 0.02,
0.013 at rho = 0.30.

## E12. Reproducibility
13 unit tests in code/test_ceilingaudit.py pass (Python 3.11.9). FluSight analyses run on
the public hub at commit 6218ff52 with oracle-output.csv at 7132791b. The grid experiments
(E6) are reported from result files; their generating code is not in this artifact.

---
# SECOND REVISION (2026-12-22). New experiments; every number below is from the named CSV.

## E13. FluSight across four seasons (code/flusight_seasons.py; results/exp_A_*.csv)
- Rule check (exp_A_rule_check.csv): reconstructing the oracle category from observed
  admissions under the current thresholds agrees with the hub's oracle label for 100% of
  observed items in every season (2023-24: 9,240; 2024-25: 10,913; 2025-26: 11,024;
  2026-27: 3,922). The hub's outcome file uses the current definitions for all seasons.
  Determined rows (full rule) 11,773 / 13,717 / 15,172 / 5,484 with 0 counterexamples each;
  threshold-free rule (y_base < 10) 5,528 / 7,762 / 7,440 / 2,504, 0 counterexamples.
- Balanced panels (team x identical items): 2023-24 16 x 4,635; 2024-25 14 x 4,508;
  2025-26 14 x 5,724; 2026-27 16 x 1,556 (counts include FluSight-equal_cat; 15/13/13/15
  non-reference teams).
- Brier ranking, BS_rep vs BS_sup, non-reference teams: rank positions change for 3 teams
  (2023-24), 5 (2024-25), 0, 0. Reordered pairs 2 + 3 = 5; none separated in a week-block
  bootstrap (exp_A_reorder_significance.csv). Largest relative difference
  (BS_rep-BS_sup)/BS_sup: UVAFluX-Ensemble 2024-25, 0.090 (impossible mass 0.092).
- Skill gap decomposition (Thm skill; exp_A_skill_decomp.csv), 224 team-season-horizons
  (non-reference): gap > 0 in 220; deflation/gap median 1.000 (IQR 1.000-1.014); residual 0.
  Gap larger at h3 than h0 for 55 of 56 team-seasons.
  Ensemble gap h0..h3: 2023-24 0.037, 0.062, 0.087, 0.093; 2024-25 0.019, 0.024, 0.029, 0.034;
  2025-26 0.027, 0.039, 0.046, 0.053; 2026-27 0.020, 0.035, 0.045, 0.066.
  Ensemble share of reported skill h0 -> h3: 2024-25 6% -> 10%; 2025-26 7% -> 12%;
  2026-27 7% -> 18% (2023-24: reported skill near zero or negative, share not meaningful;
  S_hub h0..h3 0.173, 0.105, -0.041, 0.051).
- Slope of skill vs horizon, support-aware minus hub (exp_A_season_slopes.csv), 56
  team-seasons: steeper for 55; 95% interval below zero for 50 (week-block bootstrap,
  B = 2000) and 53 (location-block); interval above zero for 0 (week) and 1 (location).
  By season (week): 14/15, 10/13, 12/13, 14/15 significant.
  Ensemble slope difference: 2023-24 -0.0192 [-0.0259,-0.0139]; 2024-25 -0.0048
  [-0.0102,-0.0007]; 2025-26 -0.0084 [-0.0130,-0.0045]; 2026-27 -0.0148 [-0.0205,-0.0116].
- Alternative references (exp_A_references.csv), 56 non-reference team-seasons. Gap
  (rep-scored skill minus support-scored skill): uniform reference median 0.047 (range
  -0.034 to 0.088); leave-one-season-out climatology median -0.001 (IQR -0.012 to 0.002);
  for the 49 team-seasons with impossible mass < 0.01, |climatology gap| <= 0.018. Large
  climatology gaps are negative and belong to teams with high impossible mass
  (UVAFluX 2024-25 -0.063, mass 0.092; FluSight-dist_cat 2025-26 -0.025, mass 0.083).
  FluSight-baseline_cat as reference: median gap 0.000.
- One-vs-rest AUC (exp_A_ovr_pairs.csv; all models incl. reference): rho for
  large_decrease 0.738 / 0.599 / 0.696 / 0.690; for decrease 0.283 / 0.221 / 0.341 / 0.138.
  Over four seasons, 422 pairs per metric. AUC[large_decrease]: 0 certified, 43 reordered.
  AUC[decrease]: 86 certified, 13 reordered. Macro OvR AUC (interval certificate): 176
  certified, 17 reordered. Certified-and-reordered: 0 in every metric and season.
- Were reorderings separated? (exp_A_reorder_significance.csv; week-block bootstrap B=1000;
  separated = one ordering in >= 97.5% of resamples; reference forecast excluded):
  AUC[large_decrease] 42 reordered pairs, 9 separated before correction (reported ordering
  reversed by correction), 5 separated after correction in the opposite direction.
  AUC[decrease] 13 reordered, none separated. Brier item 5 reordered, none separated.
  Separated reversals involve UVAFluX-Ensemble in 9 of the 14 cases.
- Rule sensitivity (exp_A_rule_sensitivity.csv; ensemble, all items it forecast):
  as specified gap h0..h3 0.029, 0.041, 0.054, 0.060 (0 counterexamples).
  Thresholds x0.9 (fewer flags, safe): 0 counterexamples, gap 0.027 -> 0.057.
  Thresholds x1.1: 4 counterexamples; population x1.05: 2; baseline lag 2 weeks: 75
  (unsafe rules are falsified by the outcome file); population x0.95: 0.
  Count-only rule (y_base < 10): 0 counterexamples, gap 0.012, 0.012, 0.014, 0.013
  (flat across horizon: the horizon growth comes from the rate-threshold part of the rule).

## E14. Readmission rebuild (code/uci_readmission.py; results/exp_C_*.csv)
- UCI Diabetes 130-US: 101,766 encounters, 71,518 patients, 11,357 readmitted < 30 days
  (base rate 0.112). Expired (discharge 11, 19, 20): 1,652 encounters, 0 readmitted
  (rho = 0.0183). Hospice (13, 14): 771 encounters, 43 readmitted (eps = 0.056).
- Six models (LR, RF, HistGB, MLP, LightGBM, XGBoost), patient-grouped 5-fold CV;
  patient-cluster bootstrap B = 1000.
- With discharge disposition as a feature: A_rep 0.6631-0.6781, A_det 0.960-1.000 for all
  six; bias +0.0053 to +0.0062 (all intervals exclude 0; e.g. LR +0.0062 [0.0059,0.0065]).
  0 of 15 pairs certified from published scores; 0 reordered. Corrected AUC inside the
  published-score interval for all six.
- Without discharge disposition: A_det 0.543-0.583; bias -0.0009 to -0.0017 (all intervals
  exclude 0). 4 of 15 pairs certified; 0 reordered. The sign of the bias follows the
  features, not the data.
- Hospice as an epsilon-determined set: pi = 0.0038, rho = 0.0081; |A_rep - A_att|
  0.0002-0.0006 against bounds 0.0044-0.0059; bound holds for all six.
- Misidentified rules: code 11 only (misses determined rows): 0 counterexamples, error in
  corrected AUC <= 0.00004 (bound 0.00011). Hospice added: falsified by 43 observed
  readmissions. 1% of attainable negatives falsely flagged: 0 counterexamples, error
  <= 0.00009 (bound 0.0100). All errors within the bound of Prop. misid.
- Original artifact (E10) reported LR with A_det = 0.395 and a negative bias; its
  feature set is not documented. The rebuilt numbers replace it.

## E15. Controlled study (code/synthetic_study.py; results/exp_D_*.csv; seed 20261222)
- D1 binary, 36 cells x 200 draws = 7,200 draws, 6 models, 108,000 pairs: certified and
  reordered 0 in every cell. At rho = 0.05 the share certified ranges 0.006-0.621; at
  rho >= 0.2 it is <= 0.004. Share reordered up to 0.504 (rho 0.5, weak models read the
  rule) and at most 0.141 when no model reads it.
- D2 five-class macro OvR AUC, 6 cells x 50 draws: macro certified 0.000-0.597 of pairs,
  reordered up to 0.297 (mixed rule-reading), certified-and-reordered 0.
- D3 misidentified rule (rho 0.05, 200 draws per cell): naive certificate with the flagged
  share certifies 0.293 of pairs at a 50% miss rate vs 0.027 for the safe certificate; no
  false certificate occurred in this design for either.
- D4 sample vs population (population 200,000; rho 0.02): applying the sample-exact
  certificate to a population claim was wrong in 23 of 43 certifications (n 1,000, tiny
  population gap 0.0011), 9 of 37, 3 of 73; at n 5,000: 4 of 15, 1 of 8, 0 of 97. The
  uncertainty-aware certificate (Prop population; bootstrap B = 200) certified 0, 0, 3% at
  n 1,000 and 0, 0, 31% at n 5,000, wrong in 0 cases.

## E16. External leaderboards re-checked (code/recheck_external.py; exp_E_external_recheck.csv)
- Maher label (rho 0.0120): 14/15 certified, 0 reordered, possible-winner set of size 1
  (leader certified), top-3 certified, Kendall bound 1.
- ICLR reviewers (rho 0.2753): 0/15 certified, 2 reordered, possible winners 6.
- Readmission rebuilt, with disposition (rho 0.0183): 0/15 certified, 0 reordered,
  possible winners 6.
- In every case the corrected leader is in the possible-winner set.

## E17 Energy/vaccination grid rebuild (code/grid_rebuild.py, code/grid_summary.py)
Files: results/exp_B_grid_settings.csv, exp_B_grid_scorers.csv, exp_B_grid_pairs.csv, exp_B_counterexample_check.csv.
- 18/18 settings evaluable. Electricity: 40,793 windows, 36 origins (matches original). rho 0.1478-0.2966, 0 counterexamples.
- Vaccination rho 0.0136-0.4229. Rule U=1 FALSIFIED: OWID coverage >1 for Gibraltar, Qatar, Tokelau, UAE (e.g. Gibraltar 1.196). 1 counterexample in 6/9 vaccination settings (g 1.10 and 1.50 at all floors); 0 of these windows lie in evaluated origins (evaluability filter).
- Learned scorers flattered: A_det 0.980-0.9997; mean bias electricity 0.0360-0.0394, vaccination 0.0063-0.0085; cur_freq -0.0749 / -0.0371; slope 0.0078 / 0.0162; slope_minus_cur 0.0505 / 0.0161.
- Pairs (all scorers): 648, certified 194 (elec 72, vacc 122), reordered 10 (all elec; 3 heuristic-heuristic, 5 learned-learned, 2 mixed), certified&reordered 0.
- Protocol scorers: 270 pairs, certified 115, reordered 7, certified&reordered 0.
- Leader unchanged in 18/18 (MLP in 9 elec + 7 vacc, LR in 2 vacc); top-1 change probability max 0.102 (elec), 0.009 (vacc). Possible-winner set sizes: 8 in 15 settings, 5 in 3.

## E18 ICLR benchmark rebuilt from a fresh download (code/iclr_reviewer_analysis.py; results/rebuild_iclr/)
- Data re-downloaded from SakanaAI/AI-Scientist review_iclr_bench (ratings_subset.tsv + 6 llm_reviews CSVs).
- Leaderboard identical to the archived exp_aiscientist_leaderboard.csv (max abs difference 0.0).
  rho 0.2753; 0/15 certified (common-share); 2 reversals; neither separated (P(reverse) 0.097, 0.138).

## E19 Nextstrain lineage growth label (code/nextstrain_lineages.py; exp_F_nextstrain_*.csv) [exploratory]
New, fully specified Maher-style label (y = f1 >= 10 f0 and f1 >= 0.01; rule f0 > 0.1 => y = 0);
NOT a reproduction of E8 (E8 generating code not in artifact; exact Maher label not reconstructable).
- Built: 43,189 lineage-origin examples, 366 positive, 100 determined, 0 counterexamples, 77 origins.
- Evaluated (forward-chained scores available): n 41,303, P 334, m 81, rho 0.0020, 69 origins.
  10 scorers, 45 pairs: 44 certified, 0 reordered; population certificate 33/45; leader LR certified
  (possible winners = {LR}); top-3 certified. Biases |A_rep - A_att| <= 0.0012.
- Out-of-time block (origins >= 2024-01): n 18,797, P 128, m 24, rho 0.0013; 43/45 certified,
  0 reordered, pop-certified 22/45, leader LR certified, top-3 not certified.

## E20 Theory checks on FluSight (code/flusight_theory_checks.py; exp_G_*.csv)
- T7 ladder (OvR AUC, 422 pairs per class, all teams): certified pairs L0 -> L1(t=0.01):
  large_decrease 0 -> 77; decrease 86 -> 252. t=0.001: 67 / 234; t=0.05: 20 / 235.
  Certified & reordered: 0 at every level. Ladder interval contains A_att for all models (100%).
  Median z (share of determined negatives scored < 0.01): 0.997 large_decrease, 0.995 decrease;
  median q (positives < 0.01): 0.039, 0.016.
- T8 reference gap (56 team-seasons, ensemble and teams excl. baseline reference): identity residual 0.
  Median gap: uniform 0.0474, climatology -0.0011. Median deflation: uniform 0.0488, climatology -0.0010
  (range -0.018 to 0.014 vs 0.033 to 0.088). Median support error 0.000 under both references.
  Mean reference impossible mass: uniform 0.170, climatology 0.059. Worst-case deflation bound is
  loose (median 0.398 uniform, 0.110 climatology).
- T9 (Prop reversal): all 56 reordered OvR pairs satisfy |d_rep| < rho |d_det| (identity check).
  Median |d_det|: reordered 0.074, not reordered 0.048. Hypothesis "reversals involve the team with the
  most extreme A_det" is NOT supported: such a team is in 1 of 43 large_decrease reorders (the
  extreme teams are the hub's reference forecasts, A_det = 0.5).

## Correction (rev. 3) to the rev. 2 claim on separated FluSight reversals
Rev. 2 text said "9 of the 14 cases involve the team whose determined block is ranked least well".
Checked against exp_A_ovr_auc.csv: the lowest-A_det non-reference team per season (LosAlamos_NAU 2023-24,
SigSci-BECAM 2024-25, UVAFluX 2025-26, PSI-CAT_MOA 2026-27) is in only 3 of the 14 separated cases.
Correct statement: 9/14 involve UVAFluX-Ensemble, whose A_det ~ A_att (0.849 vs 0.846; 0.783 vs 0.780;
0.820 vs 0.764) while the season-median A_det is 0.953 / 0.988 / 0.982 (all teams incl. references).

## E21 Second hub: FluSight Network ILI, seasonal peak intensity (code/fsn_analysis.py --final; exp_H_fsn_*.csv)
Specification fixed in the script header before outcomes were computed.
DEVIATION: as-published ILINet vintages could not be obtained (anonymous Delphi access rate-limited to
~1 request / 20 min after 82 requests; multi-region queries 401; V5 endpoints 404 from this machine).
Main run uses FINAL weekly wILI recovered from the FSN truth file ("1 wk ahead" valid bins), so the
determined set is an EVALUATION-TIME set (uses later revisions). Backfill check (exp_H_fsn_backfill.csv,
code/fsn_backfill_check.py) on the 3 region-seasons whose vintages were obtained (2010/11 nat, hhs1, hhs2):
binned running max differs from final in 62.5% of weeks, final above published in 24%, max |diff| 1.6.
- Panel: 27 component models x 9 seasons (2010/11-2018/19), 308-363 identical items per season,
  84,942 (model,item) forecasts. Truth bin infeasible under the rule: 0 in every season (eps 0 vs final data).
- Log-score information gain vs uniform (Cor. log skill), median over models by 5-week phase 0..6:
  gap 0.095, 0.125, 0.121, 0.073, 0.020, 0.128, 0.213; deflation 0.104 -> 0.537; support error
  -0.009 -> -0.438 (phase 4); impossible mass 0.010 -> 0.240 (phase 4). Residual identity exact.
- Events peak >= tau, tau in {2,...,6}: evaluable season counts 1,5,9,8,7; rho 0.31-0.72; cex 0.
  Pairs 10,530 (351 per season-tau). L0 certified 70 (all tau=4); L1 (t=0.01) 3,128
  (tau 2..6: 55, 625, 879, 824, 745); t=0.001: 3,007; t=0.05: 3,194. Certified & reordered: 0 at every level.
  Reordered 1,049; separated before correction (>=97.5% of 200 week-block resamples) and reordered: 510
  (487 without Delphi_Uniform).
- T9: identity holds for all 1,049 reorders. Median A_det over all models 0.991; 7 models with median A_det
  < 0.9 (ReichLab_kcde x2 0.65/0.66, ReichLab_kde 0.80, Protea_Kudu 0.83, Delphi_EmpiricalTrajectories,
  Delphi_Uniform 0.5, FluX_ARLR 0.5) are in 45.9% of pairs but 94.3% of separated reorders (62% of reorders).

## E22 Multiplicity correction for the second hub (code/fsn_multiplicity.py; exp_H_fsn_multiplicity.csv)
Week-block bootstrap SE of Delta_rep (B = 1000 per season), two-sided normal p-values, all 10,530 pairs.
- Reordered pairs whose reported ordering is significant: raw p<=0.05 512; BH (FDR 0.05, all pairs) 486;
  Holm over the 1,049 reordered pairs 305; Holm over ALL 10,530 pairs (primary) 263.
  (Uncorrected 97.5%-of-200 rule gave 510; agreement with raw p<=0.05: 500 both, 10/12 discordant.)
- Holm-surviving reversals by tau 2..6: 1, 14, 51, 85, 112; present in 9 of 9 seasons.
- Share involving the 7 models with median A_det < 0.9: Holm-all 99.6%, Holm-reordered 99.7%, BH 95.9%
  (these models are in 45.9% of all pairs).
- Largest Holm-adjusted-significant raw p: 7.6e-6.

## E23 Multiplicity correction for FluSight separated reversals (code/flusight_multiplicity.py; exp_A_multiplicity.csv)
Same method as E22: week-block bootstrap SE (B = 1000), two-sided normal p-values, for both the
reported (p_rep) and the corrected (p_att) gap. Family = all non-reference pairs x {large_decrease,
decrease} x 4 seasons = 732. Reordered pairs: 55 (42 large_decrease, 13 decrease).
- Holm over all 732 (primary): 0 reordered pairs significant, on either the reported or the corrected gap.
- BH (FDR 0.05): 5 reported + 5 corrected, all large_decrease. Raw p <= 0.05: 6 + 6.
  Reported (BH): 2023-24 UMass vs UVAFluX p 0.00015; MIGHTE vs UVAFluX 0.00179; CEPH vs UVAFluX 0.00397;
  SGroup vs SigSci-TSENS 0.00806; 2024-25 baseline_cat vs SigSci-TSENS 0.00845.
  Corrected (BH): 2023-24 UVAFluX vs SigSci-TSENS 0.00012; 2024-25 UVAFluX vs baseline_cat 0.00169,
  UVAFluX vs SigSci-TSENS 0.00378; 2025-26 baseline_cat vs UVAFluX 0.00038, baseline_cat vs PSI-PROF_MOA 0.02183.
- UVAFluX in 7 of the 10 BH cases (9 of the 14 uncorrected cases).
- NEGATIVE FINDING, reported in the paper: FluSight alone does not establish a multiplicity-corrected
  separated reversal. The 263 Holm-significant reversals all come from the second hub (E22).
  Fig 1(c) now marks separated reversals by Holm over all pairs for both hubs.

# Revision 4 (master prompt "9/10"): theory rewrite, feasibility audit, classification study

## E24 Theory tests (code/test_supportaudit.py; supportaudit/certify.py)
39/39 tests pass (26 supportaudit + 13 ceilingaudit). New in rev. 4: exhaustive small-case checks of
the AUC lattice segment with ties (L2), linear extensions / rank ranges / ranking counts vs brute force
(T1), the reversal impossibility under arbitrary shares (20,000 random draws) and a disclosure that
identifies one (T2), the K-level disclosure lower bound and its attainment by quantisation (T3), the
robust interval (T4) and the size of the population test at the boundary (P5).
CORRECTION found by the tests: rev. 3 Thm A.4(1) ("model-specific shares can certify a reversal") is
false. Published scores never identify a reversal (each interval contains its own reported score).
Replaced by Theorem 2.1 (impossibility). See review/theorem_audit.md.

## E25 FluSight real-time membership audit (code/flusight_vintage_audit.py; exp_I_flusight_vintage.csv)
Rule recomputed from the as-of vintages of target-data/time-series.parquet (latest as_of <= reference
date - lag). Two vintages: strict (lag 3 d, Wednesday deadline), lenient (lag 0).
- Rows with a known real-time baseline: strict 111,800, lenient 118,160 of 175,495 (rest unaudited).
- det_both, lenient, 4 seasons: final flagged 46,146; real-time flagged 24,984; both 24,110;
  final-only 22,036 (21,935 because the real-time baseline is unknown); real-time-only 874;
  real-time counterexamples 29 (strict 46, of 23,836 flagged). Final-data counterexamples 0.
- Baseline count revised in 44-79% of audited rows (by season). => FluSight is Category II.

## E26 FluSight robust certificates under the real-time partition (code/flusight_realtime.py;
exp_I_flusight_realtime_pairs.csv, _summary.csv)
Panel restricted to audited items; 366 non-reference pairs per class over four seasons.
- decrease: naive (final rho) certified 49, robust (real-time w=(1-pi)(1-rho)) 33; certified and
  reordered under the real-time partition: 0 and 0. Reordered: 11 (final) vs 12 (real-time).
- large_decrease: certified 0 / 0; reordered 42 vs 44 (lenient), 43 vs 46 (strict).
- rho median: decrease 0.252 final vs 0.261 real-time; large_decrease 0.690 vs 0.725; pi_rt max 0.018.

## E27 FluSight Network membership audit (code/fsn_membership_audit.py; exp_I_fsn_membership.csv,
exp_I_fsn_robust_cert.csv) [exploratory: 3 region-seasons with vintages; SUPERSEDED by E32,
which covers all 99 region-seasons and overwrote these two CSVs]
- 480 (unit, tau) memberships: 8 disagree (1.67%), all misses (flagged on final data only); 0 real-time
  counterexamples. Clopper-Pearson 95% upper bound on the disagreement rate 0.0299.
- Robust certificate with w_bar = (1-e)(1-(rho+e)), e = 0.0299: 41 of the 70 published-score
  certificates survive; robust-certified and reordered: 0.

## Correction (rev. 4) to E21/E22: reversals vs ties on the second hub
E21/E22 counted a pair as "reordered" when sign(d_rep) != sign(d_att), which also counts pairs
whose honest AUCs tie exactly (often both 1.0 on small attainable sets, e.g. 2013/14 tau = 6) and
pairs whose reported AUCs tie. Recounted from exp_H_fsn_multiplicity.csv with the strict
definition d_rep * d_att < 0:
- strict reversals 1,004 (not 1,049); honest ties after correction 41; reported ties 4.
- Holm over all 10,530 pairs: 230 strict reversals significant before correction (not 263);
  the other 33 Holm-significant cases become exact ties. BH: 450 (not 486).
- 99.6% of the 230 involve the 7 models with median A_det < 0.9 (45.9% of all pairs); all 9
  seasons; by tau 2..6: 1, 14, 51, 75, 89.
- Certified (L0) and strictly reversed: 0. FluSight has no ties (55 strict reversals).
The paper now reports strict reversals and ties separately; ranking_stability.py, disclosure_bits.py
and make_figures_v2.py use the strict definition.

## E32 FluSight Network with real-time membership, all 99 region-seasons (2026-12-22)
Vintages: code/fsn_vintages.py with a free Delphi Epidata key (fluview, issues within each
season, one region per request); 99 of 99 region-season files cached in <data>/fsn/vintage_cache.
The first keyed run stopped at 2012/13 with HTTP 401; the identical request then succeeded with
the old key, a new key and anonymously (transient throttle). fsn_vintages.py now retries on 401
and paces keyed requests at 3 s.
BUG FOUND AND FIXED in fsn_backfill_check.py: the loop over forecast weeks had no end-of-season
cap, so with more than one season cached, later seasons' issues entered the running maximum
(first output: 31% disagreement, revisions up to 10.5 points). With only 2010/11 cached (E27)
the bug could not act, so E27's numbers were correct for what they covered. Fixed: weeks are
issues in [s*100+41, (s+1)*100+20].
- Backfill (fixed): binned running maximum as published differs from final in 54.9% of weeks;
  final above published in 20%; max |diff| 2.6 points.
- Membership audit (fsn_membership_audit.py; exp_I_fsn_membership.csv, exp_I_fsn_robust_cert.csv
  overwritten; the 3-region-season versions are superseded): 15,895 (week, tau) units;
  277 disagree (1.74%; CP95 0.0192): 86 final-only, 191 real-time-only. Real-time flags 6,677,
  counterexamples 61 (0.91%; CP95 0.0113): tau 3: 3, 4: 29, 5: 13, 6: 16.
  Robust certificate at e = 0.0192: 51 of 70 published-score certificates kept; robust and
  reordered 0.
- Full analysis with the real-time determined set (fsn_analysis.py WITHOUT --final;
  results/fsn_realtime/exp_H_fsn_*.csv): 30 boards; median rho 0.629 (final 0.631); boards
  with real-time counterexamples 14 of 30 (61 cex units of 3,456 determined units).
  L0 certified 70 (same as final), certified & strictly reversed 0, certified & tied 0.
  Strict reversals 1,028 (final 1,004; 806 in both, 198 final-only, 222 real-time-only);
  honest ties 168 (final 41). Two-count (L1) certificates are not computed on boards with a
  counterexample (Theorem 3(iv) assumes exactness): 2,064 at t = 0.01 on the other boards.
- Multiplicity (fsn_multiplicity.py --vintage; results/fsn_realtime/exp_H_fsn_multiplicity.csv):
  Holm over all pairs, strict reversals significant before correction: 173 (final 230); all 9
  seasons; by tau 2..6: 3, 11, 26, 60, 73. BH: 446 (final 450). 167 of 173 (96.5%) involve the
  same 7 low-A_det models (45.9% of pairs).
BUG FOUND AND FIXED in supportaudit/certify.py interval(): at m_rep = 1 exactly, the lower end
(m - (1-w))/w could exceed the upper end 1 by one rounding step, so pair_certified() declared
spurious certificates against such a model. Seen only in the first real-time run (24 "certified
and reordered" pairs, all exact honest ties on 2018/19, tau = 6; 225 spurious certificates in
total). Fix: lower end = min(lower, upper). Regression test added (40 tests pass). Every stored
certificate in results/ was re-checked against the exact condition |d_rep| > rho:
exp_A_ovr_pairs 86/86, exp_B_grid_pairs 194/194, exp_C_readmission_pairs 4/4,
exp_F_nextstrain_pairs 87/87, exp_H_fsn_pairs 70/70, exp_H_fsn_multiplicity 70/70,
exp_J_cls_pairs 1,467/1,467, exp_fig1c_pairs 1,826/1,826: no reported number was affected.
The real-time numbers above are from the rerun with the fix.

## E33 Electricity-share rule, timing audit from OWID git history (code/grid_vintage_audit.py;
exp_O_grid_vintage_audit.csv, exp_O_grid_vintage_units.csv) (2026-12-22)
Vintages: all 33 versions of owid-energy-data.csv in github.com/owid/energy-data (blobless clone
with tools/mingit; 2020-09-09 .. 2026-04-27). Data year t was introduced on 2021-01-28 (2020),
2022-02-03 (2021), 2023-03-01 (2022), 2024-05-08 (2023), 2026-01-27 (2025).
FIRST RUN WAS WRONG: it treated a (series, year) value as "first published" in whichever
version first contained it, so series added to the file later (new countries, new source
columns) brought back-filled history (origins 1987-2018) into the audit: 4,266 "auditable"
units and up to 51 real-time-only flags at g = 1.10. Those values were never real-time
information. Corrected rule: (s, t) is auditable only if it appears in the version that
introduced year t, and that version postdates the first one.
- Corrected: 475 auditable units (183 series; origins 2020: 138, 2021: 181, 2022: 156; later
  origins lack a complete outcome window, earlier ones predate the repository).
- |base_rt - base_final|: median 0.0022, 95th percentile 0.0226, max 0.0656.
- Memberships (g * base >= 1): g = 1.10: 1 final / 1 real-time; 1.25: 7 / 7; 1.50: 14 / 14.
  Disagreements 0 of 475 at every g (CP95 0.0063); real-time counterexamples 0 (CP95 0.95, 0.35,
  0.19 given 1, 7, 14 flags: the flagged sets are small).
Reading: on the auditable window the rule behaves as Category I (revisions exist but never cross
1/g); 1987-2019 origins cannot be audited.

## E34 Lineage rule, timing audit from submission dates (code/lineage_vintage_audit.py;
exp_P_lineage_vintage_audit.csv, exp_P_lineage_vintage_units.csv) (2026-12-22)
Data: Nextstrain open metadata (data.nextstrain.org/files/ncov/open/metadata.tsv.zst, 910 MB,
Last-Modified 2026-12-22; 9,448,725 records). Filters: complete collection date, country among
the 134 locations of pango_global.tsv.gz, lineage = Nextclade_pango. Real-time window counts
use sequences with submission month < origin month.
- Validation of the reconstruction (final shares from metadata vs the benchmark counts file),
  43,189 units / 77 origins: corr(f0) 0.9998, max |diff| 0.017; determined set identical
  (100 vs 100, agreement 1.0).
- Real-time coverage: median 52% of the sequences eventually collected in t-3..t-1 had been
  submitted by the start of month t.
- Determined (f0 > 0.1): final 100, real time 97; both 82; final-only (misses) 18; real-time-only
  (false flags) 15. Disagreements 33 of 43,189 (CP95 0.0010). Real-time counterexamples 0 of 97
  (CP95 0.030); final counterexamples 0.
- Robust certificates (Theorem 5.2: misses cost 1/N each; all 18 counted, N = 42,823
  negatives): all split rho 0.00198 -> 0.00240, certified 44 -> 44 of 45; 2024+ split 0.00129 ->
  0.00171, 43 -> 43 of 45. No certificate is lost.
Reading: Category II (membership depends on submission lag) with no real-time counterexample.

## E29 Classification study (code/classification_study.py, protocol/classification.json fixed before
running; summary code/classification_summary.py -> exp_J_cls_summary.csv, exp_J_cls_prev_summary.csv)
5 UCI datasets x 6 families x 3 configurations x 5 seeds; 60/20/20 splits (patient-grouped for
readmission); paired bootstrap B = 500 (patient cluster / stratified); Holm and BH over 153 pairs per board.
RUN NOTE: the single full run stopped at Covertype (pandas get_dummies on a frame with no categorical
columns). design() was fixed and Covertype was run alone (results/cls_covertype/, log.txt); its five
CSVs were appended to the main exp_J_cls_*.csv files (other datasets untouched; outputs are
deterministic given seeds). run_all.ps1 now runs all five datasets in one call.
- Rules (test split, summed over seeds): readmission documented, 1,649 flagged, 0 cex (CP95 <= 0.010);
  bank documented (duration = 0) 3 flagged, 0 cex; bank learned (duration <= 36 s in 3 seeds, <= 59 /
  <= 62 s in 2) 3,001 flagged, 2 cex (CP95 <= 0.0072); adult learned (age <= 18, all seeds) 1,460, 0 cex
  (CP95 <= 0.011); covertype learned (elevation >= 3,435-3,438 m in 3 seeds, <= 2,120-2,126 m in 2)
  506, 0 cex (CP95 <= 0.032); credit: no admissible rule in any seed.
- Documented rules on the FULL datasets (Table 1 "validation" column; checked 2026-12-22 with pandas on
  the downloaded files): readmission expired 1,652 encounters, 0 readmitted (as in E-readmission above);
  bank-additional-full.csv duration == 0: 4 of 41,188 rows, 0 "yes" (rho = 4/36,548 = 1.1e-4).
  The 1,649 / 3 above are test-split counts summed over five seeds (test sets overlap across seeds).
- rho median: readmission 0.018, bank doc 0.000, bank learned 0.059, adult 0.039, covertype 0.020.
  Mean bias (rep - honest AUC): 0.0059, 0.0000, 0.0044, 0.0033, 0.0018 (max 0.0072).
- Winner changed 0/25 boards; validation-selected configuration changed 0/25; best family changed 0/25;
  hyperparameter selection changed in 2 of 150 (family, seed, rule) cases (bank seed 3 LR, readmission
  seed 2 RF): the honest-validation choice is 0.0009 / 0.0016 WORSE on honest test AUC (noise).
- Kendall tau median (min): readmission 0.97 (0.92), bank doc 1.00 (1.00), bank learned 0.99 (0.96),
  adult 1.00 (0.99), covertype 1.00 (1.00). Top-3 overlap >= 2 of 3.
- Reversed pairs (of 765 per row): 12, 0, 7, 1, 0; Holm-significant on the reported gap: 0 everywhere.
  Pairs whose Holm significance differs between metrics: 17 (10 lost, 7 gained), 0, 25 (21 lost, 4
  gained), 4, 1.
- Certified L0 / L1 (two counts at t = 0.5): 122/129, 758/760, 0/0, 0/331, 587/720; certified and
  reversed: 0 at both levels; reversals identified by L1: 0.
- AP and P@5%: no winner change on any board; Kendall median 1.0 (0.99 bank learned for AP).
- Prevalence (keep fraction f of determined test units): readmission rho 0.018/0.009/0.005/0.002, bias
  0.0059/0.0030/0.0015/0.0006, certified per board 24.4 -> 126.6, reversals 2.4 -> 0.2; no winner change.
- Disposition-feature ablation (readmission, middle configuration; exp_J_cls_improvement.csv): reported
  gain 0.0285-0.0447, honest gain 0.0223-0.0378; share of the reported gain earned on determined units
  0.153-0.252 (median 0.198); every honest gain significant (largest p 1.4e-5). 30 (seed, family) cases.
- Disclosure (E31 method): classification total 3,825 pairs: L0 1,467, K = 8 2,860, reversals
  identified at K = 8: 0.

## E30 Population certificates on the hubs (Prop. 5; computed from exp_H_fsn_multiplicity.csv and
exp_A_multiplicity.csv with certify.population_test; rho taken as known, final data)
p = 2 Phi_bar((|d_rep| - rho)/se_boot) with the week-block bootstrap SE (B = 1000); Holm over all pairs.
- FluSight Network: 20 of 10,530 pairs population-certified (sample certificate: 70); 0 of them
  strictly reversed.
- FluSight: 9 of 732 (all decrease; sample certificate 51); 0 reversed.

## E31 Disclosure needed on real leaderboards (Theorem 3; code/disclosure_bits.py;
exp_M_disclosure_bits.csv, _summary.csv)
Remainder R = (M - wH)/(1 - w) per model; K-level disclosure = bin of R among K equal-width bins of
[0,1]; identified interval [(M-(1-w)u)/w, (M-(1-w)l)/w] always contains H (every certificate correct).
- FluSight Network (10,530 pairs; 1,004 strict reversals, 230 Holm): certified at K = 1 (published
  scores) 70; K = 2 (1 bit) 2,375; K = 4 2,747; K = 8 3,642 (two threshold counts at t = 0.01: 3,128);
  K = 16 5,539; K = 64 8,545. Reversals identified: K <= 2: 0; K = 4: 1; K = 8: 24 (8 Holm); K = 16:
  155 (44 Holm); K = 64: 511 (112 Holm). Median bits to identify a Holm-significant reversal: 6.
- FluSight (732 pairs; 55 reversals): K = 1 51; K = 2 126; K = 8 328 (counts: 293); reversals
  identified: 3 at K = 16, 20 at K = 64; median 7 bits.

## E28 Imperfect membership, adversarial controlled study (code/synthetic_membership.py;
exp_K_synthetic_membership.csv; 200 replicates per cell, n = 2000, 8 models)
Grid rho {0.1,0.3,0.5} x misses fn {0,0.1,0.3} x false flags fp {0,0.05,0.2} x flagged positives
eps {0,0.01,0.05}. Determined blocks alternate A_det ~ 1 / ~ 0 (worst case for T4).
- Naive certificate (flag taken as exact): false certifications per pair 0 whenever fn = 0 (any fp,
  eps); up to 0.218 at fn = 0.1 and 0.353 at fn = 0.3; share of replicates with a false certificate up
  to 1.00. => misses break the naive certificate; false flags and flagged positives do not.
- Robust (known miss budget): 0 false certifications in every cell.
- Audited (Clopper-Pearson from 200 audited units): max 0.0009 per pair; at most 1% of replicates
  with any false certificate (guarantee: 5%). Audit bound covers the true miss share in >= 95.5% of
  replicates in every cell.

## E36 LLM forecasting leaderboard: Prophet Arena (code/prophet_settled_audit.py, prophet_certify.py;
results/prophet/exp_Q_prophet_*.csv; 2026-12-22)
Data: Prophet-Arena-Subset-3000 (Hugging Face, MIT): 3,000 resolved Kalshi events closing 2025-06-17 to
2026-09-07, one row per event "captured at its first pre-close submission" (market book, outcomes).
The benchmark's Brier is the mean squared error over all markets of an event, then over events (paper
arXiv 2510.17638v2, Eq. 1). Per-market close_time / settlement_ts from Kalshi's public trade API
(/historical/markets, /markets; no key). Rule: determined <=> settlement_ts < snapshot_time.
- Matching: 35,670 of 35,670 markets matched by outcome name; Kalshi result = recorded outcome on all
  35,670 (0 disagreements).
- Settled before the snapshot: 854 markets (2.4%; 433 Yes, 421 No) in 152 events; closed before: 924.
  60 markets settled before the snapshot but have an event-level close_time after it (e.g. KXNHL-25,
  "Stanley Cup winner", snapshot 2025-06-17: teams eliminated in April-May were settled No then).
  735 of the 854 had an empty book at the snapshot (bid 0, ask 100). Snapshot minus settlement: median
  77 h (10%: 3.5 h, 90%: 1,380 h).
- Event-weighted rho (the benchmark's weights): 0.0168 (bootstrap over events, 95%: 0.0137-0.0202);
  events closing before 2025-10-11 (the leaderboard's window; 568 events): 0.0183 (0.0109-0.0271).
  By category: Mentions 0.056, Sci/Tech 0.074, Politics 0.043, Crypto 0.032, Sports 0.009.
- The released evaluator's default liquidity filter (skip an event if any yes_ask + no_ask > 1.03)
  keeps 1,225 of 3,000 events and leaves 2 settled markets (rho 2.8e-5). The paper does not mention a
  liquidity filter (Eq. 1 averages over all markets); its 1,367 events have 72,136 markets (52.8 per
  event; subset: 11.9 unfiltered, 7.0 filtered).
- Certificates on the paper's Table 6 (23 LLMs + market baseline, 276 pairs; Brier in [0,1], so a pair
  is ordered by published scores iff |dBrier| > rho): rho 0.0168: 104 pairs ordered (103 robust to the
  3-decimal rounding), 16 of 24 entries possible honest leaders, no LLM ordered above the market (6
  ordered below it). Window rho 0.0183: 102 pairs, 17 leaders. Lower bounds 0.0137 / 0.0109: 121 / 137
  pairs, 15 / 11 leaders; still no LLM ordered above the market.
- Market baseline (ask-implied p = yes_ask/100, as in the released evaluator; its predictions are in
  the data): all events, no filter: reported Brier 0.1812, on settled markets 0.435, on open markets
  0.1768; settled markets add 0.0073. Window: 0.1812 / 0.684 / 0.1719; settled markets add 0.0125.
  Table 6's best LLM beats the market by 0.003. Whether Table 6 scored settled markets with an
  ask-implied baseline is not stated in the paper; not claimed.
- Caveats: rho is measured on the public subset, not on the leaderboard's own events (not released);
  the snapshot is each event's FIRST submission, so later forecasts face at least as many settled
  markets (rho is a lower bound for them). No LLM prediction is used anywhere.

## E35 Deep tabular families added to the classification study (code/deep_tabular.py,
protocol/classification_deep.json, code/deep_compare.py; results/cls_deep/; 2026-12-22; added AFTER
the pre-registered run E29, same splits, seeds, rules and bootstrap)
Families added: TabResNet (d 64/128/256, blocks 2/3/4, dropout .1/.2/.3) and FT-Transformer (one token
per original feature, d_token 16/32/64, layers 1/2/2, 4 heads); AdamW, BCE, early stopping on an
internal 10% stratified holdout of the training split; CPU PyTorch 2.16, 8 threads; 3.0 h wall for all
8 families (18:46-21:42).
- Reproduction: the 450 rows of the six original families equal E29 to within 1.8e-7 AUC (val and
  test, reported and honest); original-family pairs: 3,825, 20 reordered, 1,467 certified (as E29).
- 24 configurations, 276 pairs per board, 25 boards, 6,900 pairs. Winner changed 0, validation
  selection changed 0, family winner changed 0 on every board. Hyperparameter selection changed in 3
  (family, seed, rule) cases (2 readmission, 1 bank learned).
- No deep configuration wins any board under the reported or the honest metric; validation selects a
  deep configuration on 1 readmission board, under both metrics. Honest rank of the best deep
  configuration, median by dataset: readmission 7, covertype 8, bank 9.5, adult 11 (of 24).
  Mean honest test AUC (all boards): readmission FT-T 0.6665 vs XGBoost 0.6672 (best); covertype
  ResNet 0.9335 vs LightGBM 0.9358, FT-T 0.8740.
- Reversals 44 of 6,900 (24 in pairs with a deep model), 0 Holm-significant; certified L0 2,573, 0
  certified and reversed. Holm significance changed: 72 (readmission 19, bank learned 52, adult 1).
  Kendall median >= 0.957, min 0.942.
- Determined block: readmission A_det FT-T 0.976, ResNet 0.998; bias (reported - honest) 0.0056 /
  0.0062 (other families 0.0050-0.0063). Disposition-feature gain earned on expired encounters:
  FT-T 0.186-0.271 (median 0.203), ResNet 0.171-0.222 (median 0.191); all eight families 0.153-0.271;
  every honest gain significant.
- Verdict: the deep families change nothing in E29's conclusions; they are flattered like the others.

## E37 WN18RR link prediction: candidates impossible by WordNet part of speech
(code/kg_pos_study.py, code/kg_legacy_load.py, supportaudit/certify.py; results/kg/; 2026-12-22)
Data: LibKGE copy of WN18RR (40,943 entities, 11 relations, 86,835 / 3,034 / 3,134 triples);
Princeton WNdb-3.0 (377,592 pointers). Models: the six released LibKGE checkpoints (RESCAL, TransE,
DistMult, ComplEx, ConvE, RotatE), read with a restricted loader (allow-listed unpickler for the
legacy format, weights_only torch.load for the zip format); no arbitrary code executed.
- Rule: per relation, the pointer symbol realising most triples (100% for ten relations; 31,862 of
  31,867 for derivationally related form, `+`), and the (head POS, tail POS) pairs of EVERY pointer
  with that symbol in the database. Satellite adjectives = adjectives. 232 offsets start a synset in
  two POS files; those entities get every POS (conservative). Violations: 0 of 93,003 triples in all
  splits. Category I (fixed by the source database; no outcome used).
- Train-only rule (learned from unambiguous training entities) as a contrast: 0 violations except
  similar_to, where it flags all 3 test triples (no unambiguous training pair) -> the database, not
  the training split, fixes the rule.
- rho (pooled over 6,268 test queries x candidates, filtered): 0.2354 (60,387,444 determined pairs);
  per relation 0.08 (derivational) to 0.97 (similar_to); per-query median 0.215; 2.79% of queries have
  no determined candidate; every query has >= 1,212 feasible wrong candidates.
- Reproduction vs LibKGE README (3 decimals): 22 of 24 values equal; DistMult H@1 0.41353 (pub
  0.413) and RotatE H@1 0.43953 (pub 0.439): one query of 6,268 above the rounding boundary each.
  (Earlier note "all exact" was wrong; corrected here.)
- Reported -> honest (POS-feasible candidates only): MRR rescal .4666->.4686, transe .2278->.3230,
  distmult .4518->.4536, complex .4749->.4765, conve .4416->.4466, rotate .4781->.4796. TransE H@1
  .0531->.1894. MR falls 27-30% for every model. Pooled AUC rep/hon/det e.g. transe .9550/.9578/.9458,
  rescal .8741/.8835/.8437.
- TransE: highest-scored wrong candidate is the anchor itself in 72.2% of queries; anchor-first and
  POS-impossible in 15.8%; those queries carry 86.6% of its MRR gain. In 13.6% of TransE queries the
  answer is beaten only by impossible candidates (others 0.06-0.43%).
- Pairs (15 per metric; paired bootstrap over test triples B=2000, seed 20270122; Holm per metric):
  reversals MRR 0, MR 0, AUC 0, H@10 1 (TransE-DistMult; Holm rep 0.08, hon 0.23). Holm significance
  changed: 4 (H@10 RESCAL-TransE gained; H@10 TransE-ComplEx lost; MR and AUC DistMult-ComplEx lost,
  0.0485 -> 0.1735). MRR order unchanged: RotatE > ComplEx > RESCAL > DistMult > ConvE > TransE.
  Share of the reported MRR gap removed: 37.4-42.2% for every TransE pair; <= 31% otherwise.
- Published rank metrics (Prop. A.6, certify.hits_interval / mrr_witness; exp_R_kg_rankmetric_*.csv):
  honest Hits@k identified set = [published, 1] for every model and k; MRR witness matches each
  reported MRR to 1e-13 with honest MRR 1 (m0 = 0.018). Published MRR / H@1 / H@3 / H@10 order 0 of 15
  pairs.
- Pooled AUC certificates (rho 0.2354): published scores 0/15 (all 6 possible leaders); pairwise
  disagreement D_ij (0.099-0.192; Theorem 4.4 difference constraints) 8/15; K = 2/4/8/16 levels per
  model 0/3/5/11; levels + D_ij 8/8/8/11. No certificate wrong.
- Verdict: a mainstream benchmark with large Category I support. Published rank metrics identify no
  order; with predictions the ranking of the released models survives, but significance changes on 4
  comparisons and ~40% of every gap to TransE is earned on impossible candidates.

## E38 MovieLens rule check (code/movielens_rule_check.py; NOT RUN)
- Download from files.grouplens.org failed on this machine: TLS chain issued by "InCommon
  Intermediate CA - OVG2C" is not in the Windows root store (SEC_E_UNTRUSTED_ROOT). Certificate
  checking was NOT bypassed. A Colab stage exists (colab/run_colab.py movielens). No MovieLens
  number appears in the paper; nothing is claimed until it is run.
