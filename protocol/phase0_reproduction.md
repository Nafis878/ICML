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
