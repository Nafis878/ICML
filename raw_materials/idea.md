# Idea: determined subpopulations in benchmark evaluation (revision)

## Problem
Benchmarks routinely score systems on outcomes that cannot occur. A *determined
subpopulation* D is a set of evaluation rows whose label is fixed (Y = c for every
row in D) and whose membership is a function of the features alone, i.e. known
before any forecast is made. Its labels carry no information about model quality.

Canonical source: a threshold label on a bounded quantity. With f_t, f_{t+h} in
[0, U] and growth factor g > 1, Y = 1[f_{t+h} > g f_t] is 0 whenever f_t >= U/g
(Proposition: feasibility induces a determined set). Other sources: eligibility
rules (a patient who dies in hospital cannot be readmitted), censoring windows
shorter than the horizon, label clauses already implied by a feature.

Lead example: CDC FluSight categorical target. Teams give a probability over five
categories of weekly change in influenza hospital admissions (large decrease,
decrease, stable, increase, large increase). "Large decrease" at horizon h requires
the rate to fall by >= L(h) per 100k (L = 1.7, 3, 4, 5 for h = 0..3) AND the count
to fall by >= 10. Counts are >= 0, so the category is impossible whenever
y_base < max(10, L(h) * pop / 1e5). "Decrease" is impossible analogously with the
stable band S(h) = 0.3, 0.5, 0.7, 1.0 per 100k. Both conditions use only the
item's observed baseline count and the state's published population.

## Exact identities (theory)
Notation: P positives; q attainable negatives; m determined negatives;
rho = m/(q+m) (determined share of negatives, governs pairwise metrics);
phi = m/n (determined share of rows, governs additive metrics). Not interchangeable.

1. Blend identity (pairwise-linear metrics). M is pairwise-linear with kernel psi if
   M = mean over positive-negative pairs of psi(s_p, s_n). AUC is psi = 1[a>b] + 0.5*1[a=b];
   class also contains Somers' D, the concordance index, smooth surrogates sigma((a-b)/tau).
   Then M_rep = (1-rho) M_att + rho M_det exactly, finite sample. Proof: partition pairs
   by negative's membership in D. Corollary (signed bias): M_rep - M_att = rho (M_det - M_att).
   For additive metrics (Brier, log loss) the same holds with weight phi.
   AUPRC does not decompose with any fixed convex weight.
2. Exact reordering condition (pair i, j). d_att = M_att^i - M_att^j, d_det likewise,
   d_rep = (1-rho) d_att + rho d_det. Reported and honest orderings differ iff d_det
   opposes d_att in sign AND rho > rho* := |d_att| / (|d_att| + |d_det|).
3. Leaderboard stability certificate: rho_crit = min rho*_ij over anti-aligned pairs
   (infinity if none). Whole ranking unchanged iff rho < rho_crit. NOTE (revision):
   this is an exact algebraic diagnostic; it requires d_att, i.e. the corrected scores.
   Its agreement with observed orderings is guaranteed by algebra and is NOT
   presented as empirical validation; numerical agreement only confirms the code.
4. NEW (revision) Published-score certificate. Because (1-rho) d_att = d_rep - rho d_det
   and |d_det| <= B (B = 1 for AUC, any [0,1]-valued kernel, and per-row Brier),
   |d_rep| > rho B  ==>  sign(d_att) = sign(d_rep). Needs only the two published
   scores and rho (computable from the label definition). Tight: if |d_rep| <= rho B
   there is a feasible d_det (= sign(d_rep) B) that reverses the pair.
   Companion per-scorer interval from published score alone:
   (M_rep - rho*hi)/(1-rho) <= M_att <= (M_rep - rho*lo)/(1-rho), [lo,hi] = range of
   the metric on the determined block (AUC: [0,1]).
5. Grouped AUC identity: with honest weight w_t = P_t q_t and kappa_t = m_t/q_t,
   S_rep = sum w_t (A_att_t + kappa_t A_det_t) / sum w_t (1 + kappa_t). Two channels:
   score shift and reweighting. The split into channels is a Kitagawa/Oaxaca-Blinder
   shift-share decomposition with an index-number problem; the two-player Shapley
   value (average of the two orderings) is an ordering-free attribution (a proposition,
   immediate from Shapley uniqueness). Weightings g(P_t) that ignore negatives
   (w = P_t, w = 1) have zero reweighting channel; immune is not safe.
6. epsilon-determined bound: if Pr(Y=1|x) <= eps on D, |A_rep - A_att| <= rho|A_det - A_att| + pi,
   pi = realised share of positives in D, E[pi] <= eps|D|/P.
7. Drop vs keep: MSE_keep = (rho Delta)^2 + V(A,P,q+m), MSE_drop = V(A,P,q);
   keep is better iff |Delta| < Delta* = rho^{-1} sqrt(V(A,P,q) - V(A,P,q+m)).
8. Unknown U: over-estimating U (missing some determined rows) is the safer error.

## Scoring on achievable support (revision, item level)
For a categorical forecast item with probabilities p over 5 categories and one-hot
outcome o, the multi-category Brier is BS = sum_c (p_c - o_c)^2. The achievable-support
score restricts to feasible categories F and renormalises: q_c = p_c / sum_{F} p,
BS_sup = sum_{c in F} (q_c - o_c)^2 (if all mass is on impossible categories, q is
uniform over F). This is a proper score on the outcomes that could occur, defined per
item, so the item set and the denominator are unchanged.
Skill relative to a reference r: skill = 1 - mean BS / mean BS_r. The hub's reference
(FluSight-equal_cat) is uniform 0.2 over all five categories; the support-aware
reference is uniform over the feasible categories of each item.

## What the revision changes about the claims
- The original headline ("every team's Brier is ~16% better than earned") came from
  averaging squared errors over (item, category) rows and then dropping the determined
  rows from the denominator; since teams put almost no mass on impossible categories,
  that ratio is approximately 1 - phi for every team. It is a normalisation artefact and
  is withdrawn. The correct item-level comparison is the achievable-support score.
- New headline: the hub's skill scores are measured against a reference that is
  itself penalised for mass on impossible categories, and the share of items with
  impossible categories grows with horizon. Part of every team's reported skill is
  arithmetic, the overstatement grows with horizon, and the decline of skill with
  horizon is steeper than reported. For the baseline model, a conclusion changes.
- The 0.024 "offset" between the original analysis and the published report was not
  caused by data revisions: the analysis script read the report's RPS table and
  compared it with a Brier score. Both published tables are now reproduced exactly.
- The protocol file covers only the electricity and vaccination domains; the
  influenza and SARS-CoV-2 domains were analysed before it was written and are
  exploratory.
- The scorer set contained neg_cur_freq, the exact negation of cur_freq; it is removed.

## Remedies
Drop determined rows and propagate the drop into grouped weights; never mask
(forcing determined rows last sets A_det = 1, the worst case bias rho(1 - A_att));
write labels so the set is empty (join the multiplicative arm with an absolute-increase
arm by OR, as virogym2026 do); for FluSight, score each item on its achievable support
and measure skill against a support-aware reference — no change to the forecast format.
