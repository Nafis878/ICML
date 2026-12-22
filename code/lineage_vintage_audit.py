#!/usr/bin/env python3
"""Timing audit of the lineage rule (rev. 4): Category I or II?

Benchmark (nextstrain_lineages.py, E19): unit (lineage, origin month t); f0 = global share over
months t-3..t-1; label y = 1 iff f1 >= 10 f0 and f1 >= 0.01; rule f0 > 0.1 => y = 0, exact on
FINAL counts. The timing question: at the start of month t a forecaster sees only sequences
SUBMITTED before month t. Late submissions change f0, hence membership.

Real-time counts are rebuilt from the Nextstrain open metadata (data.nextstrain.org/files/ncov/
open/metadata.tsv.zst; columns date, date_submitted, country, Nextclade_pango). Filters: complete
collection date (YYYY-MM-DD), country among the 134 locations of the benchmark counts file,
non-empty lineage. Step 1 validates the reconstruction: final shares from the metadata are
compared with the counts file the benchmark uses. Step 2: for every benchmark unit, the
real-time share uses only sequences with submission month < t. Units absent in real time
(no sequence submitted yet) are counted as not flagged.

Usage: python -I lineage_vintage_audit.py --meta metadata.tsv.zst --counts pango_global.tsv.gz --out results
"""
import argparse
import io
import os
import sys

import numpy as np
import pandas as pd
import zstandard
from scipy.stats import beta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import nextstrain_lineages as nl  # noqa: E402


def cp_upper(k, n, alpha=0.05):
    return 1.0 if n == 0 or k >= n else float(beta.ppf(1 - alpha, k + 1, n - k))


def month_index(s):
    d = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    return d.dt.year * 12 + d.dt.month - 1


def read_meta(path, locations, cache):
    """(collection month, lineage, submission month) -> sequences, cached as parquet."""
    if os.path.exists(cache):
        return pd.read_parquet(cache)
    parts, n_read = [], 0
    with open(path, "rb") as fh:
        stream = io.TextIOWrapper(zstandard.ZstdDecompressor().stream_reader(fh), encoding="utf8")
        for ch in pd.read_csv(stream, sep="\t", usecols=["date", "country", "date_submitted", "Nextclade_pango"],
                              dtype=str, chunksize=500_000):
            n_read += len(ch)
            ch = ch[ch.country.isin(locations) & ch.Nextclade_pango.notna() & (ch.Nextclade_pango != "?")
                    & ch.date.str.fullmatch(r"\d{4}-\d{2}-\d{2}", na=False)]
            g = pd.DataFrame(dict(m=month_index(ch.date), sm=month_index(ch.date_submitted),
                                  clade=ch.Nextclade_pango.values)).dropna()
            parts.append(g.groupby(["m", "clade", "sm"]).size().rename("n").reset_index())
            print(f"  read {n_read:,} rows", flush=True)
    A = pd.concat(parts).groupby(["m", "clade", "sm"]).n.sum().reset_index()
    A[["m", "sm"]] = A[["m", "sm"]].astype(int)
    A.to_parquet(cache)
    return A


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meta", required=True)
    ap.add_argument("--counts", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cnt = pd.read_csv(a.counts, sep="\t", parse_dates=["date"])
    locs = set(cnt.location.unique())
    A = read_meta(a.meta, locs, os.path.splitext(a.meta)[0] + "_agg.parquet")
    X = nl.build(a.counts)                                  # the benchmark units, final labels
    # ---- step 1: validate the reconstruction against the counts file (final shares)
    cnt["m"] = cnt.date.dt.year * 12 + cnt.date.dt.month - 1
    Gc = cnt.groupby(["m", "clade"]).sequences.sum()
    Gm = A.groupby(["m", "clade"]).n.sum()
    # ---- step 2: real-time f0 per unit
    rows = []
    for t, U in X.groupby("origin"):
        b = [t - 3, t - 2, t - 1]
        W = A[A.m.isin(b)]
        fin_tot = W.n.sum()
        fin_share = W.groupby("clade").n.sum() / max(fin_tot, 1)
        R = W[W.sm < t]
        rt_tot = R.n.sum()
        rt_share = R.groupby("clade").n.sum() / rt_tot if rt_tot > 0 else pd.Series(dtype=float)
        rows.append(pd.DataFrame(dict(clade=U.clade.values, origin=t, f0=U.f0.values, y=U.y.values,
                                      det=U.det.values,
                                      f0_meta_final=fin_share.reindex(U.clade).fillna(0).values,
                                      f0_rt=rt_share.reindex(U.clade).fillna(0).values,
                                      rt_coverage=rt_tot / max(fin_tot, 1))))
    D = pd.concat(rows, ignore_index=True)
    D.to_csv(os.path.join(a.out, "exp_P_lineage_vintage_units.csv"), index=False)
    det_meta = D.f0_meta_final > 0.1
    rt = D.f0_rt > 0.1
    out = dict(
        units=len(D), origins=D.origin.nunique(),
        validation_corr_f0=float(np.corrcoef(D.f0, D.f0_meta_final)[0, 1]),
        validation_max_abs_f0=float((D.f0 - D.f0_meta_final).abs().max()),
        validation_det_agree=float((det_meta == D.det).mean()),
        validation_det_counts=int(D.det.sum()), validation_det_meta=int(det_meta.sum()),
        rt_coverage_median=float(D.groupby("origin").rt_coverage.first().median()),
        final_flag=int(D.det.sum()), rt_flag=int(rt.sum()), both=int((D.det & rt).sum()),
        final_only=int((D.det & ~rt).sum()), rt_only=int((rt & ~D.det).sum()),
        final_counterexamples=int((D.det & (D.y == 1)).sum()),
        rt_counterexamples=int((rt & (D.y == 1)).sum()))
    out["rt_cex_cp95"] = cp_upper(out["rt_counterexamples"], out["rt_flag"])
    out["disagree_cp95"] = cp_upper(out["final_only"] + out["rt_only"], out["units"])
    pd.DataFrame([out]).to_csv(os.path.join(a.out, "exp_P_lineage_vintage_audit.csv"), index=False)
    for k, v in out.items():
        print(f"{k}: {v}")


if __name__ == "__main__":
    main()
