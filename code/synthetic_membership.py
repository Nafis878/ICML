#!/usr/bin/env python3
"""Controlled study of imperfect feasibility identification (the robust-certificate theorem).

Each replicate: n units, positive share 0.2, true determined negatives D (share rho of the
negatives). Eight models: positives ~ N(mu_k, 1), attainable negatives ~ N(0, 1), determined
negatives ~ N(delta_k, 1), alternating delta = -4 (determined units ranked perfectly, the
block flatters the model) and +4 (ranked wrongly): the adversarial case of Theorem T4, the
one in which a certificate that ignores membership errors can fail. The flagged set D_hat differs from D by
  misses      (share fn of D not flagged),
  false flags (share fp of attainable negatives flagged),
  flagged positives (share eps of positives flagged: a Category-III rule error).
Target: the honest AUC on the TRUE partition, H = AUC(attainable positives incl. flagged
ones, true attainable negatives).
Certificates for every pair, from published reported AUCs and counts only:
  naive    rho_hat = |flagged negatives| / N (treats the flag as exact)
  robust   rho_bar = (|flagged negatives| + r_FN) / N with the true number of misses
           (T4 with a known error budget; sound by the theorem)
  audited  rho_bar from an audit of n_audit unflagged negatives: Clopper-Pearson (95%)
           upper bound on the miss rate times the number of unflagged negatives
           (T4, probabilistic: sound with probability >= 0.95)
Reported: per cell, the share of pairs certified and the false-certification rate (certified
pairs whose honest order differs from the reported one), per replicate and per pair.

Usage: python -I synthetic_membership.py --out results [--reps 200]
"""
import argparse
import itertools
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import beta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import decompose  # noqa: E402

MU = [0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.2, 1.3]
DELTA = [-4.0, 4.0, -4.0, 4.0, -4.0, 4.0, -4.0, 4.0]   # worst case: A_det ~ 1 vs ~ 0


def cp_upper(k, n, alpha=0.05):
    return 1.0 if k >= n else float(beta.ppf(1 - alpha, k + 1, n - k))


def one(rng, n, rho, fn, fp, eps, n_audit):
    y = rng.random(n) < 0.2
    neg = ~y
    det = neg & (rng.random(n) < rho)
    att_neg = neg & ~det
    miss = det & (rng.random(n) < fn)
    ff = att_neg & (rng.random(n) < fp)
    fpos = y & (rng.random(n) < eps)
    flag = (det & ~miss) | ff | fpos
    N = neg.sum()
    rep, hon = [], []
    for mu, de in zip(MU, DELTA):
        s = rng.normal(size=n)
        s[y] += mu
        s[det] += de
        rep.append(decompose.auc(s, y))
        A, _ = decompose.four_blocks(s, y, det)
        hon.append(A["aa"])
    fneg = (flag & neg).sum()
    rho_naive = fneg / N
    rho_robust = (fneg + miss.sum()) / N
    unflag = np.flatnonzero(neg & ~flag)
    pick = rng.choice(unflag, min(n_audit, len(unflag)), replace=False)
    u = cp_upper(int(det[pick].sum()), len(pick))
    rho_audit = min(1.0, (fneg + u * len(unflag)) / N)
    out = []
    for i, j in itertools.combinations(range(len(MU)), 2):
        dr, dh = rep[i] - rep[j], hon[i] - hon[j]
        wrong = np.sign(dr) != np.sign(dh)
        for name, r in (("naive", rho_naive), ("robust", rho_robust), ("audited", rho_audit)):
            c = abs(dr) > r
            out.append((name, c, c and wrong, wrong))
    return out, rho_audit >= det.sum() / N


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--n", type=int, default=2000)
    ap.add_argument("--n_audit", type=int, default=200)
    a = ap.parse_args()
    rng = np.random.default_rng(20261224)
    rows = []
    for rho in (0.1, 0.3, 0.5):
        for fn in (0.0, 0.1, 0.3):
            for fp in (0.0, 0.05, 0.2):
                for eps in (0.0, 0.01, 0.05):
                    acc = {k: [0, 0, 0] for k in ("naive", "robust", "audited")}
                    rep_bad = {k: 0 for k in acc}
                    cover = 0
                    for _ in range(a.reps):
                        res, cov = one(rng, a.n, rho, fn, fp, eps, a.n_audit)
                        cover += cov
                        bad = {k: False for k in acc}
                        for name, c, cw, w in res:
                            acc[name][0] += 1
                            acc[name][1] += c
                            acc[name][2] += cw
                            bad[name] |= cw
                        for k in acc:
                            rep_bad[k] += bad[k]
                    for k, (npairs, nc, ncw) in acc.items():
                        rows.append(dict(rho=rho, fn=fn, fp=fp, eps=eps, certificate=k,
                                         share_certified=nc / npairs,
                                         false_cert_per_pair=ncw / npairs,
                                         false_cert_given_cert=ncw / nc if nc else 0.0,
                                         replicates_with_false_cert=rep_bad[k] / a.reps,
                                         audit_bound_covers=cover / a.reps))
                    print(rho, fn, fp, eps, {k: round(v[2] / max(1, v[1]), 4) for k, v in acc.items()},
                          flush=True)
    T = pd.DataFrame(rows)
    os.makedirs(a.out, exist_ok=True)
    T.to_csv(os.path.join(a.out, "exp_K_synthetic_membership.csv"), index=False)
    S = T.groupby("certificate")[["share_certified", "false_cert_per_pair", "replicates_with_false_cert"]].agg(["mean", "max"])
    print(S.round(4).to_string())


if __name__ == "__main__":
    main()
