#!/usr/bin/env python3
"""Empirical checks of Theorems T7 (information ladder), T8 (reference gap) and the
reversal characterisation T9 on the four FluSight season panels.

T7  For one-vs-rest AUC of a category c, determined negatives are items where c is
    impossible. At a threshold t fixed in advance (main t = 0.01; 0.001 and 0.05 as
    sensitivity), let z = share of determined negatives scored below t and q = share
    of positives scored below t. Then A_det in [z(1-q), 1-(1-z)q] (sharp), giving
    A_att in [(A_rep - rho*u)/(1-rho), (A_rep - rho*l)/(1-rho)].
T8  For any reference r: S_rep - S_sup = BS_sup(f)(1/BS_sup(r) - 1/BS_rep(r))
    - (BS_rep(f) - BS_sup(f))/BS_rep(r), with |BS_rep(r) - BS_sup(r)| <= mean m_r(2+m_r).
T9  A pair reverses iff rho*Delta_det has the sign of Delta_rep and exceeds it in size.

Usage: python -I flusight_theory_checks.py --hub <hub> --cache <dir> --out results
"""
import argparse
import itertools
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flusight_analysis as fa  # noqa: E402
from flusight_seasons import REF, climatology, items_frame, panel, rule_check, season_of  # noqa: E402
from supportaudit import certify, decompose, scoring  # noqa: E402

THRESH = [0.01, 0.001, 0.05]   # first is the pre-specified main threshold


def ladder_rows(Dp, models, season):
    rows, pairs = [], []
    for c, cls in [(0, "large_decrease"), (1, "decrease")]:
        info = {}
        for m in models:
            d = Dp[Dp.model == m].sort_values("item")
            y = d.y.values == c
            det = d[f"i{c}"].values.astype(bool)
            s = d[f"p{c}"].values
            b = decompose.blend(s, y, det)
            for t in THRESH:
                z = np.mean(s[det & ~y] < t) if (det & ~y).any() else np.nan
                q = np.mean(s[y] < t) if y.any() else np.nan
                lo_d, hi_d = certify.ladder_det_interval(z, q)
                lo, hi = certify.ladder_att_interval(b["A_rep"], b["rho"], lo_d, hi_d)
                info[(m, t)] = (b, lo, hi)
                rows.append(dict(season=season, cls=cls, model=m, t=t, rho=b["rho"], A_rep=b["A_rep"],
                                 A_att=b["A_att"], A_det=b["A_det"], z=z, q=q, det_lo=lo_d, det_hi=hi_d,
                                 att_lo=lo, att_hi=hi, contains=lo - 1e-12 <= b["A_att"] <= hi + 1e-12))
        for i, j in itertools.combinations(models, 2):
            bi, bj = info[(i, THRESH[0])][0], info[(j, THRESH[0])][0]
            dr, da = bi["A_rep"] - bj["A_rep"], bi["A_att"] - bj["A_att"]
            row = dict(season=season, cls=cls, i=i, j=j, rho=bi["rho"], d_rep=dr, d_att=da,
                       d_det=bi["A_det"] - bj["A_det"], reordered=np.sign(dr) != np.sign(da),
                       L0=abs(dr) > bi["rho"])
            for t in THRESH:
                _, li, ui = info[(i, t)]
                _, lj, uj = info[(j, t)]
                row[f"L1_t{t}"] = bool(li > uj or lj > ui)
            pairs.append(row)
    return rows, pairs


def reference_gap_rows(Dp, models, clim, season):
    d = Dp.merge(clim, on=["location", "horizon", "season"], how="left")
    C = d[[f"c{k}" for k in range(5)]].values
    ok = ~np.isnan(C).any(1)
    d, C = d[ok].copy(), C[ok]
    O = np.eye(5)[d.y.values]
    I = d[[f"i{k}" for k in range(5)]].values.astype(bool)
    rc = scoring.support_scores(C, O, I)
    U = np.full_like(C, 0.2)
    ru = scoring.support_scores(U, O, I)
    refs = {"climatology": (rc["bs_rep"], rc["bs_sup"], rc["mass_imp"]),
            "uniform": (ru["bs_rep"], ru["bs_sup"], ru["mass_imp"])}
    rows = []
    for m in models:
        sel = (d.model == m).values
        for name, (rr, rs, mr) in refs.items():
            g = scoring.reference_gap(d.bs_rep.values[sel], d.bs_sup.values[sel], rr[sel], rs[sel], mr[sel])
            rows.append(dict(season=season, model=m, reference=name, items=int(sel.sum()), **g))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    loc, adm, orc = fa.load_reference(a.hub)
    _, rc = rule_check(loc, adm, orc)
    F = pd.read_parquet(os.path.join(a.cache, "flusight_forecasts.parquet"))
    key = ["reference_date", "location", "horizon", "output_type_id"]
    J = F.merge(rc[key + ["oracle_value", "det_ld", "det_both"]], on=key, how="inner")
    J["item"] = J.reference_date.astype(str) + "|" + J.location + "|" + J.horizon.astype(str)
    D = items_frame(J)
    D["season"] = season_of(D.reference_date)
    clim = climatology(rc)
    L, P, R = [], [], []
    for s in sorted(D.season.unique()):
        Ds = D[D.season == s]
        models, common = panel(Ds)
        Dp = Ds[Ds.model.isin(models) & Ds.item.isin(common)].copy()
        l, p = ladder_rows(Dp, models, s)
        L += l
        P += p
        R += reference_gap_rows(Dp, [m for m in models if m != REF], clim, s)
    L, P, R = pd.DataFrame(L), pd.DataFrame(P), pd.DataFrame(R)
    L.to_csv(os.path.join(a.out, "exp_G_ladder_models.csv"), index=False)
    P.to_csv(os.path.join(a.out, "exp_G_ladder_pairs.csv"), index=False)
    R.to_csv(os.path.join(a.out, "exp_G_reference_gap.csv"), index=False)
    print("ladder interval contains A_att:", L.contains.mean())
    cols = ["L0"] + [f"L1_t{t}" for t in THRESH]
    print(P.groupby("cls")[cols + ["reordered"]].sum())
    for c in cols:
        print(c, "certified & reordered:", int((P[c] & P.reordered).sum()))
    print(R.groupby("reference")[["gap", "deflation", "support_error", "defl_bound", "mean_mr", "residual"]]
          .describe().T.round(4).to_string())


if __name__ == "__main__":
    main()
