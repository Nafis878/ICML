# Phase 0 report: clean and reproduce

Scope: PLAN.md Phase 0 only (no new experiments). Protocol: `protocol/phase0_reproduction.md`
(amendments 1–6, each committed before the step it covers).

## 1. Result

| check | result |
|---|---|
| numbers in the text | all 1,475 numeric tokens of `paper.tex` and `theory_appendix.tex` claimed once; 0 unclaimed, 0 mismatches against `results/` (`python -I code/audit_numbers.py --results results`) |
| figure legend | Figure 2C counts equal the Table 2 totals (15,561 pairs, 1,751 certified, 1,091 reversed, 0 certified and reversed); checked by the audit |
| build | `python -I build.py paper` (or `make paper`): 24 pages, main text ends on page 7, no undefined reference or citation, no overfull box, no `\PENDING`, no Type 3 font |
| tests | 47 passed (`python -I -m pytest -q code`) |
| release scan | rebuilt PDF (text, metadata, XMP) and `submission/supplementary_code.zip` (191 files): 0 identity or drafting-note hits (`python -I build.py archive`) |
| rerun | 1,473 of 1,475 numbers reproduce from a full rerun at their printed precision, and the figure legend check passes (`--results results_rerun`). The 2 that differ depend on the run (Sec. 5). 3 of 48 stage runs failed: two whose outputs the paper does not use, and `paper_derived.py`, fixed under amendment 6 |

Audit claims by kind: 892 results recomputed from a result file, 123 protocol or code
parameters, 405 mathematical constants (335 inside theorem/proof environments, 70 registered by
hand), 53 identifiers (years, dataset ids, versions, theorem part numbers), 2 cited numbers
(checked in the source).

## 2. Numbers that did not trace to a result file, and what was done

Each was found by tracing the printed number to its source. The text now prints the logged value;
no rule, filter or threshold was changed.

| where | printed | logged value | now | cause |
|---|---|---|---|---|
| abstract, introduction, Sec. 5.5 | three bits certify 52× as many pairs | pooled over the Table 2 boards: 7,130 / 1,751 = 4.07 | 4.1×; 52× only "on the FluSight Network" | 52× was the FluSight Network ratio, not the pooled one |
| Table 2 | "Five others (23)" incl. vaccination | vaccination rule is falsified | "Four others (14)"; row recomputed (12/459, 163, 295); vaccination excluded from every total, marked in Table 7 | falsified board counted in totals |
| Sec. 5 | 6 of the 12 boards with ρ > 0.25 | 6 of 9 (`paper_derived`: `boards.rho_gt_025`) | 6 of 9 | denominator counted a different board set |
| Figure 2C | counts from a different board set | Table 2 boards | figure and caption rebuilt from `results/derived/exp_L_board_pairs.csv` | FSN ties counted as reversals, 1 lineage board, 15 readmission pairs, vaccination included |
| tab:seasons | 2024–25 S_hub h0 0.321; 2026–27 S_hub h3 0.358 | 0.32048; 0.35748 | 0.320; 0.357 | double rounding (via 0.3205, 0.3575) |
| Table 6, vaccination | coverage above 1 "(e.g. 1.196)" | maximum 1.2689 (`exp_S_data_counts`) | "(up to 1.269)" | 1.196 not reproduced by the recount |
| App. hubs, two-count disclosure | "Certified and reordered: 0 at every threshold … the counts identify no reversal" | FSN at t = 0.05: 1 reversal identified | text states 0, 0, 1 and that the one is between two models outside the seven | Delphi_ExtendedDeltaDensity vs UA_EpiCos, 2013/14, τ = 4; no wrong certificate (every count interval contains the honest AUC) |
| App. cls, deep extension | "3.0 hours for all eight families" | per-configuration fit times sum to 2.19 h | "model fitting took 2.2 hours (sum of the per-configuration times in the run log)" | 3.0 h was a wall-clock note in the experiment log only |
| App. grid | "A_det ≥ 0.98" | lowest per-scorer mean 0.9796; single settings down to 0.943 | "mean A_det over the settings 0.98–1.00" | rounding presented as a bound |
| App. FluSight real time | "real-time π ≤ 0.018" | maximum 0.018484 | "largest real-time π 0.018" | rounding presented as a bound |
| App. FluSight reproduction | "… and raw Brier skill against FluSight-equal_cat match the published values" | no logged comparison | clause removed | untraced claim |

## 3. Uncertain items that reproduced

- Lineage robust certificate: recount under amendment 4 gives 44/45 (all origins) and 43/45
  (2024+), 87 in total, all surviving ρ + misses/N. PASS.
- Median-team A_det 0.95–0.99 on FluSight large decrease: reproduces (0.953, 0.988, 0.982) when
  the median is over all models including the hub's references, which is the definition of the
  original run; `code/paper_derived.py` records it. Excluding references gives 0.9556 as the
  lowest value (also inside the printed range).
- Prophet Arena: the 24 transcribed rows of `results/prophet/prophet_table6_published.csv` match
  Table 6 of arXiv 2510.17638v2 exactly (Brier and CI half-width; read from the arXiv HTML
  version, the PDF text could not be extracted by the fetch tool). The citation `[Table~6]` is
  correct, and "1,367 events" and "72,136 markets" are in the source (section "The Full Prophet
  Arena Pipeline").

## 4. Other changes to the text (no number changed)

- "four seasons" → "three full seasons and part of a fourth"; tab:seasons marks 2026–27 as
  partial (reference dates 2026-10-10 to 2026-12-12, 10 weeks, from
  `exp_A_season_coverage.csv`).
- Fig. 2A caption: the item is called schematic.
- MRR wording in the WN18RR sentence ("of every MRR gap").
- Formatting: 6{,}677 and 43{,}189.
- Bibliography: `reich2019` duplicate removed, citation points to `reich2019pnas`.
- `review/feasibility_audit.md` path in the text → "the supplementary archive
  (`docs/feasibility_audit.md`)".
- Removed drafting history: "An earlier version of this analysis counted the ties as reversals
  (1,049 and 263)"; three "Revision 3 …" notes in the theory appendix (the corrected statements
  stay: both endpoints are attained exactly; model-specific shares cannot certify a reversal; the
  population test replaces the union bound); two comments naming revisions.

## 5. Rerun from public data

### Run

- The command of the protocol, into `results_rerun/` and `results_rerun/figs/`, from the cached
  data. Started 2026-12-22 at 23:52; the last stage ended 2026-12-23 at 04:23. `results_rerun/run_stages.txt`
  logs 48 stage runs, 45 with exit 0; stage times sum to 240 minutes, 168 of them the resumed deep
  extension.
- **Interrupted (amendment 5).** The run was killed from outside at about 01:29, 28 minutes into
  the deep extension (readmission, seed 2). No stage had failed. The remaining commands ran in two
  continuations. The first ran the four recount stages added to `run_all.ps1` after the run
  started, and stopped on a file lock while logging `data_counts.py`. That stage's output was
  complete; its lost log line is recorded as a note. The lock was probably my own read of the log
  file. The second continuation resumed the deep extension with its `--resume` flag and ran the
  rest.
- **Missing console logs (amendment 6).** `paper_derived.py` failed. Six values the paper quotes
  come from the console output of a stage, which `run_all.ps1` did not save (the logged copies were
  saved by hand). `run_all.ps1` now saves the output of those six stages. For this rerun, each file
  was cut verbatim from the rerun's own run logs at line ranges fixed in amendment 6, checked
  against its first line, its last line and the line after it (`audit/extract_stage_logs.py`,
  record in `audit/rerun_stage_logs.csv`). `paper_derived.py` then ran with exit 0. No stage was
  repeated.
- **Code edited while the run was going.** Revision labels were removed from the docstrings and
  comments of 14 code files and `requirements.txt`; that edit changed no code line. Three planned
  code changes reached stages that ran later:
  - the electricity label in `ranking_stability.py` (plan step 4.7);
  - Figure 2C built from the Table 2 boards (`make_figures_v2.py`, step 4.5);
  - the overview figure reading its three printed counts from result files (`make_figures.py`).

  The stages added to `run_all.ps1` after the start were run by the continuations (amendment 5).
  All of this was checked with `git diff --ignore-cr-at-eol` against `b501519`, the commit at the
  start of the run.

### Failed stages

| stage | cause | effect on the paper |
|---|---|---|
| `recheck_external.py` | needs `exp_aiscientist_leaderboard.csv`, a first-revision file that no stage makes | none (output unused) |
| `fsn_download.py` | the Delphi Epidata request for `fluview`, region `hhs10`, failed (RuntimeError) | none: the FluSight Network stages used the cached vintages, as the protocol states |
| `paper_derived.py` | `kg/log.txt` missing | fixed under amendment 6 (above) |

### Files (`audit/rerun_manifest.csv`)

176 files: 87 byte-identical, 29 differ, 55 only in `results/`, 5 only in the rerun (run logs and
resume checkpoints).

| difference | files | largest |
|---|---|---|
| floating point, classification study | 12 `exp_J_cls_*` files (main and deep) | 3.6e-7 in a fitted score (main), 1.8e-6 (deep); 3.8e-5 in a pair statistic |
| the same, carried into the disclosure and board files | `exp_M_disclosure_bits.csv`, `derived/exp_L_board_pairs.csv`, `derived/exp_fig2c_pairs.csv` | 6e-8, Adult board only |
| floating point, FluSight bootstrap and decomposition | 4 `exp_flusight_*` files | 6e-17 |
| label | `exp_L_ranking_stability.csv`, `..._summary.csv` | "grid electricity (II)" becomes "(I)": the intended code fix (plan step 4.7), 10 cells |
| bytes only | `kg/exp_R_kg_queries.csv.gz` | same values |
| console logs | the six of amendment 6 | timings; the logged copies also hold stderr warnings |
| derived values | `derived/paper_derived.csv` | 2 of 320 values (below) |

Every classification difference comes from one configuration: random forest with fully grown
trees (`min_samples_leaf=1`, `n_jobs=-1`) on Adult, in all five seeds. Every other row of every
family is identical, the two deep families included. This fits a summation order of the parallel
trees' probabilities that changes between runs; I did not test that further.

The logged classification study ran in two calls (the first stopped at Covertype; Covertype was
run alone in `results/cls_covertype/` and its rows appended to the main files, E-log). The rerun
runs all five datasets in one call and matches the assembled files within the differences above.

### Paper numbers (`audit/number_audit_results_rerun.csv`)

| where | printed | logged | rerun | why |
|---|---|---|---|---|
| App. classification, deep extension (`paper.tex:815`) | model fitting took 2.2 hours | 2.19 h | 2.31 h | a sum of per-configuration wall-clock times |
| same paragraph (`paper.tex:817`) | the six original families reproduce the pre-registered run to within 1.8×10⁻⁷ AUC | 1.80e-7 | 2.39e-7 | the random-forest rows above, compared between the main and the deep run |

All other 1,473 numbers, and the figure legend check, reproduce. Nothing was tuned.

### Logged files the rerun does not make (left out of the archive)

55 files: 35 first-revision tables that no stage of `run_all.ps1` produces; 14 console logs of
stages the paper does not quote; 6 files of the separate Covertype run. None is read by the paper
or the audit: the audit finds every source in the rerun, which lacks them.

## 6. Deviations from the plan, and decisions for you

- **Registry format.** `audit/numbers_registry.py` (a Python list of anchored claims with
  computed expressions) instead of a CSV; a CSV would have needed its own expression language.
  `CLAUDE.md` now names the `.py` file.
- **`results/derived/`.** Deterministic build outputs (`paper_totals.csv`, `paper_derived.csv`,
  `exp_L_board_pairs.csv`, `exp_fig2c_pairs.csv`) are rewritten by every build. Every other result
  file is logged and never edited; new recounts went to new files.
- **Definitions fixed by the audit.** Table 1's lineage ρ is that of the all-origins board; the
  median-team A_det includes reference models (Sec. 3).
- **Hard-coded constant.** `code/ranking_stability.py` uses ρ = 87/316 for ICLR (code, not paper
  text; equals the logged counts).
- **Earlier overwrite (rule 5 history).** `results/exp_I_fsn_membership.csv` now holds the full
  99-region-season audit; the pilot on 3 region-seasons (8 of 480 flips, bound 0.0299, 41 of 70
  robust certificates) survives only in the experiment log. This predates the PLAN rules.
- **Legacy stages.** `recheck_external.py` and `published_score_bound.py` read first-revision
  files; nothing in the paper uses their outputs. `recheck_external.py` fails in a fresh rerun
  (input missing). Removing both from `run_all.ps1` is a Phase 1 decision.
- **Archive.** `code/make_archive.py` ships only result files the rerun regenerated (the six
  console logs of amendment 6 included), plus the transcribed Prophet table; files with no generating code (first-revision synthetic grid, the
  Maher label) are left out and listed by the script. `environment.lock.json` is left out (a
  Colab pyarrow lock for Python 3.13 on Linux, not the environment of the results). The protocol
  files keep their "(revision 4)" label in the repository (pre-registration records); the archive
  copy drops it. Absolute paths of this machine in result logs become `<root>/` in the archive
  copy, including one cut short in a PowerShell error record of `log_classification.txt`.
  `paper.tex` and `theory_appendix.tex` are shipped so reviewers can run the audit. The release
  scan allows three known false positives by their exact context: the template's anonymous
  author address, the definition of the `\PENDING` macro, and "inflated reviewer scores" (the
  ICLR benchmark under study). No pattern was weakened. The archive README quotes the rerun
  result (1,473 of 1,475) from `audit/number_audit_results_rerun.csv`; it is not paper text.
- **`docs/feasibility_audit.md`.** Archive copy of `review/feasibility_audit.md`, checked against
  the result files: 1.196 → 1.269; "about 30%" of rows without a vintage → 33% (36% strict);
  9,448,725 metadata records (in no log) → 9,358,039 (`exp_S_data_counts`); theorem numbers
  updated to the current paper; log references and revision notes removed. "9 self-loop triples"
  in WN18RR was confirmed by a direct count of the data files, not a result file.
- **Code comments.** Revision markers removed from 15 code comments, `run_all.ps1` and
  `requirements.txt`; E-numbers kept. The edit had also rewritten every line ending of
  `classification_study.py` and `test_supportaudit.py` as CRLF; the original mixed endings are
  restored, so their diffs show the 2 changed lines each.
- **Decision: the two run-dependent numbers.** They describe the logged run, and the text says
  so for the fitting time. Options: keep them (the audit passes on `results/`, the rerun lists
  them); or word them so they hold for any run (e.g. "about two hours"; "to within 10⁻⁶ AUC");
  or make the random forest's prediction single-threaded so the agreement becomes exact, which
  would need a new run (Phase 1). Your call.
- **Console logs as sources.** Six numbers come from saved console output rather than a result
  table. `run_all.ps1` now saves those logs. Writing the values into result tables instead is a
  possible Phase 1 change.
- **Public repository.** The public GitHub repository under your account carries the paper title
  and PDFs, and after a push would carry `PLAN.md`, `CLAUDE.md` and this report. Making it private
  during review is your decision; nothing has been pushed since revision 6.

## 7. Spelled-out numbers (not covered by the audit)

The audit checks digits only. These 127 number words should be checked by hand:

- `paper.tex:85`: thirteen public benchmarks
- `paper.tex:87`: six models; nine
- `paper.tex:89`: three bits per
- `paper.tex:104`: two entries can
- `paper.tex:108`: four stages on
- `paper.tex:115`: five categories of
- `paper.tex:116`: two decrease categories; ten
- `paper.tex:149`: thirteen
- `paper.tex:150`: two influenza forecasting
- `paper.tex:154`: six released models
- `paper.tex:159`: three bits per
- `paper.tex:264`: two models that
- `paper.tex:268`: two theorems say
- `paper.tex:290`: Two counts at
- `paper.tex:297`: two models disagree
- `paper.tex:309`: Four models
- `paper.tex:350`: four stages of
- `paper.tex:357`: four stages of
- `paper.tex:387`: five categories of
- `paper.tex:388`: nine seasons
- `paper.tex:400`: nine seasons
- `paper.tex:402`: Seven models with
- `paper.tex:421`: two nouns or; two verbs; two verbs
- `paper.tex:425`: six released LibKGE
- `paper.tex:428`: three decimals; two are one
- `paper.tex:439`: Four comparisons change
- `paper.tex:461`: Two caveats bound
- `paper.tex:464`: two settled markets
- `paper.tex:470`: Five UCI datasets
- `paper.tex:472`: two documented
- `paper.tex:474`: Six families with; three configurations each; five seeds
- `paper.tex:476`: three
- `paper.tex:485`: Two deep
- `paper.tex:496`: three bits per
- `paper.tex:497`: Four others
- `paper.tex:511`: Four others
- `paper.tex:527`: Three bits per
- `paper.tex:528`: two threshold counts
- `paper.tex:529`: three bits certify
- `paper.tex:530`: Six bits identify
- `paper.tex:532`: three bits per; four
- `paper.tex:549`: two threshold counts
- `paper.tex:572`: two
- `paper.tex:576`: two
- `paper.tex:604`: three bits certified
- `paper.tex:618`: six released models
- `paper.tex:632`: five UCI
- `paper.tex:692`: tenfold
- `paper.tex:700`: four stages of
- `paper.tex:710`: two
- `paper.tex:733`: two counts of
- `paper.tex:746`: five seeds
- `paper.tex:774`: five seeds per
- `paper.tex:779`: two metrics
- `paper.tex:780`: three bits per
- `paper.tex:812`: four heads
- `paper.tex:815`: eight CPU threads; eight families
- `paper.tex:816`: six original families
- `paper.tex:835`: three full seasons
- `paper.tex:844`: Two
- `paper.tex:848`: two models outside; seven
- `paper.tex:849`: seven models behind
- `paper.tex:860`: two honest AUCs
- `paper.tex:861`: seven models with
- `paper.tex:874`: nine seasons; seven models; Two
- `paper.tex:893`: two decimals for
- `paper.tex:908`: two weeks yields
- `paper.tex:942`: four
- `paper.tex:984`: Three deviations are
- `paper.tex:1000`: Six
- `paper.tex:1006`: six models
- `paper.tex:1009`: three months
- `paper.tex:1010`: ten times the; three and at
- `paper.tex:1011`: tenfold
- `paper.tex:1012`: ten scorers
- `paper.tex:1014`: million records with
- `paper.tex:1022`: Six released configurations
- `paper.tex:1023`: two of fifteen; six remain possible
- `paper.tex:1029`: ten relations
- `paper.tex:1030`: five still have
- `paper.tex:1032`: two part-of-speech files
- `paper.tex:1044`: three decimals
- `paper.tex:1057`: two; four; eight and sixteen
- `paper.tex:1071`: three decimals
- `paper.tex:1079`: two asks sum
- `paper.tex:1087`: eight models
- `paper.tex:1089`: half the models; half
- `paper.tex:1106`: six models
- `paper.tex:1109`: five classes
- `paper.tex:1114`: half of the
- `theory_appendix.tex:20`: Three kinds of
- `theory_appendix.tex:76`: Three behaviours
- `theory_appendix.tex:86`: Two positives scoring
- `theory_appendix.tex:114`: two models with
- `theory_appendix.tex:132`: two models
- `theory_appendix.tex:151`: half
- `theory_appendix.tex:153`: half
- `theory_appendix.tex:202`: two incomparable elements
- `theory_appendix.tex:203`: two intervals are
- `theory_appendix.tex:226`: half their
- `theory_appendix.tex:268`: two models disagree
- `theory_appendix.tex:292`: four models
- `theory_appendix.tex:317`: six pairs is
- `theory_appendix.tex:323`: Two sources of
- `theory_appendix.tex:327`: two models differ
- `theory_appendix.tex:354`: Two threshold counts
- `theory_appendix.tex:366`: two such intervals
- `theory_appendix.tex:370`: two intervals meet
- `theory_appendix.tex:441`: two events
- `theory_appendix.tex:447`: half

## 8. Commands

    python -I -m pytest -q code
    python -I build.py paper                         # make paper
    python -I code/audit_numbers.py --results results
    python -I code/audit_numbers.py --results results_rerun
    python -I code/rerun_manifest.py --logged results --rerun results_rerun
    python -I audit/extract_stage_logs.py --rerun results_rerun   # once, for this rerun (amendment 6)
    python -I build.py archive                       # archive + release scan
