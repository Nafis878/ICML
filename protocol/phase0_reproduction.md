# Phase 0 reproduction protocol

Written and committed before the rerun starts (PLAN.md rule 3).

## Hypothesis

Every number printed in the paper (main text and both appendices) is reproduced by a fresh run of
`run_all.ps1` from the cached public data, at the precision at which it is printed.

## Pass / fail rule

- A number **passes** if the value computed from the rerun result files, rounded and formatted as
  printed in the paper, equals the printed text.
- A number **fails** if it differs, or if its source file or row is missing from the rerun.
- Every failure is listed in `audit/phase0_report.md`. Nothing is tuned, re-seeded or re-filtered
  to make a number match, and no logged result file under `results/` is edited (rule 5).
- A stage that fails is logged in `results_rerun/run_failures.txt` and reported. It is not patched
  during the run.

## What is compared

`code/audit_numbers.py` maps each number to a result file through `audit/numbers_registry.csv`.
It is run twice:

1. `--results results` (the logged results the paper was written from);
2. `--results results_rerun` (this rerun).

## Run record

- Data snapshot: the caches used for the logged results, unchanged.
  - FluSight hub clone at commit `6218ff52b7a0cb607d20fdc3ec0f04eb7c6df98b` (2026-12-18).
  - FluSight Network forecasts and ILINet vintages: a copy of the cached `fsn/` directory (the
    vintage cache means no Delphi request is needed).
  - OWID energy and vaccination files, Nextstrain counts and metadata, the ICLR review benchmark,
    the Prophet Arena 3,000-event sample, the Kalshi response cache, WN18RR, WordNet 3.0 and the
    six LibKGE checkpoints: linked from the cache, not downloaded again.
  - The derived FluSight forecast cache (`cache/`) starts empty and is rebuilt from the hub.
- Environment: the installed environment recorded in `environment.lock.json` (no reinstall).
- Command, from the repository root (`<DATA>`, `<PYTHON>` and `<GIT>` are the local cache
  directory and tool paths):

```
powershell -ExecutionPolicy Bypass -File run_all.ps1 -Data <DATA> -Python <PYTHON> -Git <GIT> `
  -Out results_rerun -Figs results_rerun\figs -SkipDownloads -SkipInstall -KeepGoing
```

- Outputs go to `results_rerun/` (not committed; its file hashes are committed as
  `audit/rerun_manifest.csv`). `results/` and `paper/figs/` are not written.
- Not run: MovieLens (E38), whose data are not available on this machine. It is not in the paper.

## Amendment 1 (written before the recount scripts were run)

Three numbers in the paper were computed outside a logged script. Two recount scripts reproduce
them from the same data and write new result files; nothing existing is overwritten.

| script | output | printed value it must reproduce |
|---|---|---|
| `code/kg_wordnet_counts.py` | `results/kg/exp_R_wordnet_counts.csv` | 377,592 pointers in WordNet 3.0 |
| `code/flusight_vintage_unknown.py` | `results/exp_I_flusight_vintage_unknown.csv` | 21,935 of the 22,036 final-only rows (lenient, both rules) have an unknown real-time baseline |

- Pass: the recount equals the printed value. Fail: it differs; the paper is then corrected to
  the recount and the difference is listed in `audit/phase0_report.md`.
- A third number, the maximum difference for "raw Brier skill against FluSight-equal_cat"
  (Appendix: Skill on FluSight), has no logged source: the published skill table is never parsed.
  It is removed from the text rather than recomputed, and listed as untraced in the report.
- The registry is the Python file `audit/numbers_registry.py` (not a CSV), so that each source
  expression is code that `code/audit_numbers.py` evaluates.

## Amendment 2 (written before the ICLR recount was run)

| script | output | printed values it must reproduce |
|---|---|---|
| `code/iclr_counts.py` | `results/rebuild_iclr/exp_aiscientist_counts.csv` | 500 submissions; 87 with maximum rating at most 5, none accepted; 316 negatives ($\rho=87/316$) |

Same pass/fail rule as Amendment 1.

## Amendment 3 (written before the data counts were run)

`code/data_counts.py` writes `results/exp_S_data_counts.csv` with counts of the public data that the
appendices quote but no analysis script stores. It must reproduce:

| quantity | printed |
|---|---|
| versions of owid-energy-data.csv in its git history | 33 (2020-09 to 2026-04) |
| vaccination series with coverage above 1; an example value | 4 series; 1.196 |
| bins of the FluSight Network season-peak target | 131 |
| locations of the Nextstrain counts file | 134 countries |
| open-metadata sequences with submission dates | 9.4 million |
| Bank Marketing calls with duration 0; of them subscribed | 4; 0 |

Same pass/fail rule as Amendment 1. The two-count certificates of FluSight at thresholds 0.001 and
0.05 (265 and 219) and the deep-extension run time (3.0 hours) are recomputed from logged result
files by `code/paper_derived.py`, under the same rule.
