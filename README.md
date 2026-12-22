# Scored on Outcomes That Cannot Occur — artifact (revision)

## Running on Google Colab (T4 GPU), results saved to Google Drive

Open `colab/ICML_colab.ipynb` in Colab (*File → Open notebook → GitHub*, or upload it), choose
*Runtime → Change runtime type → T4 GPU*, and run the cells in order. The notebook mounts
Drive, clones this repository, installs the pinned packages (keeping Colab's CUDA PyTorch),
runs the unit tests and a GPU smoke test, downloads the public data to
`MyDrive/ICML_colab/data`, and writes every result table and log to
`MyDrive/ICML_colab/results` and `MyDrive/ICML_colab/logs`. The same driver runs anywhere:

    python colab/run_colab.py --data DATA --results RESULTS --gitdir GITDIR deep prophet
    python colab/run_colab.py --help        # stages: tests download flusight grid fsn timing
                                            #   classification deep prophet summaries figures all

Only `deep` (TabResNet, FT-Transformer) uses the GPU; the other stages are CPU-bound.
`classification` and `deep` are resumable (`--resume`): after a disconnect, rerun the same
cell and finished (dataset, seed) runs are skipped. On the CPU the deep models are
bit-identical to the CPU-only version; on a GPU cuDNN/cuBLAS run in deterministic mode, but
GPU numbers are not bit-identical to CPU numbers. Optional Colab secrets: `GITHUB_TOKEN`
(private repository only) and `DELPHI_EPIDATA_KEY` (free; speeds up the `fsn` stage). No key is
stored in this repository.

Source code, result tables and paper source for *Scored on Outcomes That Cannot
Occur: What Impossible Outcomes Do to Benchmark Scores, Skill and Rankings*.

All datasets are public and need no authentication. Nothing here re-runs any
forecast or model: every result is computed from predictions and outcome files the
benchmarks already publish.

---

## Layout

    code/
      flusight_analysis.py        determined set, panel, bootstrap helpers
      flusight_support.py         exact reproduction of the hub report; item-level
                                  achievable-support scoring; skill vs horizon
      published_score_bound.py    certificate from published scores (Thm 4.3)
      synthetic_identities.py     identity / bound checks on random configurations
      make_figures.py             every manuscript figure, from results/*.csv
      iclr_reviewer_analysis.py   ICLR reviewer benchmark
      ceilingaudit.py             audit implementation (numpy only)
      test_ceilingaudit.py        13 unit tests
    protocol/protocol.json        analysis plan (electricity and vaccination only)
    raw_materials/                idea, experimental log (source of every number),
                                  outline used to write the paper
    results/                      one CSV per experiment
    paper/                        manuscript source, ICML 2027 template, figs/

---

## Reproducing the FluSight results

    git clone --filter=blob:none --sparse https://github.com/cdcepi/FluSight-forecast-hub.git
    cd FluSight-forecast-hub
    git sparse-checkout add model-output target-data auxiliary-data hub-config reports
    cd ..
    python code/flusight_analysis.py --hub ./FluSight-forecast-hub --out ./results
    python code/flusight_support.py  --hub ./FluSight-forecast-hub --out ./results
    python code/published_score_bound.py results
    python code/synthetic_identities.py results
    python code/make_figures.py results paper/figs

`flusight_support.py` needs the full git history of `target-data/oracle-output.csv`
(not `--depth 1`): it uses the outcome-file commit live on the report date. Set the
`GIT` environment variable if `git` is not on PATH. Needs numpy, pandas, pyarrow,
scipy, matplotlib.

Expected output:
- 46,146 of 175,495 scored category rows determined, 0 counterexamples.
- Published RPS, Brier and raw Brier skill reproduced at 2 decimals for 28/28 models
  (`exp_fix3_reconcile.csv`). The published Brier is the multi-category Brier halved.
- Item-level achievable-support scores for 10 teams on 15,863 items
  (`exp_fix1_team.csv`); ranking unchanged.
- Skill against hub vs support-aware reference by horizon, with 2,000 week-block
  bootstraps (`exp_fix1_horizon.csv`, `exp_fix1_horizon_slopes.csv`).

## Second revision: theory package and new experiments

`code/supportaudit/` is a numpy package implementing the paper's procedure
(Algorithm 1): feasibility rules, block decompositions, achievable-support
scoring, the skill decomposition, the sharp certificate (pairs, possible winners,
top-k, macro, population, misidentified rules) and a cluster bootstrap.
`code/test_supportaudit.py` checks every identity, bound and certificate
numerically:

    python -m pytest -q code/test_supportaudit.py code/test_ceilingaudit.py   # 25 tests

Experiments (all data public; no account needed). Install scikit-learn, lightgbm
and xgboost first.

    # A  FluSight, four seasons (needs the hub, as above; ~10 min)
    python code/flusight_seasons.py     --hub ./FluSight-forecast-hub --out results --cache ./cache
    python code/flusight_reorder_sig.py --hub ./FluSight-forecast-hub --out results --cache ./cache
    # B  energy + vaccination grid under protocol/protocol.json (~30 min)
    curl -L -o owid-energy-data.csv https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv
    curl -L -o vaccinations.csv https://raw.githubusercontent.com/owid/covid-19-data/master/public/data/vaccinations/vaccinations.csv
    python code/grid_rebuild.py --protocol protocol/protocol.json --energy owid-energy-data.csv --vacc vaccinations.csv --out results
    python code/grid_summary.py --results results --energy owid-energy-data.csv --vacc vaccinations.csv
    python code/make_figures_v2.py results paper/figs
    # C  readmission (UCI id 296; ~40 min)
    python code/uci_readmission.py --data diabetic_data.csv --out results
    # D  controlled study (~20 min);  E  external leaderboards
    python code/synthetic_study.py --out results
    python code/recheck_external.py --results results
    # figures
    python code/make_figures_v2.py results paper/figs

Third revision (theory T6-T9, second hub, rebuilt external benchmarks):

    # F  ICLR benchmark re-downloaded from SakanaAI/AI-Scientist (review_iclr_bench/)
    python code/iclr_reviewer_analysis.py --bench review_iclr_bench --out results/rebuild_iclr
    # F  Nextstrain lineage growth label (exploratory; open counts, no key)
    curl -o pango_global.tsv.gz https://data.nextstrain.org/files/workflows/forecasts-ncov/open/pango_lineages/global.tsv.gz
    python code/nextstrain_lineages.py --counts pango_global.tsv.gz --out results
    # G  ladder, reference-gap and reversal checks on FluSight
    python code/flusight_theory_checks.py --hub ./FluSight-forecast-hub --cache ./cache --out results
    # H  second hub: FluSight Network ILI 2010/11-2018/19 (component models + ILINet vintages)
    python code/fsn_download.py --out fsn        # ~8k files, cached per file
    python code/fsn_vintages.py --out fsn        # Delphi epidata, anonymous: paced at 60 requests/hour
    python code/fsn_analysis.py --data fsn --out results --final
    python code/fsn_multiplicity.py --data fsn --out results   # Holm / BH over all 10,530 pairs
    # same correction for FluSight (732 non-reference pairs, both events, four seasons)
    python code/flusight_multiplicity.py --hub ./FluSight-forecast-hub --cache ./cache --out results
    # optional: with a free Delphi key in $env:DELPHI_EPIDATA_KEY, fsn_vintages.py runs in minutes;
    # then rerun fsn_analysis.py WITHOUT --final and fsn_multiplicity.py

Fourth revision: ranking identification, feasibility audit, classification study.

    # everything, in order, from public downloads (Windows PowerShell):
    powershell -ExecutionPolicy Bypass -File run_all.ps1 -Data D:\icml_data
    # exact package versions: requirements.txt (Python 3.11.9)
    python -I -m pytest -q code/test_supportaudit.py code/test_ceilingaudit.py      # 39 tests
    # E25-E26  FluSight real-time membership audit and robust certificates (as_of vintages)
    python -I code/flusight_vintage_audit.py --hub ./FluSight-forecast-hub --out results
    python -I code/flusight_realtime.py --hub ./FluSight-forecast-hub --cache ./cache --out results
    # E27  second hub membership audit (3 region-seasons with vintages)
    python -I code/fsn_membership_audit.py --results results
    # E28  imperfect membership, adversarial controlled study
    python -I code/synthetic_membership.py --out results
    # E29  classification study (5 UCI datasets x 18 configurations x 5 seeds; ~2.5 h on 8 cores)
    python -I code/classification_study.py --uci <data/uci> --protocol protocol/classification.json --out results
    python -I code/classification_summary.py --results results
    # ranking identification on every leaderboard; disclosure needed (E31); population test (E30)
    python -I code/ranking_stability.py --results results
    python -I code/disclosure_bits.py --results results
    python -I code/hub_population_test.py --results results
    python -I code/make_figures_v2.py results paper/figs
    # E32  second hub, real-time determined set from all 99 ILINet vintages (free Delphi key speeds it up)
    python -I code/fsn_analysis.py --data fsn --out results/fsn_realtime
    python -I code/fsn_multiplicity.py --data fsn --out results/fsn_realtime --vintage
    # E33-E34  timing audits: OWID energy git history; Nextstrain submission dates (~910 MB)
    git clone --filter=blob:none --no-checkout https://github.com/owid/energy-data.git owid_energy_git
    python -I code/grid_vintage_audit.py --repo owid_energy_git --git git --energy owid-energy-data.csv --cache owid_energy_vintages --out results
    curl -L -o ncov_open_metadata.tsv.zst https://data.nextstrain.org/files/ncov/open/metadata.tsv.zst
    python -I code/lineage_vintage_audit.py --meta ncov_open_metadata.tsv.zst --counts pango_global.tsv.gz --out results
    # E35  deep tabular families (TabResNet, FT-Transformer; CPU or GPU), same splits and seeds
    python -I code/classification_study.py --uci <data/uci> --protocol protocol/classification_deep.json --out results/cls_deep --resume
    python -I code/classification_summary.py --results results/cls_deep
    python -I code/deep_compare.py --main results --deep results/cls_deep
    # E36  LLM forecasting leaderboard (Prophet Arena sample + Kalshi settlement times; no key)
    curl -L -o subset_data_3000.csv https://huggingface.co/datasets/prophetarena/Prophet-Arena-Subset-3000/resolve/main/subset_data_3000.csv
    python -I code/prophet_settled_audit.py --csv subset_data_3000.csv --cache kalshi_cache --out results/prophet
    python -I code/prophet_certify.py --units results/prophet/exp_Q_prophet_units.csv --table results/prophet/prophet_table6_published.csv --out results/prophet
    # E37  WN18RR link prediction with WordNet POS-impossible candidates; six released LibKGE
    #      checkpoints (Ruffinelli et al. 2020), read by a restricted loader (no pickle code runs).
    #      DATA/kg needs raw/{wnrr.tar.gz, WNdb-3.0.tar.gz, wnrr-*.pt} extracted to wnrr/ and wndb/
    #      (run_all.ps1 section 5c or `colab/run_colab.py kg` downloads them)
    python -I code/kg_pos_study.py --data DATA/kg --out results/kg
    #      (--stage score | analyse | bounds; `bounds` recomputes only the published MRR/Hits@k
    #       identified sets, Prop. A.6, from exp_R_kg_queries.csv.gz)
    # E38  MovieLens release-year rule, exactness check only (no models; NOT yet run: the
    #      dataset host's TLS chain is untrusted on the author machine, use the Colab stage)
    python -I code/movielens_rule_check.py --data DATA/movielens --out results/movielens
    # Revision 6 (rewrite, no new data): methodology figure (Figure 1) and restyled figures
    python -I code/fig_method.py paper/figs
    python -I code/make_figures.py results paper/figs
    python -I code/make_figures_v2.py results paper/figs

UCI archives: 296 (Diabetes 130-US), 222 (Bank Marketing), 2 (Adult), 350 (credit default),
31 (Covertype); URLs in `run_all.ps1`. `review/feasibility_audit.md` classifies every
benchmark's determined support (Category I/II/III); `review/theorem_audit.md` audits every
revision-3 result; `review/literature_comparison.md` positions the theory.

Logged deviations from `protocol/protocol.json` (grid):
- learned scorers are trained by forward chaining over origins, which the
  protocol leaves unspecified;
- `neg_cur_freq` is computed but excluded from counts;
- RF, LightGBM and XGBoost are added.

`review/` contains the stage-1 audit, the literature comparison and the final
simulated review.

## Other results

    GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 https://github.com/SakanaAI/AI-Scientist
    python code/iclr_reviewer_analysis.py --bench AI-Scientist/review_iclr_bench --out ./results

The two ICLR pairs that reorder were never separated before correction; the paper
does not present them as an overturned conclusion.

---

## New result files in this revision

| file | content |
|---|---|
| `exp_fix3_reconcile.csv/.json` | exact reproduction of the hub's published report |
| `exp_fix1_team.csv` | item-level Brier on reported vs achievable support |
| `exp_fix1_horizon.csv`, `exp_fix1_horizon_slopes.csv` | skill by horizon, two references |
| `exp_published_bound.csv`, `exp_published_bound_grid.csv` | published-score certificate |
| `exp_stability_certificate_6scorers.csv` | certificate without the duplicate scorer |
| `exp_synthetic_identities.csv` | identity and bound checks |

---

## Caveats carried in the paper

- The FluSight **ordering does not change**. What changes is skill and its horizon
  profile.
- Per-row averaging followed by dropping determined rows changes the denominator and
  produces a uniform ≈ 1 − φ ratio; `exp_flusight_det_both.csv` contains that
  per-row quantity and is not used for any claim.
- The ICLR determined set is empirical (epsilon-determined with epsilon estimated 0).
- `protocol/protocol.json` covers the electricity and vaccination domains only and
  has no public timestamp; influenza and SARS-CoV-2 grid domains are exploratory. The
  ranking experiment (`exp_ranking_change.csv`) used 600 bootstrap replicates.
- The scorer `neg_cur_freq` (exact negation of current frequency) is excluded from
  every grid count in the paper.
- The first-revision synthetic-grid result files (exp_flip_theorem, exp_dose_response,
  exp_families, exp_grouped_leaderboard, exp_cluster_bootstrap, exp_remedies_both) have
  no generating code in this artifact. **No number in the revision-4 paper comes from
  them**: the grid was rebuilt from public data by `code/grid_rebuild.py` (exp_B_*). They
  should be deleted from the submitted archive.
