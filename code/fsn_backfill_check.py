#!/usr/bin/env python3
"""How different is the running maximum of wILI as published at week w from the running
maximum of the final values? Uses whatever ILINet vintages were cached by fsn_vintages.py.

Usage: python -I fsn_backfill_check.py --data <fsn data dir> --out results
"""
import argparse
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fsn_analysis as fa  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rows = []
    for f in sorted(glob.glob(os.path.join(a.data, "vintage_cache", "*_*.json"))):
        rows += json.load(open(f))["epidata"]
    V = pd.DataFrame(rows)
    T_all = pd.read_csv(os.path.join(a.data, "target-multivals.csv"))
    Fin = fa.final_series(T_all)
    out = []
    for reg, s0 in V.assign(s0=V.epiweek // 100 - (V.epiweek % 100 < 40)).groupby(["region", "s0"]).size().index:
        season = f"{s0}/{s0 + 1}"
        # forecast weeks of THIS season only (week 41 .. week 20 of the next year); without the
        # upper cap, later seasons' issues leak into the running maximum once >1 season is cached
        weeks = sorted(V[(V.region == reg) & (V.issue >= s0 * 100 + 41)
                         & (V.issue <= (s0 + 1) * 100 + 20)].issue.unique())
        for w in weeks:
            mv = fa.observed_max(V, reg, season, w)
            # same window as the final series (week 40 is not in the final series)
            vv = V[(V.region == reg) & (V.issue <= w) & (V.epiweek >= s0 * 100 + 41) & (V.epiweek <= w)]
            vv = vv[vv.issue == vv.issue.max()]
            mv41 = float(np.round(vv.wili.max(), 1)) if len(vv) else np.nan
            mf = fa.observed_max(Fin, reg, season, w)
            out.append(dict(region=reg, season=season, w=w, M_published=mv, M_published_41=mv41, M_final=mf))
    D = pd.DataFrame(out).dropna()
    D["diff"] = D.M_final - D.M_published_41
    D.to_csv(os.path.join(a.out, "exp_H_fsn_backfill.csv"), index=False)
    print(D.groupby(["region", "season"])["diff"].describe().round(3).to_string())
    print("share of weeks with different binned maximum:", (D["diff"].abs() > 1e-9).mean().round(3),
          "| final above published:", (D["diff"] > 1e-9).mean().round(3),
          "| max |diff|:", D["diff"].abs().max())


if __name__ == "__main__":
    main()
