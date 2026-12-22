#!/usr/bin/env python3
"""
Seeded numerical checks of the exact identities (replaces numbers in the original
manuscript that had no script in the artifact).

  1. Blend identity for four pairwise kernels (concordance, logistic surrogate,
     clipped margin, squared gap) over 400 random configurations.
  2. Additive metrics (Brier, log loss) decompose with phi, not rho.
  3. AUPRC: best convex weight and residual (no fixed weight reproduces it).
  4. Four-block identity with determined positives, 1,500 configurations.
  5. Grouped AUC: the two one-at-a-time attributions of the weight channel and
     the Shapley value, 400 random grouped configurations; efficiency residual.
  6. Tightness of the published-score certificate: for |d_rep| <= rho a reversing
     d_det exists; random search confirms no reversal when |d_rep| > rho.

Usage: python synthetic_identities.py OUT_DIR
"""
import os
import sys

import numpy as np
import pandas as pd

rng = np.random.default_rng(20261221)


def pairwise_mean(sp, sn, psi):
    return psi(sp[:, None], sn[None, :]).mean()


KERNELS = {
    "concordance": lambda a, b: (a > b) + 0.5 * (a == b),
    "logistic": lambda a, b: 1 / (1 + np.exp(-(a - b) / 0.3)),
    "clipped_margin": lambda a, b: np.clip(0.5 + (a - b), 0, 1),
    "squared_gap": lambda a, b: np.minimum((a - b) ** 2, 1.0),
}


def auc(sp, sn):
    return pairwise_mean(sp, sn, KERNELS["concordance"])


def auprc(y, s):
    o = np.argsort(-s, kind="stable")
    y = y[o]
    tp = np.cumsum(y)
    prec = tp / np.arange(1, len(y) + 1)
    return (prec * y).sum() / y.sum()


def config():
    P = rng.integers(20, 200)
    q = rng.integers(50, 600)
    m = rng.integers(5, 400)
    sp = rng.normal(rng.uniform(0.2, 1.5), 1, P)
    sa = rng.normal(0, 1, q)
    sd = rng.normal(rng.uniform(-2, 2), 1, m)
    return sp, sa, sd


def main(out):
    os.makedirs(out, exist_ok=True)
    rows = {}

    # 1. blend identity, four kernels
    for name, psi in KERNELS.items():
        res = []
        for _ in range(400):
            sp, sa, sd = config()
            rho = len(sd) / (len(sa) + len(sd))
            rep = pairwise_mean(sp, np.r_[sa, sd], psi)
            att = pairwise_mean(sp, sa, psi)
            det = pairwise_mean(sp, sd, psi)
            res.append(abs(rep - ((1 - rho) * att + rho * det)))
        rows[f"blend_maxresid_{name}"] = max(res)

    # 2. additive metrics with phi vs rho; 3. AUPRC
    sp, sa, sd = config()
    p = lambda s: 1 / (1 + np.exp(-s))
    y = np.r_[np.ones(len(sp)), np.zeros(len(sa)), np.zeros(len(sd))]
    s = np.r_[sp, sa, sd]
    det = np.r_[np.zeros(len(sp) + len(sa), bool), np.ones(len(sd), bool)]
    n, m = len(y), det.sum()
    phi, rho = m / n, m / (len(sa) + m)
    bri = (p(s) - y) ** 2
    ll = -(y * np.log(p(s)) + (1 - y) * np.log(1 - p(s)))
    for nm, l in [("brier", bri), ("logloss", ll)]:
        rep, att, dt = l.mean(), l[~det].mean(), l[det].mean()
        rows[f"{nm}_resid_phi"] = abs(rep - ((1 - phi) * att + phi * dt))
        rows[f"{nm}_resid_rho"] = abs(rep - ((1 - rho) * att + rho * dt))
    rows["phi"], rows["rho"] = phi, rho
    a_rep, a_att = auprc(y, s), auprc(y[~det], s[~det])
    a_det = auprc(y[(y == 1) | det], s[(y == 1) | det])
    lam = (a_rep - a_att) / (a_det - a_att)
    rows["auprc_implied_weight"] = lam
    rows["auprc_resid_at_rho"] = abs(a_rep - ((1 - rho) * a_att + rho * a_det))

    # 4. four-block identity
    res = []
    for _ in range(1500):
        sp, sa, sd = config()
        k = rng.integers(1, len(sp))
        spa, spd = sp[:k], sp[k:]
        pi = len(spd) / len(sp)
        r = len(sd) / (len(sa) + len(sd))
        rep = auc(sp, np.r_[sa, sd])
        g = ((1 - pi) * (1 - r) * auc(spa, sa) + (1 - pi) * r * auc(spa, sd)
             + pi * (1 - r) * auc(spd, sa) + pi * r * auc(spd, sd))
        res.append(abs(rep - g))
    rows["fourblock_maxresid"] = max(res)

    # 5. grouped AUC: attribution order-dependence and Shapley efficiency
    diffs, eff = [], []
    for _ in range(400):
        T = rng.integers(3, 12)
        Pt = rng.integers(2, 40, T)
        qt = rng.integers(2, 80, T)
        mt = rng.integers(0, 120, T)
        Aatt = rng.uniform(0.4, 0.95, T)
        Adet = rng.uniform(0.0, 1.0, T)
        kap = mt / qt
        Arep = (Aatt + kap * Adet) / (1 + kap)
        w, wr = Pt * qt, Pt * (qt + mt)
        S = lambda A, W: (W * A).sum() / W.sum()
        S_att, S_rep = S(Aatt, w), S(Arep, wr)
        v_S = S(Arep, w) - S_att        # reported scores, honest weights
        v_W = S(Aatt, wr) - S_att       # honest scores, reported weights
        v_SW = S_rep - S_att
        # weight channel under the two orderings
        w_first, w_second = v_W, v_SW - v_S
        diffs.append(abs(w_first - w_second))
        phiS = 0.5 * v_S + 0.5 * (v_SW - v_W)
        phiW = 0.5 * v_W + 0.5 * (v_SW - v_S)
        eff.append(abs(phiS + phiW - v_SW))
    rows["grouped_order_dependence_max"] = max(diffs)
    rows["grouped_order_dependence_median"] = float(np.median(diffs))
    rows["shapley_efficiency_maxresid"] = max(eff)

    # 6. published-score certificate: random search for violations
    viol = n_uncert = witness = 0
    for _ in range(200000):
        r = rng.uniform(0.001, 0.9)
        d_att = rng.uniform(-1, 1)
        d_det = rng.uniform(-1, 1)
        d_rep = (1 - r) * d_att + r * d_det
        if abs(d_rep) > r and np.sign(d_rep) != np.sign(d_att):
            viol += 1
        if 0 < abs(d_rep) <= r:
            n_uncert += 1
            # the extreme determined gap d_det = sign(d_rep) gives an honest
            # margin of the opposite sign (or zero): the bound cannot be improved
            da = (d_rep - r * np.sign(d_rep)) / (1 - r)
            witness += (np.sign(da) != np.sign(d_rep)) or da == 0
    rows["certificate_violations_in_200k"] = viol
    rows["uncertified_draws"] = n_uncert
    rows["tightness_witness_share"] = witness / n_uncert

    out_df = pd.Series(rows, name="value")
    out_df.to_csv(os.path.join(out, "exp_synthetic_identities.csv"))
    print(out_df.to_string())


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
