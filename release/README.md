# Supplementary code, protocols and results

This archive reproduces every number, table and figure of the paper "Scored on Outcomes That
Cannot Occur: What Leaderboard Scores Can and Cannot Establish".

## Contents

| path | content |
|---|---|
| `code/supportaudit/` | the numpy package: identified intervals, certificates, disclosure ladders, decompositions |
| `code/test_*.py` | tests of every statement on small instances (brute force against the closed forms) |
| `code/*.py` | one script per analysis stage; `run_all.ps1` runs them in order |
| `protocol/` | protocols fixed before outcomes were analysed (`protocol.json`: energy and vaccination grid; `classification.json`, `classification_deep.json`: classification study) |
| `results/` | every result table the paper uses; `results/derived/` holds deterministic build outputs (totals, derived values, the pairs drawn in the figures), recomputed from the other files |
| `audit/numbers_registry.py` | the source of every number printed in the paper and its appendices |
| `audit/number_audit_results.csv` | output of `code/audit_numbers.py`: each printed number, its source and the recomputed value |
| `audit/rerun_manifest.csv` | a full rerun from public data compared file by file with `results/` |
| `audit/number_audit_results_rerun.csv` | the same audit run on that rerun |
| `audit/extract_stage_logs.py`, `audit/rerun_stage_logs.csv` | how six stage console logs of that rerun were taken from its run logs (see below) |
| `docs/feasibility_audit.md` | the classification of every benchmark's determined support (Category I/II/III) |
| `paper/paper.tex`, `paper/theory_appendix.tex` | the text the number audit reads |
| `MANIFEST.sha256` | SHA-256 of every file in the archive |

Only result files that the scripts in this archive regenerate are included, plus one
hand-entered input: `results/prophet/prophet_table6_published.csv`, the published Prophet Arena
leaderboard transcribed from Table 6 of its paper (arXiv 2510.17638v2).

## Environment

Python 3.11.9 with the exact versions in `requirements.txt`; Windows PowerShell 5.1 or later for
`run_all.ps1` (each stage is a plain `python -I code/<script>.py ...` call and runs elsewhere too).
No GPU, account or paid service is needed.

    python -m pip install -r requirements.txt
    python -I -m pytest -q code

## Check every number in the paper

    python -I code/audit_numbers.py --results results

The audit reads `paper/paper.tex` and `paper/theory_appendix.tex`, finds every numeric token, and
requires each to be claimed exactly once in `audit/numbers_registry.py`: a result (recomputed from
a file under `results/` and compared at the printed precision), a protocol or code parameter, a
mathematical constant, an identifier (year, dataset id, version) or a cited number. It also checks
that the counts in the legend of the overview figure equal the table totals. It exits non-zero on
any unclaimed token or mismatch.

## Rerun everything

    powershell -ExecutionPolicy Bypass -File run_all.ps1 -Data D:\data -Out results_rerun -Figs results_rerun\figs -KeepGoing

All data are public and are downloaded into `-Data` (about 5 GB). A free Delphi Epidata key in the
environment variable `DELPHI_EPIDATA_KEY` only speeds up the download of the influenza vintages;
Kalshi settlement times come from Kalshi's public API without a key. Each stage's run time and
exit status are logged in `run_stages.txt` in the output directory. Six stages print values that
the paper quotes (`log_grid_rebuild.txt`, `log_uci_readmission.txt`, `log_nextstrain.txt`,
`log_classification.txt`, `cls_deep/log.txt`, `kg/log.txt`); `run_all.ps1` saves their console
output under these names. Then:

    python -I code/audit_numbers.py --results results_rerun

checks the paper's numbers against the rerun.

In the rerun recorded in `audit/`, 1,473 of the 1,475 numbers reproduce at their printed precision.
The two that do not depend on the run: the deep extension's fitting time (2.2 hours logged,
2.3 in the rerun) and the floating-point agreement between the original families of the main and
the deep run (1.8e-7 logged, 2.4e-7 in the rerun). That rerun predates the saving of the six
console logs, so their copies were cut from its run logs at fixed line ranges
(`audit/rerun_stage_logs.csv`).

## Deviations from the protocols

Logged deviations from `protocol/protocol.json` (grid):

- learned scorers are trained by forward chaining over origins, which the protocol leaves
  unspecified;
- the scorer `neg_cur_freq` (exact negation of current frequency) is computed but excluded from
  every count;
- RF, LightGBM and XGBoost are added.

The logged classification study ran in two calls: the first stopped at Covertype (a data-design
bug, fixed) and Covertype was run alone, its rows appended to the main result files; the end of
`results/log_classification.txt` shows the stop. `run_all.ps1` runs all five datasets in one call;
the rerun agrees with the logged files to within 1e-5.

`protocol/protocol.json` has no public timestamp. The deep extension of the classification study
(`protocol/classification_deep.json`) was added after the main run and is reported as an
extension.

## Notes

- Code comments refer to experiments by number (E1–E38); these are labels of the experiment log
  kept during the study.
- LibKGE checkpoints are read by a restricted loader (`code/kg_legacy_load.py`); no pickled code
  is executed.
- The vaccination rule of the grid protocol (coverage at most 1) is falsified by the data; the
  paper reports this and excludes the vaccination board from every total.
