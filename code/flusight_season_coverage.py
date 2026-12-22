#!/usr/bin/env python3
"""Which reference dates of each FluSight season are scored (forecast and observed outcome).

A season runs from August to July. The last season in the hub snapshot is still in progress, so
the paper labels it partial, up to the last scored reference date written here.

Usage: python -I flusight_season_coverage.py --hub <FluSight-forecast-hub> --cache <dir> --out <results>
  --cache holds flusight_forecasts.parquet (written by flusight_seasons.py); the hub supplies
  the outcome file. Writes <out>/exp_A_season_coverage.csv (a new file).
"""
import argparse
import os
import subprocess
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flusight_analysis as fa  # noqa: E402
from flusight_seasons import season_of  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = os.path.join(a.out, "exp_A_season_coverage.csv")
    if os.path.exists(out):
        sys.exit(f"{out} exists; result files are never overwritten")
    loc, adm, orc = fa.load_reference(a.hub)
    rc = fa.annotate_determined(loc, adm, orc)
    F = pd.read_parquet(os.path.join(a.cache, "flusight_forecasts.parquet"))
    key = ["reference_date", "location", "horizon", "output_type_id"]
    rc["reference_date"] = pd.to_datetime(rc.reference_date)
    F["reference_date"] = pd.to_datetime(F.reference_date)
    J = F.merge(rc[key], on=key, how="inner")
    J["season"] = season_of(J.reference_date)
    cov = J.groupby("season").agg(first_scored=("reference_date", "min"),
                                  last_scored=("reference_date", "max"),
                                  scored_weeks=("reference_date", "nunique"),
                                  scored_rows=("value", "size")).reset_index()
    for c in ["first_scored", "last_scored"]:
        cov[c] = cov[c].dt.strftime("%Y-%m-%d")
    git = os.environ.get("GIT", "git")
    try:
        head = subprocess.run([git, "-C", a.hub, "log", "-1", "--format=%H %cs"], capture_output=True,
                              text=True, check=True).stdout.split()
        cov["hub_commit"], cov["hub_commit_date"] = head[0], head[1]
    except (OSError, subprocess.CalledProcessError):
        cov["hub_commit"], cov["hub_commit_date"] = "", ""
    cov.to_csv(out, index=False)
    print(cov.to_string(index=False))
    print("wrote", out)


if __name__ == "__main__":
    main()
