#!/usr/bin/env python3
"""How much disclosure would real leaderboards need? (the disclosure theorem on real data)

For every model, the remainder score R (the mean kernel on the non-honest part: A_det for
determined negatives) is recovered from the reported and honest scores, R = (M - wH)/(1 - w).
A K-level disclosure publishes the bin of R among K equal-width bins of [0, 1]. Its identified
interval for H is [(M - (1-w)u)/w, (M - (1-w)l)/w], which always contains H, so every
certificate it issues is correct. For each pair we record the smallest K (1..1024) at which:
  * the pair is certified (intervals disjoint), and
  * if the pair is reordered (honest order opposite to the reported one), the reversal is
    identified (Theorem 2.3: impossible at K = 1, i.e. from published scores alone).
Output: results/exp_M_disclosure_bits.csv (per pair) and _summary.csv (per source).

Usage: python -I disclosure_bits.py --results results
"""
import argparse
import itertools
import math
import os

import numpy as np
import pandas as pd

KS = [1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1024]


def interval(M, w, lo, hi):
    a = (M - (1 - w) * hi) / w
    b = (M - (1 - w) * lo) / w
    return max(0.0, a), min(1.0, b)


def board_pairs(source, board, M, H, w, holm=None):
    """M, H: dict model -> reported / honest score; w: honest share; holm: set of (i, j) keys."""
    if w >= 1:   # nothing determined: intervals are points, every untied pair is certified
        R = {m: 0.0 for m in M}
    else:
        R = {m: min(1.0, max(0.0, (M[m] - w * H[m]) / (1 - w))) for m in M}
    out = []
    for i, j in itertools.combinations(sorted(M), 2):
        reord = (M[i] - M[j]) * (H[i] - H[j]) < 0      # strict reversal
        kc = None
        for K in KS:
            if K == 1:
                Ii, Ij = interval(M[i], w, 0.0, 1.0), interval(M[j], w, 0.0, 1.0)
            else:
                bi, bj = min(int(R[i] * K), K - 1), min(int(R[j] * K), K - 1)
                Ii = interval(M[i], w, bi / K, (bi + 1) / K)
                Ij = interval(M[j], w, bj / K, (bj + 1) / K)
            if Ii[0] > Ij[1] or Ij[0] > Ii[1]:
                kc = K
                break
        out.append(dict(source=source, board=board, i=i, j=j, rho_eff=1 - w,
                        d_rep=M[i] - M[j], d_att=H[i] - H[j], reordered=bool(reord),
                        holm_sig=bool(holm is not None and (i, j) in holm),
                        k_certify=kc, bits_certify=None if kc is None else math.log2(kc)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    R = ap.parse_args().results
    rows = []
    # FluSight one-vs-rest AUC, non-reference teams
    O = pd.read_csv(os.path.join(R, "exp_A_ovr_auc.csv"))
    O = O[(O.model != "FluSight-equal_cat") & O.cls.isin(["large_decrease", "decrease"])].dropna(subset=["A_rep"])
    A = pd.read_csv(os.path.join(R, "exp_A_multiplicity.csv"))
    for (s, c), d in O.groupby(["season", "cls"]):
        a = A[(A.season == s) & A.metric.str.contains(c) & A.holm_rep.astype(bool)]
        holm = set(zip(a.i, a.j)) | set(zip(a.j, a.i))
        rows += board_pairs("FluSight", f"{s} {c}", dict(zip(d.model, d.A_rep)),
                            dict(zip(d.model, d.A_att)), 1 - d.rho.iloc[0], holm)
    # FluSight Network
    H = pd.read_csv(os.path.join(R, "exp_H_fsn_models.csv"))
    Mu = pd.read_csv(os.path.join(R, "exp_H_fsn_multiplicity.csv"))
    for (s, tau), d in H.groupby(["season", "tau"]):
        m = Mu[(Mu.season == s) & (Mu.tau == tau) & Mu.holm_all.astype(bool)]
        holm = set(zip(m.i, m.j)) | set(zip(m.j, m.i))
        rows += board_pairs("FluSight Network", f"{s} tau={tau}", dict(zip(d.model, d.A_rep)),
                            dict(zip(d.model, d.A_att)), 1 - d.rho.iloc[0], holm)
    # energy / vaccination grid (duplicate scorer neg_cur_freq excluded), readmission CV, lineages, ICLR
    B = pd.read_csv(os.path.join(R, "exp_B_grid_scorers.csv"))
    B = B[B.scorer != "neg_cur_freq"]
    for (dom, f, g), d in B.groupby(["domain", "floor", "growth"]):
        src = "grid electricity" if str(dom).startswith("elec") else "grid vaccination"
        rows += board_pairs(src, f"floor={f} growth={g}", dict(zip(d.scorer, d.A_rep)),
                            dict(zip(d.scorer, d.A_att)), 1 - d.rho.iloc[0])
    C = pd.read_csv(os.path.join(R, "exp_C_readmission.csv"))
    for v, d in C.groupby("variant"):
        rows += board_pairs("readmission CV", v, dict(zip(d.model, d.A_rep)),
                            dict(zip(d.model, d.A_att)), 1 - d.rho.iloc[0])
    F = pd.read_csv(os.path.join(R, "exp_F_nextstrain_scorers.csv"))
    for sp, d in F.groupby("split"):
        rows += board_pairs("lineages", sp, dict(zip(d.scorer, d.A_rep)),
                            dict(zip(d.scorer, d.A_att)), 1 - d.rho.iloc[0])
    fi = os.path.join(R, "rebuild_iclr", "exp_aiscientist_leaderboard.csv")
    if os.path.exists(fi):
        I = pd.read_csv(fi)
        rows += board_pairs("ICLR reviews", "all", dict(zip(I.config, I.reported)),
                            dict(zip(I.config, I.corrected)), 1 - 87 / 316)
    # classification study (documented and learned rules)
    fp = os.path.join(R, "exp_J_cls_models.csv")
    if os.path.exists(fp):
        J = pd.read_csv(fp)
        Pp = pd.read_csv(os.path.join(R, "exp_J_cls_pairs.csv"))
        for (ds, seed, rule), d in J.groupby(["dataset", "seed", "rule"]):
            p = Pp[(Pp.dataset == ds) & (Pp.seed == seed) & (Pp.rule == rule) & Pp.holm_rep.astype(bool)]
            holm = set(zip(p.i, p.j)) | set(zip(p.j, p.i))
            rows += board_pairs(f"classification {ds} ({rule})", f"seed {seed}",
                                dict(zip(d.config, d.test_rep)), dict(zip(d.config, d.test_att)),
                                d.w.iloc[0], holm)
    T = pd.DataFrame(rows)
    T.to_csv(os.path.join(R, "exp_M_disclosure_bits.csv"), index=False)
    summ = []
    for src, g in T.groupby("source", sort=False):
        r = dict(source=src, pairs=len(g), reordered=int(g.reordered.sum()),
                 reordered_holm=int((g.reordered & g.holm_sig).sum()))
        for K in [1, 2, 4, 8, 16, 64]:
            ok = g.k_certify.notna() & (g.k_certify <= K)
            r[f"cert_K{K}"] = int(ok.sum())
            r[f"rev_id_K{K}"] = int((ok & g.reordered).sum())
            r[f"rev_holm_id_K{K}"] = int((ok & g.reordered & g.holm_sig).sum())
        rv = g[g.reordered]
        r["bits_rev_median"] = float(rv.bits_certify.median()) if len(rv) else np.nan
        rh = g[g.reordered & g.holm_sig]
        r["bits_rev_holm_median"] = float(rh.bits_certify.median()) if len(rh) else np.nan
        r["bits_all_median"] = float(g.bits_certify.median())
        r["never_certified_K1024"] = int(g.k_certify.isna().sum())
        summ.append(r)
    S = pd.DataFrame(summ)
    S.to_csv(os.path.join(R, "exp_M_disclosure_bits_summary.csv"), index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    print(S.T.to_string())


if __name__ == "__main__":
    main()
