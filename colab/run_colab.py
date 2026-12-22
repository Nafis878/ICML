#!/usr/bin/env python3
"""Cross-platform driver for every experiment (the Python twin of run_all.ps1), built for Colab.

    python colab/run_colab.py --data DATA --results RESULTS [--gitdir GITDIR] STAGE [STAGE ...]

DATA     downloads and caches (put it on Google Drive so it survives the session)
RESULTS  every result table and figure (put it on Google Drive)
GITDIR   git clones (FluSight hub, OWID history). Default DATA/git. On Colab use a local disk
         such as /content/gitcache: git on the Drive mount is slow; clones are cheap to redo.

Stages, in run_all.ps1 order:
  tests           unit tests (fast)
  download        public datasets into DATA (skips what is already there)
  flusight        E1-E5, E13, E20, E23-E26   (CPU)
  grid            E14-E19, ICLR, lineages     (CPU)
  fsn             E21, E22, E26, E32          (CPU; set DELPHI_EPIDATA_KEY for fast vintages)
  timing          E33, E34                    (CPU; downloads ~910 MB once)
  classification  E29, six sklearn/GBM families, resumable (CPU, slow on Colab's 2 cores)
  deep            E35, eight families incl. TabResNet and FT-Transformer, resumable (GPU)
  prophet         E36, Prophet Arena settled-market audit and certificates (network)
  kg              E37, WN18RR with POS-impossible candidates, six released models (~1 GB, CPU)
  movielens       E38, exactness check of the release-year rule (no models)
  summaries       ranking stability, disclosure bits, population tests (CPU)
  figures         paper figures into RESULTS/figs
  all             every stage above, in order

`--seed-results` first copies the repository's committed results into RESULTS (never
overwriting), so a single stage can run against the published tables of the others.
"""
import argparse
import os
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CODE = os.path.join(ROOT, "code")
PROTO = os.path.join(ROOT, "protocol")
STAGES = ["tests", "download", "flusight", "grid", "fsn", "timing", "classification", "deep",
          "prophet", "kg", "movielens", "summaries", "figures"]

UCI = {
    "x": "https://archive.ics.uci.edu/static/public/296/diabetes+130-us+hospitals+for+years+1999-2008.zip",
    "adult": "https://archive.ics.uci.edu/static/public/2/adult.zip",
    "bank": "https://archive.ics.uci.edu/static/public/222/bank+marketing.zip",
    "credit": "https://archive.ics.uci.edu/static/public/350/default+of+credit+card+clients.zip",
    "covertype": "https://archive.ics.uci.edu/static/public/31/covertype.zip",
}
FILES = {
    "owid-energy-data.csv": "https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv",
    "vaccinations.csv": "https://raw.githubusercontent.com/owid/covid-19-data/master/public/data/vaccinations/vaccinations.csv",
    "pango_global.tsv.gz": "https://data.nextstrain.org/files/workflows/forecasts-ncov/open/pango_lineages/global.tsv.gz",
    "prophet/subset_data_3000.csv": "https://huggingface.co/datasets/prophetarena/Prophet-Arena-Subset-3000/resolve/main/subset_data_3000.csv",
}
META_URL = "https://data.nextstrain.org/files/ncov/open/metadata.tsv.zst"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def run(args, env=None):
    log("$", " ".join(str(x) for x in args))
    r = subprocess.run([str(x) for x in args], env=env)
    if r.returncode != 0:
        raise SystemExit(f"failed ({r.returncode}): {' '.join(str(x) for x in args)}")


def py(script, *args, env=None):
    run([sys.executable, "-I", os.path.join(CODE, script), *args], env=env)


def fetch(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    log("download", url)
    tmp = path + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": "research-artifact/1.0"})
    with urllib.request.urlopen(req, timeout=600) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f, 1 << 20)
    os.replace(tmp, path)


def unzip(z, dest):
    if not os.path.exists(dest):
        log("extract", z)
        with zipfile.ZipFile(z) as f:
            f.extractall(dest)


class Ctx:
    def __init__(self, a):
        self.data = os.path.abspath(a.data)
        self.R = os.path.abspath(a.results)
        self.gitdir = os.path.abspath(a.gitdir or os.path.join(self.data, "git"))
        self.git = os.environ.get("GIT", "git")
        self.uci = os.path.join(self.data, "uci")
        self.hub = os.path.join(self.gitdir, "FluSight-forecast-hub")
        self.cache = os.path.join(self.data, "cache")
        for d in (self.data, self.R, self.gitdir, self.cache):
            os.makedirs(d, exist_ok=True)
        self.env = dict(os.environ, GIT=self.git)

    def d(self, *p):
        return os.path.join(self.data, *p)


def seed_results(c):
    src = os.path.join(ROOT, "results")
    n = 0
    for base, _, files in os.walk(src):
        for f in files:
            s = os.path.join(base, f)
            t = os.path.join(c.R, os.path.relpath(s, src))
            if not os.path.exists(t):
                os.makedirs(os.path.dirname(t), exist_ok=True)
                shutil.copy2(s, t)
                n += 1
    log(f"seeded {n} result files from the repository into {c.R}")


def git_clones(c):
    if not os.path.exists(c.hub):        # full history of the outcome file is needed
        run([c.git, "clone", "--filter=blob:none", "--sparse",
             "https://github.com/cdcepi/FluSight-forecast-hub.git", c.hub])
        run([c.git, "-C", c.hub, "sparse-checkout", "add", "model-output", "target-data",
             "auxiliary-data", "hub-config", "reports"])
    eg = os.path.join(c.gitdir, "owid_energy_git")
    if not os.path.exists(eg):
        run([c.git, "clone", "--filter=blob:none", "--no-checkout",
             "https://github.com/owid/energy-data.git", eg])
    ais = os.path.join(c.gitdir, "AI-Scientist")
    if not os.path.exists(ais):
        run([c.git, "clone", "--depth", "1", "https://github.com/SakanaAI/AI-Scientist", ais],
            env=dict(c.env, GIT_LFS_SKIP_SMUDGE="1"))


def stage_tests(c):
    run([sys.executable, "-I", "-m", "pytest", "-q", os.path.join(CODE, "test_supportaudit.py"),
         os.path.join(CODE, "test_ceilingaudit.py")])


def stage_download(c):
    for k, url in UCI.items():
        d = c.uci if k == "x" else os.path.join(c.uci, k)
        z = os.path.join(d, f"{k}.zip")
        fetch(url, z)
        unzip(z, os.path.join(c.uci, "x") if k == "x" else os.path.join(d, "x"))
    # Bank Marketing ships a nested archive; Readmission's csv may sit in a subfolder
    unzip(os.path.join(c.uci, "bank", "x", "bank-additional.zip"),
          os.path.join(c.uci, "bank", "x", "bank-additional"))
    target = os.path.join(c.uci, "x", "diabetic_data.csv")
    if not os.path.exists(target):
        for base, _, files in os.walk(os.path.join(c.uci, "x")):
            if "diabetic_data.csv" in files:
                shutil.copy2(os.path.join(base, "diabetic_data.csv"), target)
                break
    cov = os.path.join(c.uci, "covertype", "x", "covtype.data.gz")
    assert os.path.exists(cov), cov
    for name, url in FILES.items():
        fetch(url, c.d(*name.split("/")))
    fetch(META_URL, c.d("ncov_open_metadata.tsv.zst"))
    git_clones(c)


def stage_flusight(c):
    git_clones(c)
    R, h, k = c.R, c.hub, c.cache
    py("flusight_analysis.py", "--hub", h, "--out", R, env=c.env)
    py("flusight_support.py", "--hub", h, "--out", R, env=c.env)
    py("published_score_bound.py", R, env=c.env)
    py("flusight_seasons.py", "--hub", h, "--out", R, "--cache", k, env=c.env)
    py("flusight_reorder_sig.py", "--hub", h, "--out", R, "--cache", k, env=c.env)
    py("flusight_theory_checks.py", "--hub", h, "--cache", k, "--out", R, env=c.env)
    py("flusight_multiplicity.py", "--hub", h, "--cache", k, "--out", R, env=c.env)
    py("flusight_vintage_audit.py", "--hub", h, "--out", R, env=c.env)
    py("flusight_realtime.py", "--hub", h, "--cache", k, "--out", R, env=c.env)


def stage_grid(c):
    R = c.R
    py("grid_rebuild.py", "--protocol", os.path.join(PROTO, "protocol.json"),
       "--energy", c.d("owid-energy-data.csv"), "--vacc", c.d("vaccinations.csv"), "--out", R)
    py("grid_summary.py", "--results", R, "--energy", c.d("owid-energy-data.csv"),
       "--vacc", c.d("vaccinations.csv"))
    py("uci_readmission.py", "--data", os.path.join(c.uci, "x", "diabetic_data.csv"), "--out", R)
    py("synthetic_study.py", "--out", R)
    py("recheck_external.py", "--results", R)
    git_clones(c)
    py("iclr_reviewer_analysis.py", "--bench", os.path.join(c.gitdir, "AI-Scientist", "review_iclr_bench"),
       "--out", os.path.join(R, "rebuild_iclr"))
    py("nextstrain_lineages.py", "--counts", c.d("pango_global.tsv.gz"), "--out", R)


def stage_fsn(c):
    R, fsn = c.R, c.d("fsn")
    py("fsn_download.py", "--out", fsn)
    py("fsn_vintages.py", "--out", fsn, env=c.env)   # anonymous ~2 h; DELPHI_EPIDATA_KEY: minutes
    py("fsn_analysis.py", "--data", fsn, "--out", R, "--final")
    py("fsn_backfill_check.py", "--data", fsn, "--out", R)
    py("fsn_multiplicity.py", "--data", fsn, "--out", R)
    py("fsn_membership_audit.py", "--results", R)
    rt = os.path.join(R, "fsn_realtime")
    os.makedirs(rt, exist_ok=True)
    py("fsn_analysis.py", "--data", fsn, "--out", rt)
    py("fsn_multiplicity.py", "--data", fsn, "--out", rt, "--vintage")


def stage_timing(c):
    git_clones(c)
    R = c.R
    py("grid_vintage_audit.py", "--repo", os.path.join(c.gitdir, "owid_energy_git"), "--git", c.git,
       "--energy", c.d("owid-energy-data.csv"), "--cache", c.d("owid_energy_vintages"), "--out", R)
    fetch(META_URL, c.d("ncov_open_metadata.tsv.zst"))
    py("lineage_vintage_audit.py", "--meta", c.d("ncov_open_metadata.tsv.zst"),
       "--counts", c.d("pango_global.tsv.gz"), "--out", R)


def stage_classification(c):
    py("classification_study.py", "--uci", c.uci, "--protocol",
       os.path.join(PROTO, "classification.json"), "--out", c.R, "--resume")
    py("classification_summary.py", "--results", c.R)
    py("synthetic_membership.py", "--out", c.R)


def stage_deep(c):
    out = os.path.join(c.R, "cls_deep")
    py("classification_study.py", "--uci", c.uci, "--protocol",
       os.path.join(PROTO, "classification_deep.json"), "--out", out, "--resume")
    py("classification_summary.py", "--results", out)
    py("deep_compare.py", "--main", c.R, "--deep", out)


def stage_prophet(c):
    out = os.path.join(c.R, "prophet")
    os.makedirs(out, exist_ok=True)
    table = os.path.join(ROOT, "results", "prophet", "prophet_table6_published.csv")
    if not os.path.exists(os.path.join(out, "prophet_table6_published.csv")):
        shutil.copy2(table, out)
    py("prophet_settled_audit.py", "--csv", c.d("prophet", "subset_data_3000.csv"),
       "--cache", c.d("kalshi_cache"), "--out", out)
    py("prophet_certify.py", "--units", os.path.join(out, "exp_Q_prophet_units.csv"),
       "--table", os.path.join(out, "prophet_table6_published.csv"), "--out", out)


KG_BASE = "https://web.informatik.uni-mannheim.de/pi1/"
KG_FILES = {
    "wnrr.tar.gz": "https://www.uni-mannheim.de/media/Einrichtungen/dws/pi1/kge_datasets/wnrr.tar.gz",
    "WNdb-3.0.tar.gz": "https://wordnetcode.princeton.edu/3.0/WNdb-3.0.tar.gz",
    "wnrr-rescal.pt": KG_BASE + "iclr2020-models/wnrr-rescal.pt",
    "wnrr-transe.pt": KG_BASE + "iclr2020-models/wnrr-transe.pt",
    "wnrr-distmult.pt": KG_BASE + "iclr2020-models/wnrr-distmult.pt",
    "wnrr-complex.pt": KG_BASE + "iclr2020-models/wnrr-complex.pt",
    "wnrr-conve.pt": KG_BASE + "iclr2020-models/wnrr-conve.pt",
    "wnrr-rotate.pt": KG_BASE + "libkge-models/wnrr-rotate.pt",
}


def stage_kg(c):
    """E37: WN18RR with WordNet POS-determined candidates (released LibKGE checkpoints, ~1 GB)."""
    import tarfile
    kg = c.d("kg")
    for name, url in KG_FILES.items():
        fetch(url, os.path.join(kg, "raw", name))
    for arc, dest in (("wnrr.tar.gz", "wnrr"), ("WNdb-3.0.tar.gz", "wndb")):
        if not os.path.exists(os.path.join(kg, dest)):
            with tarfile.open(os.path.join(kg, "raw", arc)) as t:
                t.extractall(os.path.join(kg, dest), filter="data")
    py("kg_pos_study.py", "--data", kg, "--out", os.path.join(c.R, "kg"))


def stage_movielens(c):
    """E38 exactness check only (release year vs rating time). GroupLens' certificate chain may
    not verify on old Windows trust stores; Colab's is current."""
    ml = c.d("movielens")
    for z in ("ml-1m.zip", "ml-20m.zip"):
        fetch(f"https://files.grouplens.org/datasets/movielens/{z}", os.path.join(ml, z))
    py("movielens_rule_check.py", "--data", ml, "--out", os.path.join(c.R, "movielens"))


def stage_summaries(c):
    py("ranking_stability.py", "--results", c.R)
    py("disclosure_bits.py", "--results", c.R)
    py("hub_population_test.py", "--results", c.R)


def stage_figures(c):
    py("make_figures_v2.py", c.R, os.path.join(c.R, "figs"))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--gitdir", default=None)
    ap.add_argument("--seed-results", action="store_true")
    ap.add_argument("stages", nargs="+", choices=STAGES + ["all"])
    a = ap.parse_args()
    c = Ctx(a)
    if a.seed_results:
        seed_results(c)
    todo = STAGES if "all" in a.stages else a.stages
    for s in todo:
        t0 = time.time()
        log(f"===== stage {s}")
        globals()[f"stage_{s}"](c)
        log(f"===== stage {s} done in {(time.time() - t0) / 60:.1f} min")


if __name__ == "__main__":
    main()
