#!/usr/bin/env python3
"""Counts of the public data quoted in the appendices that no analysis script stores.

  energy_versions        versions of owid-energy-data.csv in the data's git history
                         (first and last commit month)                       grid_vintage_audit.py
  vacc_series_above_1    vaccination series whose monthly coverage exceeds 1, and the maximum
                         (same monthly series as grid_rebuild.vacc_series)
  fsn_bins               bins of the FluSight Network "season peak percentage" target
  lineage_countries      locations in the Nextstrain counts file             lineage_vintage_audit.py
  metadata_records       open-metadata sequences kept by lineage_vintage_audit.read_meta
  bank_duration0         Bank Marketing calls with duration 0, and how many subscribed

Usage: python -I data_counts.py --energy-git <owid_energy_git> --git <git> --vacc <vaccinations.csv>
         --fsn <fsn> --counts <pango_global.tsv.gz> --meta <metadata.tsv.zst> --bank <bank-additional-full.csv>
         --out results
Writes exp_S_data_counts.csv (refuses to overwrite an existing file).
"""
import argparse
import os
import subprocess
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grid_rebuild import vacc_series  # noqa: E402
from lineage_vintage_audit import read_meta  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    for k in ("energy-git", "git", "vacc", "fsn", "counts", "meta", "bank", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args()
    path = os.path.join(a.out, "exp_S_data_counts.csv")
    if os.path.exists(path):
        sys.exit(f"{path} exists; result files are never overwritten")
    rows = []

    def put(quantity, value, source):
        rows.append(dict(quantity=quantity, value=value, source=source))

    log = subprocess.run([a.git, "-C", a.energy_git, "log", "--reverse", "--format=%cI", "--",
                          "owid-energy-data.csv"], capture_output=True, text=True, check=True).stdout.split()
    put("energy_versions", len(log), "git log owid-energy-data.csv")
    put("energy_first_year", int(log[0][:4]), "git log")
    put("energy_first_month", int(log[0][5:7]), "git log")
    put("energy_last_year", int(log[-1][:4]), "git log")
    put("energy_last_month", int(log[-1][5:7]), "git log")

    v = vacc_series(a.vacc)
    over = v[v.f > 1]
    put("vacc_series_above_1", over.location.nunique(), "grid_rebuild.vacc_series")
    put("vacc_max_coverage", float(v.f.max()), "grid_rebuild.vacc_series")

    F = pd.read_parquet(os.path.join(a.fsn, "fsn_forecasts.parquet"), columns=["Target", "Bin_start_incl"])
    F = F[F.Target == "Season peak percentage"]
    put("fsn_bins", F.Bin_start_incl.nunique(), "fsn_forecasts.parquet, Season peak percentage")

    cnt = pd.read_csv(a.counts, sep="\t", usecols=["location"])
    locs = set(cnt.location.unique())
    put("lineage_countries", len(locs), "counts file locations")
    A = read_meta(a.meta, locs, os.path.splitext(a.meta)[0] + "_agg.parquet")
    put("metadata_records", int(A.n.sum()), "lineage_vintage_audit.read_meta")

    B = pd.read_csv(a.bank, sep=";")
    put("bank_calls", len(B), "bank-additional-full.csv")
    put("bank_duration0", int((B.duration == 0).sum()), "bank-additional-full.csv")
    put("bank_duration0_yes", int(((B.duration == 0) & (B.y == "yes")).sum()), "bank-additional-full.csv")

    os.makedirs(a.out, exist_ok=True)
    T = pd.DataFrame(rows)
    T.to_csv(path, index=False)
    print(T.to_string(index=False))


if __name__ == "__main__":
    main()
