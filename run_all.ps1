# Reproduces every result in the paper, in order. Windows PowerShell 5.1 or later.
# All data are public; no account or key is needed (a free Delphi key only speeds up step 4).
# Usage:  powershell -ExecutionPolicy Bypass -File run_all.ps1 -Data D:\icml_data
param(
  [Parameter(Mandatory = $true)][string]$Data,          # download / cache directory (created)
  [string]$Python = "python",
  [string]$Out = "",                                     # results directory (default: results/)
  [string]$Figs = "",                                    # figure directory (default: paper/figs/)
  [string]$Git = "",                                     # git executable (default: git on PATH)
  [switch]$SkipDownloads,
  [switch]$SkipInstall,                                  # use the installed environment as is
  [switch]$KeepGoing                                     # log a failed stage and continue
)
$ErrorActionPreference = "Stop"
$R = if ($Out) { $Out } else { Join-Path $PSScriptRoot "results" }
$FigDir = if ($Figs) { $Figs } else { Join-Path $PSScriptRoot "paper\figs" }
$C = Join-Path $PSScriptRoot "code"
New-Item -ItemType Directory -Force $Data, $R, $FigDir | Out-Null
$R = (Resolve-Path $R).Path; $FigDir = (Resolve-Path $FigDir).Path
$Failures = Join-Path $R "run_failures.txt"
$script:StageLog = $null; $script:StageLogAppend = $false
function Use-StageLog([string]$Path, [switch]$Append) {   # the paper reads values from the next stage's console output
  New-Item -ItemType Directory -Force (Split-Path $Path) | Out-Null
  $script:StageLog = $Path; $script:StageLogAppend = [bool]$Append
}
function Invoke-Py {
  $t0 = Get-Date
  if ($script:StageLog) {   # keep a UTF-8 copy of the standard output (appended for a resumable stage)
    $log = $script:StageLog; $enc = New-Object System.Text.UTF8Encoding $false
    if (-not $script:StageLogAppend) { [IO.File]::WriteAllText($log, "", $enc) }
    & $Python -I @args | ForEach-Object { $_; [IO.File]::AppendAllText($log, "$_`r`n", $enc) }
    $code = $LASTEXITCODE
    $script:StageLog = $null; $script:StageLogAppend = $false
  } else {
    & $Python -I @args
    $code = $LASTEXITCODE
  }
  $line = "{0}`t{1:N1} min`texit {2}`t{3}" -f (Get-Date -Format s), ((Get-Date) - $t0).TotalMinutes, $code, ($args -join " ")
  Add-Content -Path (Join-Path $R "run_stages.txt") -Value $line
  if ($code -ne 0) {
    if ($KeepGoing) { Add-Content -Path $Failures -Value $line } else { throw "failed: $args" }
  }
}

# ---------------------------------------------------------------- 0. environment and tests
if (-not $SkipInstall) { & $Python -m pip install -r (Join-Path $PSScriptRoot "requirements.txt") }
& $Python -I -m pytest -q (Join-Path $C "test_supportaudit.py") (Join-Path $C "test_ceilingaudit.py")

# ---------------------------------------------------------------- 1. downloads
$hub = Join-Path $Data "FluSight-forecast-hub"
$uci = Join-Path $Data "uci"
if (-not $SkipDownloads) {
  if (-not (Test-Path $hub)) {   # full history of the outcome file is needed (no --depth 1)
    git clone --filter=blob:none --sparse https://github.com/cdcepi/FluSight-forecast-hub.git $hub
    git -C $hub sparse-checkout add model-output target-data auxiliary-data hub-config reports
  }
  $u = @{
    "x"         = "https://archive.ics.uci.edu/static/public/296/diabetes+130-us+hospitals+for+years+1999-2008.zip";
    "adult"     = "https://archive.ics.uci.edu/static/public/2/adult.zip";
    "bank"      = "https://archive.ics.uci.edu/static/public/222/bank+marketing.zip";
    "credit"    = "https://archive.ics.uci.edu/static/public/350/default+of+credit+card+clients.zip";
    "covertype" = "https://archive.ics.uci.edu/static/public/31/covertype.zip" }
  foreach ($k in $u.Keys) {
    $d = if ($k -eq "x") { $uci } else { Join-Path $uci $k }
    $z = Join-Path $d "$k.zip"; $x = if ($k -eq "x") { Join-Path $uci "x" } else { Join-Path $d "x" }
    New-Item -ItemType Directory -Force $d | Out-Null
    if (-not (Test-Path $z)) { Invoke-WebRequest $u[$k] -OutFile $z }
    if (-not (Test-Path $x)) { Expand-Archive $z $x }
  }
  # Bank Marketing ships a nested archive; Readmission's csv sits in a subfolder
  $bz = Join-Path $uci "bank\x\bank-additional.zip"
  if (-not (Test-Path (Join-Path $uci "bank\x\bank-additional"))) { Expand-Archive $bz (Join-Path $uci "bank\x\bank-additional") }
  Get-ChildItem (Join-Path $uci "x") -Recurse -Filter diabetic_data.csv | Select-Object -First 1 |
    ForEach-Object { if ($_.DirectoryName -ne (Join-Path $uci "x")) { Copy-Item $_.FullName (Join-Path $uci "x") } }
  Invoke-WebRequest https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv -OutFile (Join-Path $Data "owid-energy-data.csv")
  Invoke-WebRequest https://raw.githubusercontent.com/owid/covid-19-data/master/public/data/vaccinations/vaccinations.csv -OutFile (Join-Path $Data "vaccinations.csv")
  Invoke-WebRequest https://data.nextstrain.org/files/workflows/forecasts-ncov/open/pango_lineages/global.tsv.gz -OutFile (Join-Path $Data "pango_global.tsv.gz")
  if (-not (Test-Path (Join-Path $Data "AI-Scientist"))) {
    $env:GIT_LFS_SKIP_SMUDGE = "1"; git clone --depth 1 https://github.com/SakanaAI/AI-Scientist (Join-Path $Data "AI-Scientist")
  }
}
$cache = Join-Path $Data "cache"; New-Item -ItemType Directory -Force $cache | Out-Null

# ---------------------------------------------------------------- 2. FluSight (E1-E5, E13, E20, E23)
Invoke-Py (Join-Path $C "flusight_analysis.py") --hub $hub --out $R
Invoke-Py (Join-Path $C "flusight_support.py") --hub $hub --out $R
Invoke-Py (Join-Path $C "published_score_bound.py") $R
Invoke-Py (Join-Path $C "flusight_seasons.py") --hub $hub --out $R --cache $cache
Invoke-Py (Join-Path $C "flusight_reorder_sig.py") --hub $hub --out $R --cache $cache
Invoke-Py (Join-Path $C "flusight_theory_checks.py") --hub $hub --cache $cache --out $R
Invoke-Py (Join-Path $C "flusight_multiplicity.py") --hub $hub --cache $cache --out $R
# real-time membership audit and robust certificates (E24, E25)
Invoke-Py (Join-Path $C "flusight_vintage_audit.py") --hub $hub --out $R
Invoke-Py (Join-Path $C "flusight_vintage_unknown.py") --hub $hub --out $R
Invoke-Py (Join-Path $C "flusight_season_coverage.py") --hub $hub --cache $cache --out $R
Invoke-Py (Join-Path $C "flusight_realtime.py") --hub $hub --cache $cache --out $R

# ---------------------------------------------------------------- 3. grid, readmission, external (E14-E19)
Use-StageLog (Join-Path $R "log_grid_rebuild.txt")
Invoke-Py (Join-Path $C "grid_rebuild.py") --protocol (Join-Path $PSScriptRoot "protocol\protocol.json") `
  --energy (Join-Path $Data "owid-energy-data.csv") --vacc (Join-Path $Data "vaccinations.csv") --out $R
Invoke-Py (Join-Path $C "grid_summary.py") --results $R --energy (Join-Path $Data "owid-energy-data.csv") --vacc (Join-Path $Data "vaccinations.csv")
Use-StageLog (Join-Path $R "log_uci_readmission.txt")
Invoke-Py (Join-Path $C "uci_readmission.py") --data (Join-Path $uci "x\diabetic_data.csv") --out $R
Invoke-Py (Join-Path $C "synthetic_study.py") --out $R
Invoke-Py (Join-Path $C "recheck_external.py") --results $R
Invoke-Py (Join-Path $C "iclr_reviewer_analysis.py") --bench (Join-Path $Data "AI-Scientist\review_iclr_bench") --out (Join-Path $R "rebuild_iclr")
Invoke-Py (Join-Path $C "iclr_counts.py") --bench (Join-Path $Data "AI-Scientist\review_iclr_bench") --out (Join-Path $R "rebuild_iclr")
Use-StageLog (Join-Path $R "log_nextstrain.txt")
Invoke-Py (Join-Path $C "nextstrain_lineages.py") --counts (Join-Path $Data "pango_global.tsv.gz") --out $R

# ---------------------------------------------------------------- 4. second hub (E21, E22, E26)
$fsn = Join-Path $Data "fsn"
Invoke-Py (Join-Path $C "fsn_download.py") --out $fsn
Invoke-Py (Join-Path $C "fsn_vintages.py") --out $fsn     # anonymous: paced, ~2 h; with $env:DELPHI_EPIDATA_KEY (free) a few minutes
Invoke-Py (Join-Path $C "fsn_analysis.py") --data $fsn --out $R --final
Invoke-Py (Join-Path $C "fsn_backfill_check.py") --data $fsn --out $R
Invoke-Py (Join-Path $C "fsn_multiplicity.py") --data $fsn --out $R
Invoke-Py (Join-Path $C "fsn_membership_audit.py") --results $R
# real-time determined set from all 99 region-season vintages (E32)
$rt = Join-Path $R "fsn_realtime"; New-Item -ItemType Directory -Force $rt | Out-Null
Invoke-Py (Join-Path $C "fsn_analysis.py") --data $fsn --out $rt
Invoke-Py (Join-Path $C "fsn_multiplicity.py") --data $fsn --out $rt --vintage

# ---------------------------------------------------------------- 4b. timing audits (E33, E34)
$git = if ($Git) { $Git } else { (Get-Command git -ErrorAction SilentlyContinue).Source }
$eg = Join-Path $Data "owid_energy_git"
if (-not $SkipDownloads -and -not (Test-Path $eg)) { & $git clone --filter=blob:none --no-checkout https://github.com/owid/energy-data.git $eg }
Invoke-Py (Join-Path $C "grid_vintage_audit.py") --repo $eg --git $git --energy (Join-Path $Data "owid-energy-data.csv") `
  --cache (Join-Path $Data "owid_energy_vintages") --out $R
$meta = Join-Path $Data "ncov_open_metadata.tsv.zst"      # ~910 MB
if (-not $SkipDownloads -and -not (Test-Path $meta)) { & curl.exe -sS -L -o $meta https://data.nextstrain.org/files/ncov/open/metadata.tsv.zst }
Invoke-Py (Join-Path $C "lineage_vintage_audit.py") --meta $meta --counts (Join-Path $Data "pango_global.tsv.gz") --out $R
Invoke-Py (Join-Path $C "data_counts.py") --energy-git $eg --git $git --vacc (Join-Path $Data "vaccinations.csv") --fsn $fsn `
  --counts (Join-Path $Data "pango_global.tsv.gz") --meta $meta --bank (Join-Path $uci "bank\x\bank-additional\bank-additional\bank-additional-full.csv") --out $R

# ---------------------------------------------------------------- 5. membership, classification and disclosure studies (E27-E29)
Use-StageLog (Join-Path $R "log_classification.txt")
Invoke-Py (Join-Path $C "classification_study.py") --uci $uci --protocol (Join-Path $PSScriptRoot "protocol\classification.json") --out $R
Invoke-Py (Join-Path $C "classification_summary.py") --results $R
Invoke-Py (Join-Path $C "synthetic_membership.py") --out $R
Invoke-Py (Join-Path $C "ranking_stability.py") --results $R
Invoke-Py (Join-Path $C "disclosure_bits.py") --results $R          # Theorem 3 on real leaderboards (E31)
Invoke-Py (Join-Path $C "hub_population_test.py") --results $R      # Proposition 5 on both hubs (E30)

# ---------------------------------------------------------------- 5b. extensions (E35, E36)
# deep tabular families (TabResNet, FT-Transformer; PyTorch, CPU or GPU), same splits and seeds
$cd = Join-Path $R "cls_deep"
Use-StageLog (Join-Path $cd "log.txt") -Append
Invoke-Py (Join-Path $C "classification_study.py") --uci $uci --protocol (Join-Path $PSScriptRoot "protocol\classification_deep.json") --out $cd --resume
Invoke-Py (Join-Path $C "classification_summary.py") --results $cd
Invoke-Py (Join-Path $C "deep_compare.py") --main $R --deep $cd
# LLM forecasting leaderboard: Prophet Arena sample + Kalshi settlement times (public API, no key)
$pa = Join-Path $Data "prophet"; New-Item -ItemType Directory -Force $pa | Out-Null
$pcsv = Join-Path $pa "subset_data_3000.csv"
if (-not $SkipDownloads -and -not (Test-Path $pcsv)) { Invoke-WebRequest https://huggingface.co/datasets/prophetarena/Prophet-Arena-Subset-3000/resolve/main/subset_data_3000.csv -OutFile $pcsv }
$pr = Join-Path $R "prophet"; New-Item -ItemType Directory -Force $pr | Out-Null
# input, not a result: the leaderboard paper's published table, transcribed (yang2026prophet, Table 6)
$ptab = Join-Path $pr "prophet_table6_published.csv"
if (-not (Test-Path $ptab)) { Copy-Item (Join-Path $PSScriptRoot "results\prophet\prophet_table6_published.csv") $ptab }
Invoke-Py (Join-Path $C "prophet_settled_audit.py") --csv $pcsv --cache (Join-Path $Data "kalshi_cache") --out $pr
Invoke-Py (Join-Path $C "prophet_certify.py") --units (Join-Path $pr "exp_Q_prophet_units.csv") --table $ptab --out $pr

# ---------------------------------------------------------------- 5c. knowledge graph (E37)
# WN18RR + WordNet 3.0 database + the six released LibKGE checkpoints (Ruffinelli et al. 2020), ~1 GB.
# Checkpoints are read by a restricted loader (code/kg_legacy_load.py); no pickle code runs.
$kg = Join-Path $Data "kg"; $kgr = Join-Path $kg "raw"; New-Item -ItemType Directory -Force $kgr | Out-Null
$m1 = "https://web.informatik.uni-mannheim.de/pi1/iclr2020-models"; $m2 = "https://web.informatik.uni-mannheim.de/pi1/libkge-models"
$kgfiles = @{ "wnrr.tar.gz" = "https://www.uni-mannheim.de/media/Einrichtungen/dws/pi1/kge_datasets/wnrr.tar.gz";
  "WNdb-3.0.tar.gz" = "https://wordnetcode.princeton.edu/3.0/WNdb-3.0.tar.gz";
  "wnrr-rescal.pt" = "$m1/wnrr-rescal.pt"; "wnrr-transe.pt" = "$m1/wnrr-transe.pt"; "wnrr-distmult.pt" = "$m1/wnrr-distmult.pt";
  "wnrr-complex.pt" = "$m1/wnrr-complex.pt"; "wnrr-conve.pt" = "$m1/wnrr-conve.pt"; "wnrr-rotate.pt" = "$m2/wnrr-rotate.pt" }
foreach ($k in $kgfiles.Keys) { $p = Join-Path $kgr $k; if (-not $SkipDownloads -and -not (Test-Path $p)) { & curl.exe -sS -L --retry 3 -o $p $kgfiles[$k] } }
foreach ($pair in @(@("wnrr.tar.gz", "wnrr"), @("WNdb-3.0.tar.gz", "wndb"))) { $dst = Join-Path $kg $pair[1]; if (-not (Test-Path $dst)) { New-Item -ItemType Directory -Force $dst | Out-Null; tar -xzf (Join-Path $kgr $pair[0]) -C $dst } }
Use-StageLog (Join-Path $R "kg\log.txt")
Invoke-Py (Join-Path $C "kg_pos_study.py") --data $kg --out (Join-Path $R "kg")
Invoke-Py (Join-Path $C "kg_wordnet_counts.py") --data $kg --out (Join-Path $R "kg")
# MovieLens (E38, exactness check of the release-year rule only); needs ml-1m.zip / ml-20m.zip in $Data\movielens
# (GroupLens' TLS chain does not verify on some Windows trust stores: use colab/run_colab.py movielens)
$ml = Join-Path $Data "movielens"; if (Test-Path (Join-Path $ml "ml-20m.zip")) { Invoke-Py (Join-Path $C "movielens_rule_check.py") --data $ml --out (Join-Path $R "movielens") }

# ---------------------------------------------------------------- 6. totals quoted in the paper (results\derived, rebuilt each run)
Invoke-Py (Join-Path $C "board_pairs.py") --results $R
Invoke-Py (Join-Path $C "paper_totals.py") --results $R
Invoke-Py (Join-Path $C "paper_derived.py") --results $R

# ---------------------------------------------------------------- 7. figures
Invoke-Py (Join-Path $C "make_figures_v2.py") $R $FigDir
Invoke-Py (Join-Path $C "fig_method.py") $FigDir
Write-Host "done"
