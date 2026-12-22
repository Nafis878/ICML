#!/usr/bin/env python3
"""FluSight real-time audit: why rows flagged on final data are not flagged in real time.

flusight_vintage_audit.py counts rows flagged only on final data. This script splits that count
into rows whose real-time baseline is unknown (no vintage at or before the cut-off holds the
baseline week) and rows whose real-time baseline is known but does not trigger the rule.
Same vintages, rules and thresholds as flusight_vintage_audit.py.

Usage: python -I flusight_vintage_unknown.py --hub <FluSight-forecast-hub> --out results
Writes exp_I_flusight_vintage_unknown.csv (refuses to overwrite an existing file).
"""
import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flusight_analysis as fa  # noqa: E402
from flusight_seasons import season_of  # noqa: E402
from flusight_vintage_audit import realtime_flags  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--hub", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    path = os.path.join(a.out, "exp_I_flusight_vintage_unknown.csv")
    if os.path.exists(path):
        sys.exit(f"{path} exists; result files are never overwritten")
    loc, adm, orc = fa.load_reference(a.hub)
    rc = fa.annotate_determined(loc, adm, orc)
    rc["season"] = season_of(rc.reference_date)
    ts = pd.read_parquet(os.path.join(a.hub, "target-data", "time-series.parquet"))
    ts = ts[ts.target == "wk inc flu hosp"].copy()
    ts["as_of"] = pd.to_datetime(ts.as_of)
    ts["target_end_date"] = pd.to_datetime(ts.target_end_date)
    ts["location"] = ts.location.astype(str).str.zfill(2)
    rc["location"] = rc.location.astype(str).str.zfill(2)
    rows = []
    for label, lag in [("strict (Wed deadline)", 3), ("lenient (reference date)", 0)]:
        R = realtime_flags(rc, ts, loc, lag)
        for col, rt in [("det_ld", "rt_ld"), ("det_both", "rt_both")]:
            for season, g in R.groupby("season"):
                fo = g[col] & ~g[rt]
                rows.append(dict(vintage=label, rule=col, season=season, rows=len(g),
                                 final_only=int(fo.sum()),
                                 final_only_baseline_unknown=int((fo & ~g.rt_known).sum()),
                                 final_only_baseline_known=int((fo & g.rt_known).sum())))
    os.makedirs(a.out, exist_ok=True)
    T = pd.DataFrame(rows)
    T.to_csv(path, index=False)
    print(T.to_string(index=False))


if __name__ == "__main__":
    main()
