# Feasibility audit

Each experiment's determined set is classified with the definitions in
`paper/theory_appendix.tex` (Definition A.1, `def:categories`):

- **Exactness (E):** P(Y = 1 | unit flagged) = 0 by a logical or arithmetic argument.
- **Timeliness (T):** membership can be computed from the information available when the
  prediction is made.
- **Category I** = E and T.
- **Category II** = E holds on final or revised data, but the set that could be computed at
  prediction time differs from it.
- **Category III** = an empirical regularity learned from outcomes, with an error rate ε that is
  checked on held-out data.

The identification and certification results (Lemma 2.2; Theorems 3.1, 3.3, 4.1 and 4.2) hold for the partition the
counts refer to, in every category. The category determines three things:

- what that partition *means*;
- whether a forecaster *could* have used it;
- which robust or probabilistic certificate (Theorem 4.3, Proposition 4.4) is needed to transfer the
  conclusion to the partition of interest.

Confirmatory statements in the paper are made only for:

- Category I;
- Category II where the real-time error was measured and bounded.

Everything else is labelled sensitivity or exploratory.

All numbers below come from the CSVs listed in each row.

---

## FluSight (CDC hub), rate-change categories, 2023–24 to 2026–27

**Rule.** The two decrease categories need a count fall of at least 10 and a rate fall of at
least S(h) or L(h) per 100k. A category is impossible when the baseline count is below
max{10, threshold × population / 1e5}.

**Exactness.** Exact on final data. 46,146 of 175,495 scored category rows are flagged, with 0
counterexamples. The outcome category was reconstructed for 100% of observed items.

**Timeliness — measured.** Source: `code/flusight_vintage_audit.py`,
`results/exp_I_flusight_vintage.csv`. The rule was recomputed from the `as_of` vintages of
`target-data/time-series.parquet`.

| | strict vintage (lag 3 days, Wednesday deadline) | lenient vintage (lag 0) |
|---|---|---|
| Rows with a known real-time baseline | 111,800 of 175,495 | 118,160 of 175,495 |
| Real-time-flagged rows | 23,836 | 24,984 |
| Counterexamples in those rows (positives in the real-time set) | 46 | 29 (ε̂ = 0.0012) |

- 33% of rows (lenient vintage; 36% strict) have no archived baseline vintage and are unaudited.
- Under the lenient vintage, both rules flag 24,110 rows. Another 22,036 are flagged only on
  final data, almost all (21,935) because the real-time baseline is unknown. Another 874 are
  flagged only in real time.
- The baseline count is revised in 44–79% of audited rows, depending on season. One example:
  Puerto Rico's baseline is 707 on final data against 13 in real time.

**Category: II, measured.**

**Consequence.** Source: `results/exp_I_flusight_realtime_summary.csv`; panel restricted to
audited items; 366 pairs per class.

- **decrease:**
  - the naive certificate (final ρ) certifies 49 pairs;
  - the robust certificate (real-time w = (1−π)(1−ρ)) certifies 33;
  - neither certifies a pair that is reordered under the real-time partition.
- **large decrease:** 0 pairs certified under either certificate.
- **Reordered pairs:** 11 (final) vs 12 (real-time) for decrease; 42 vs 44 (lenient) and 43 vs 46
  (strict) for large decrease.

**Limitations.**

- Unaudited rows.
- Vintage choice (two variants reported).
- The rate thresholds depend on the published population file, which is taken as fixed.

---

## FluSight Network (second hub), events "season peak ILI ≥ τ", 2010/11–2018/19

**Rule.** The peak cannot lie below the running maximum already observed. Once the running
maximum reaches τ, the event is determined (Y = 1, a determined positive).

**Exactness.** Exact on final ILINet. No outcome contradicts the rule.

**Timeliness — measured on all 99 region-seasons.** Sources:
`code/fsn_vintages.py` (Delphi Epidata, free key), `code/fsn_backfill_check.py`,
`code/fsn_membership_audit.py` → `results/exp_I_fsn_membership.csv`.

- The binned running maximum as published differs from the final one in 55% of weeks; the
  largest revision is 2.6 points.
- Over 15,895 (week, τ) units, 277 memberships disagree (1.74%; Clopper–Pearson 95% bound
  0.0192): 86 flagged only on final data, 191 only in real time.
- Real-time counterexamples: **61 of 6,677** real-time flags (0.91%; bound 0.0113). The peak was
  later revised below τ.

**Category: II, measured.**

**Consequence.** Sources: `results/exp_I_fsn_robust_cert.csv`, `results/fsn_realtime/`.

- Robust certificate at the bound: 51 of the 70 published-score certificates survive; 0 reorder.
- Full rerun with the real-time determined set (`fsn_analysis.py` without `--final`;
  `fsn_multiplicity.py --vintage`): 70 certified, 0 certified-and-reversed; 1,028 strict
  reversals (final 1,004), 173 Holm-significant (final 230), in all nine seasons; 96.5% involve
  the same seven low-A_det models.

**Limitations.** Two-count (L1) certificates are not computed on the 14 of 30 boards that
contain a real-time counterexample (the ladder assumes an exact rule).

*Pilot:* an audit on 3 region-seasons only (8 of 480 flips, bound 0.0299, 41 of 70 robust
certificates) is replaced by the full one above.

---

## Energy and vaccination grid (OWID), bounded-share growth label

**Rule.** For Y = 1[f(t+h) > g·f(t)] with f ∈ [0, U], the rule is f(t) ≥ U/g ⇒ Y = 0.

**Exactness.**

- **Electricity:** exact (a share of generation cannot exceed 1). No counterexample.
- **Vaccination:** **falsified.** The protocol uses U = 1, but OWID reports coverage above 1 for
  four series (up to 1.269). This gives one counterexample in 6 of 9 settings, at
  origins that the pre-fixed evaluability filter excludes.

**Timeliness — electricity measured where possible** (`code/grid_vintage_audit.py` →
`results/exp_O_grid_vintage_audit.csv`). The git history of github.com/owid/energy-data holds
33 versions of the file (2020-09 to 2026-04).

- A (series, year) value counts as first published only if it appears in the version that
  introduced that data year. Series added to the file later arrive with back-filled history and
  are excluded; without this exclusion, origins 1987–2018 would wrongly count as auditable.
- Auditable: 475 units at origins 2020–22 (183 series). Real-time baselines differ from the
  final ones by a median 0.0022 (95th percentile 0.023, max 0.066).
- Memberships: 0 of 475 change at any g (1, 7, 14 flags at g = 1.10, 1.25, 1.50; bound 0.0063).
  Real-time counterexamples: 0.
- Origins before 2020 cannot be audited: their first-published values are not archived.

**Category.**

- **Electricity: I on the auditable window** (revisions exist but never cross 1/g); earlier
  origins unaudited.
- **Vaccination: rule falsified as specified (evaluated windows unaffected).** Timing not
  audited (the rule already fails on exactness).

**Limitations.**

- The protocol has no public timestamp.
- Deviations are logged in `README.md`.
- The electricity flagged sets at audited origins are small (1–14 units), so the bound on the
  real-time counterexample rate is weak (0.19–0.95); the membership-change bound (0.006) is
  the informative one.

---

## Readmission (UCI Diabetes 130-US), 30-day readmission

**Rule.** Discharge disposition "expired" (codes 11, 19, 20, 21) ⇒ not readmitted.

**Exactness.** Exact: a patient who died cannot be readmitted. 1,652 expired encounters, 0
followed by a 30-day readmission.

**Timeliness.** Disposition is recorded at discharge, before the readmission window.

**Category: I.**

**Sensitivity.** Hospice discharge is *nearly* determined: 771 encounters, 43 readmitted. That
case is treated as ε-determined (Proposition H.1), not as determined.

**Limitations.** Coding errors in the disposition field cannot be ruled out. None is observed.

---

## Bank Marketing (UCI 222), term-deposit subscription

**Rule (documented by the donors).** "If duration = 0 then y = 'no'." 4 of 41,188 calls.

**Exactness.** Exact by the data definition.

**Timeliness.** Holds relative to the benchmark's feature set. However, duration is only known
after the call, and the donors advise discarding it for realistic prediction.

**Category: I relative to the benchmark (timing caveat).** ρ is about 1e-4, so nothing can
change. This is the "where it does not matter" case.

---

## Lineage growth label (Nextstrain open counts), exploratory

**Rule.** A baseline global share above 0.1 cannot grow tenfold (share ≤ 1).

**Exactness.** Exact. 100 flagged, 0 positive.

**Timeliness — measured** (`code/lineage_vintage_audit.py` →
`results/exp_P_lineage_vintage_audit.csv`). Real-time counts were rebuilt from the Nextstrain
open metadata (9,358,039 sequences with collection and submission dates): at origin t only sequences submitted
before month t count.

- Validation: final shares rebuilt from the metadata match the benchmark's counts file
  (correlation 0.9998, max difference 0.017, identical determined set of 100).
- A median 52% of the eventual sequences had been submitted by each origin.
- Real-time flags 97 (final 100): 82 both, 18 misses, 15 false flags; 33 of 43,189 memberships
  change (bound 0.0010). Real-time counterexamples: 0 of 97 (bound 0.030).
- Robust certificate (misses cost 1/N): all 87 published-score certificates survive.

**Category: II, measured.** ρ = 0.002.

---

## ICLR reviewer benchmark

**Rule.** Maximum reviewer rating ≤ 5 ⇒ not accepted. This is an empirical regularity: 87 of 87
in the sample, with no logical guarantee.

**Category: III.** ε̂ = 0 on 87. The Clopper–Pearson 95% upper bound is 0.034.

**Limitations.** The rule is learned on the evaluation data itself. This dataset is used only as
an illustration.

---

## Prophet Arena (LLM forecasting leaderboard)

**Rule.** A Kalshi market is determined if it had settled before the benchmark's snapshot (the
event's first pre-close submission). Settlement times come from Kalshi's public trade API.
Determined units can be Yes or No. The benchmark's metric is Brier, a row-wise kernel, so the
decomposition needs only that the outcome is fixed before the forecast; its sign does not matter.

**Validation.** All 35,670 markets of the 3,000-event public sample matched Kalshi's records. The
settled result equals the recorded outcome on all 35,670. 854 markets (433 Yes, 421 No) settled
before the snapshot, a median 77 h earlier.

**Category: I** (exact, and public at the snapshot). Event-weighted ρ = 0.0168 (95% 0.0137–0.0202);
0.0183 (0.0109–0.0271) in the leaderboard's window (events closing before 2025-10-11).

**Limitations.**
- ρ is measured on the public sample, not on the leaderboard's own 1,367 events, which are not
  released.
- The released evaluator's default liquidity filter removes 59% of events and all but 2 settled
  markets. The leaderboard paper does not describe this filter. Whether the published table is
  affected therefore depends on a scoring detail that is not public.
- No LLM prediction is public. Only published-score certificates are computed.

---

## Classification study (`code/classification_study.py`, `protocol/classification.json`)

The protocol was fixed before running.

- **Documented rules (Category I):** readmission (expired) and bank (duration = 0).
- **Empirical search (Category III):** a pre-specified single-feature rule search on the
  *training* split only, with zero training counterexamples, coverage ≥ max(30, 0.5% of the
  class), and the largest coverage chosen. The rule is validated on the held-out test split
  (counterexamples, Clopper–Pearson 95% bound).
- If the search finds nothing, the dataset is reported as having no determined support. No rule
  is invented.

Per-dataset results are in `results/exp_J_cls_rules.csv`. Counts are test-split totals over
five seeds; ε95 is the Clopper–Pearson upper bound.

| Dataset | Rule | Category | Flagged (test, 5 seeds) | Counterexamples | ε95 (max) | Verdict |
|---|---|---|---|---|---|---|
| Readmission | expired disposition (documented) | I | 1,649 | 0 | 0.010 | exact and timely |
| Bank | duration = 0 (documented) | I (timing caveat) | 3 | 0 | – | exact; ρ ≈ 0, so nothing changes |
| Bank | duration ≤ 36 s (3 seeds), ≤ 59 / ≤ 62 s (2 seeds) | III | 3,001 | 2 | 0.007 | regularity; post-call feature |
| Adult | age ≤ 18 ⇒ income ≤ 50K (all seeds) | III | 1,460 | 0 | 0.011 | regularity; not logically exact |
| Covertype | elevation ≥ 3,435–3,438 m (3 seeds) or ≤ 2,120–2,126 m (2 seeds) ⇒ not lodgepole pine | III | 506 | 0 | 0.032 | ecological regularity; threshold varies by seed |
| Credit default | none admissible in any seed | – | 0 | – | – | **no determined support; reported = honest** |

No learned rule is presented as exact. Statements about learned rules carry the probabilistic
guarantee of Theorem 4.3(iv) at the ε95 bound.

## WN18RR link prediction (knowledge graph)

- **Label.** For a query (h, r, ?) or (?, r, t), a candidate entity is the answer iff the triple
  is in WN18RR (filtered setting: other known answers are removed, as in LibKGE).
- **Rule.** Each of the 11 relations is one WordNet 3.0 pointer type: the forward pointer that
  realises its triples (`^ + %p @ @i %m -r -u & ;c $`). The allowed (head POS, tail POS) pairs
  are read from *every* pointer of that type in the WordNet 3.0 database (`WNdb-3.0`), not from
  WN18RR. A candidate is determined (cannot be the answer) iff no POS of the anchor and no POS of
  the candidate form an allowed pair.
- **Entity POS.** WN18RR ids are bare synset offsets. 40,711 offsets start a synset in exactly one
  POS file. 232 start one in two files, and some WN18RR ids merge two synsets (e.g. 01626600 is
  a noun hypernym target in some triples and the verb "cobble_up" in others). The rule treats
  such an id conservatively as every POS its offset could be.
- **Validation.**
  - 0 of 93,003 triples (train, valid, test) break the rule.
  - Pointer coverage is 100% for 10 relations and 31,862/31,867 for derivationally related
    form, which allows nearly every POS pair.
  - No test answer is ever a determined candidate; the script stops if one is.
  - A rule learned from the training triples alone (Category III check) differs only for
    `_similar_to`, whose training triples all involve merged ids.
- **Timing.** The schema (WordNet 3.0, 2006) predates the benchmark and every model.
  **Category I.**
- **Share.** ρ = 0.235 of all (query, candidate) pairs, pooled over the 6,268 test queries.
- **Guarantee.** Exact. Every statement about determined candidates holds with certainty.
- **Limitations.**
  - POS is the only rule used. A "the anchor is never the answer" rule would *not* be exact:
    WordNet 3.0 has 19 self-pointers among 377,592 (all derivationally related form), and WN18RR
    holds 9 self-loop triples.
  - Six released models only (LibKGE, 2020), not the current state of the art. Their published
    values are reproduced for 22 of 24 (MRR, Hits@1/3/10); DistMult and RotatE Hits@1 are one
    query of 6,268 above a rounding boundary.
- **What the published numbers identify.** MRR and Hits@k are not kernel means. 97.2% of test
  queries have at least one determined candidate, so every published MRR or Hits@k is
  consistent with an honest value of 1 (paper Prop. A.6): published rank metrics order none of
  the 15 pairs. Pooled AUC (mean rank) certifies none at ρ = 0.235.
