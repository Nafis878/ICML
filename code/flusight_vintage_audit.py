#!/usr/bin/env python3
"""Feasibility-timing audit for FluSight (taxonomy of determined support, revision 4).

The paper's rule flags a rate-change category as impossible from the baseline count of the
week before the reference date (`fa.annotate_determined`). That baseline is read from the
FINAL admissions file. Here the same rule is recomputed from the vintage a forecaster could
see: the hub's `target-data/time-series.parquet` stores every weekly snapshot (`as_of`).

Vintage choice (fixed in advance):
  strict  : latest as_of <= reference_date - 3 days (the Wednesday submission deadline)
  lenient : latest as_of <= reference_date
For each rate-change row we report whether the real-time rule and the final rule agree:
  both, final-only (missed in real time), vintage-only (flagged in real time only), and
  counterexamples of the real-time rule (flagged rows whose category occurred).
A rule with no disagreement and no counterexample is Category I (exact with information
available before the outcome); otherwise it is Category II with the measured error.

Usage: python -I flusight_vintage_audit.py --hub <FluSight-forecast-hub> --out results
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flusight_analysis as fa  # noqa: E402
from flusight_seasons import season_of  # noqa: E402


def realtime_flags(rc, ts, loc, lag_days):
    """Recompute det_ld / det_both with the baseline count from the vintage visible
    `lag_days` before the reference date."""
    asofs = np.array(sorted(ts.as_of.unique()))
    cut = (rc.reference_date - pd.Timedelta(days=lag_days)).values
    idx = np.searchsorted(asofs, cut, side="right") - 1
    rc = rc.copy()
    rc["as_of"] = pd.NaT
    ok = idx >= 0
    rc.loc[ok, "as_of"] = asofs[idx[ok]]
    v = ts[["as_of", "location", "target_end_date", "observation"]].rename(
        columns={"target_end_date": "base_date", "observation": "y_base_rt"})
    rc = rc.merge(v, on=["as_of", "location", "base_date"], how="left")
    rate = rc.y_base_rt / rc.population * 1e5
    big = rc.y_base_rt >= fa.MIN_COUNT_CHANGE
    ld_possible = (rate >= rc.horizon.map(fa.L_LARGE)) & big
    dec_possible = (rate >= rc.horizon.map(fa.S_STABLE)) & big
    known = rc.y_base_rt.notna()
    rc["rt_ld"] = known & (rc.output_type_id == "large_decrease") & ~ld_possible
    rc["rt_both"] = rc.rt_ld | (known & (rc.output_type_id == "decrease") & ~dec_possible)
    rc["rt_known"] = known
    return rc


def summarise(rc, final_col, rt_col, label):
    rows = []
    for season, g in rc.groupby("season"):
        f, r = g[final_col], g[rt_col]
        neg = g.oracle_value == 0
        rows.append(dict(
            vintage=label, rule=final_col, season=season, rows=len(g),
            baseline_known=int(g.rt_known.sum()),
            final_flagged=int(f.sum()), realtime_flagged=int(r.sum()),
            both=int((f & r).sum()), final_only=int((f & ~r).sum()),
            realtime_only=int((r & ~f).sum()),
            realtime_counterexamples=int((r & ~neg).sum()),
            final_counterexamples=int((f & ~neg).sum()),
            baseline_revised_share=float((g.y_base != g.y_base_rt)[g.rt_known].mean()),
        ))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    loc, adm, orc = fa.load_reference(a.hub)
    rc = fa.annotate_determined(loc, adm, orc)
    rc["season"] = season_of(rc.reference_date)
    ts = pd.read_parquet(os.path.join(a.hub, "target-data", "time-series.parquet"))
    ts = ts[ts.target == "wk inc flu hosp"].copy()
    ts["as_of"] = pd.to_datetime(ts.as_of)
    ts["target_end_date"] = pd.to_datetime(ts.target_end_date)
    ts["location"] = ts.location.astype(str).str.zfill(2)
    rc["location"] = rc.location.astype(str).str.zfill(2)
    out = []
    for label, lag in [("strict (Wed deadline)", 3), ("lenient (reference date)", 0)]:
        R = realtime_flags(rc, ts, loc, lag)
        for col, rt in [("det_ld", "rt_ld"), ("det_both", "rt_both")]:
            out += summarise(R, col, rt, label)
    T = pd.DataFrame(out)
    os.makedirs(a.out, exist_ok=True)
    T.to_csv(os.path.join(a.out, "exp_I_flusight_vintage.csv"), index=False)
    pd.set_option("display.width", 250)
    print(T.to_string(index=False))
    tot = T.groupby(["vintage", "rule"])[["final_flagged", "realtime_flagged", "both", "final_only",
                                          "realtime_only", "realtime_counterexamples"]].sum()
    print(tot.to_string())


if __name__ == "__main__":
    main()
