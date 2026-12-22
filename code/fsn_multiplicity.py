#!/usr/bin/env python3
"""Multiplicity-corrected separation of reported orderings on the FluSight Network hub.

For every model pair in every (season, tau) cell, the reported AUC gap Delta_rep gets a
week-block bootstrap standard error (B = 1000 resamples of forecast weeks within the
season), a two-sided normal p-value p = 2 Phi(-|Delta_rep| / se), and three corrections:
  primary    Holm at alpha = 0.05 over ALL pairs (10,530): conservative, valid under any
             dependence, and immune to selecting the reordered pairs after the fact;
  secondary  Holm over the reordered pairs only; Benjamini-Hochberg (FDR 0.05) over all.
A reordered pair counts as a separated reversal if its reported ordering is significant.
(The uncorrected count in exp_H_fsn_pairs.csv used >= 97.5% of 200 resamples.)

Usage: python -I fsn_multiplicity.py --data <fsn data dir> --out results [--B 1000]
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fsn_analysis as fa  # noqa: E402
from supportaudit import decompose  # noqa: E402


def holm(p, alpha=0.05):
    p = np.asarray(p, float)
    order = np.argsort(p)
    m = len(p)
    rej = np.zeros(m, bool)
    for k, idx in enumerate(order):
        if p[idx] <= alpha / (m - k):
            rej[idx] = True
        else:
            break
    return rej


def bh(p, alpha=0.05):
    p = np.asarray(p, float)
    m = len(p)
    order = np.argsort(p)
    thresh = alpha * np.arange(1, m + 1) / m
    passed = p[order] <= thresh
    rej = np.zeros(m, bool)
    if passed.any():
        kmax = np.max(np.flatnonzero(passed))
        rej[order[:kmax + 1]] = True
    return rej


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=int, default=1000)
    ap.add_argument("--vintage", action="store_true",
                    help="real-time determined set from ILINet vintages (pairs from fsn_analysis without --final)")
    a = ap.parse_args()
    fa.FINAL = not a.vintage
    F, T, V = fa.load(a.data)
    D = fa.build_items(F, T, V)
    pairs = pd.read_csv(os.path.join(a.out, "exp_H_fsn_pairs.csv"))
    rng = np.random.default_rng(20261223)
    rows = []
    for s in sorted(D.season.unique()):
        Ds = D[D.season == s]
        models, common = fa.panel(Ds)
        Dp = Ds[Ds.model.isin(models) & Ds.item.isin(common)].sort_values(["model", "item"])
        base = Dp[Dp.model == models[0]]
        weeks = base.epiweek.values
        uw = np.unique(weeks)
        mem = [np.flatnonzero(weeks == w) for w in uw]
        draws = [np.concatenate([mem[k] for k in rng.integers(0, len(uw), len(uw))]) for _ in range(a.B)]
        for tau in fa.TAUS:
            y = base.peak.values < tau - 1e-9
            det = base.Mbin.values >= tau - 1e-9
            if y.sum() == 0 or (~y & ~det).sum() == 0 or det.sum() == 0:
                continue
            S = np.vstack([1 - Dp[Dp.model == m][f"p{tau}"].values for m in models])
            full = np.array([decompose.auc(S[k], y) for k in range(len(models))])
            boot = []
            for d in draws:
                yd = y[d]
                if yd.all() or not yd.any():
                    continue
                boot.append([decompose.auc(S[k][d], yd) for k in range(len(models))])
            boot = np.array(boot)
            for i in range(len(models)):
                for j in range(i + 1, len(models)):
                    dr = full[i] - full[j]
                    se = np.std(boot[:, i] - boot[:, j], ddof=1)
                    p = 2 * norm.sf(abs(dr) / se) if se > 0 else (0.0 if dr != 0 else 1.0)
                    rows.append(dict(season=s, tau=tau, i=models[i], j=models[j], d_rep_check=dr,
                                     se_boot=se, p=p, n_boot=len(boot)))
        print(s, flush=True)
    R = pd.DataFrame(rows)
    M = pairs.merge(R, on=["season", "tau", "i", "j"], how="left", validate="one_to_one")
    assert M.p.notna().all(), "pair mismatch"
    assert np.allclose(M.d_rep, M.d_rep_check, atol=1e-9), "reported gap mismatch"
    M["sig_raw"] = M.p <= 0.05
    M["holm_all"] = holm(M.p.values)
    M["bh_all"] = bh(M.p.values)
    M["holm_reord"] = False
    r = M.reordered.astype(bool).values
    M.loc[r, "holm_reord"] = holm(M.p.values[r])
    M.to_csv(os.path.join(a.out, "exp_H_fsn_multiplicity.csv"), index=False)
    print("pairs", len(M), "reordered", int(r.sum()))
    for c in ["sig_raw", "bh_all", "holm_reord", "holm_all"]:
        print(f"{c:11s} reordered & significant: {int((M[c] & r).sum())}")
    print("uncorrected 97.5%-of-200 count (exp_H_fsn_pairs):", int(M.separated_rep.fillna(False).astype(bool).sum()))
    sig = M[M.holm_all & r]
    print(pd.concat([sig.i, sig.j]).value_counts().head(8))
    print(sig.groupby("tau").size())


if __name__ == "__main__":
    main()

