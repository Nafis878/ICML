#!/usr/bin/env python3
"""Summarise the rebuilt grid and check whether rule counterexamples entered the
evaluated set (they are dropped only if their origin had no trained model or failed
the protocol's group-inclusion rule; this script recomputes both conditions without
fitting any model).

Usage: python grid_summary.py --results results --energy <csv> --vacc <csv>
"""
import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grid_rebuild import energy_series, vacc_series, windows  # noqa: E402

SOURCES = ["coal", "gas", "hydro", "nuclear", "oil", "solar", "wind", "biofuel"]


def evaluated_origins(X, H=3, min_train_origins=5):
    ok = []
    for t in sorted(X.origin.unique()):
        tr = X.origin + H < t
        if X.loc[tr, "origin"].nunique() < min_train_origins:
            continue
        ytr = X.loc[tr, "y"]
        if ytr.sum() < 5 or (1 - ytr).sum() < 5:
            continue
        d = X[X.origin == t]
        if d.y.sum() > 0 and ((d.y == 0) & ~d.det).sum() > 0:
            ok.append(t)
    return set(ok)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--energy", required=True)
    ap.add_argument("--vacc", required=True)
    a = ap.parse_args()
    S = pd.read_csv(f"{a.results}/exp_B_grid_settings.csv")
    P = pd.read_csv(f"{a.results}/exp_B_grid_pairs.csv")
    C = pd.read_csv(f"{a.results}/exp_B_grid_scorers.csv")
    W = {"electricity generation share": windows(energy_series(a.energy, SOURCES)),
         "vaccination coverage share": windows(vacc_series(a.vacc))}
    rows = []
    for _, s in S[S.evaluable].iterrows():
        X = W[s.domain]
        X = X[X.base >= s.floor].copy()
        X["y"] = (X.outc > s.growth * X.base).astype(int)
        X["det"] = X.base >= 1 / s.growth
        cex = X[X.det & (X.y == 1)]
        ev = evaluated_origins(X)
        rows.append(dict(domain=s.domain, floor=s.floor, growth=s.growth,
                         counterexamples=len(cex),
                         counterexamples_evaluated=int(cex.origin.isin(ev).sum())))
    K = pd.DataFrame(rows)
    K.to_csv(f"{a.results}/exp_B_counterexample_check.csv", index=False)
    print(K.to_string(index=False))
    print("\nsettings:", S.groupby("domain").evaluable.agg(["size", "sum"]).to_string())
    ev = S[S.evaluable]
    print("\nrho range by domain:", ev.groupby("domain").rho.agg(["min", "max"]).round(4).to_string())
    print("\ntop-1 change probability:", ev.groupby("domain").p_top1_change.agg(["min", "max"]).round(3).to_string())
    print("leaders (rep -> att):", ev.groupby(["domain", "leader_rep", "leader_att"]).size().to_string())
    print("possible-winner set sizes:", ev.possible_winners.str.split(";").str.len().value_counts().to_dict())
    for nm, sub in [("all scorers", P), ("protocol scorers only", P[P.protocol_pair])]:
        print(f"\n{nm}: pairs {len(sub)}, certified {int(sub.certified.sum())}, reordered "
              f"{int(sub.reordered.sum())}, certified&reordered {int((sub.certified & sub.reordered).sum())}")
        print(sub.groupby("domain").agg(pairs=("i", "size"), cert=("certified", "sum"), reord=("reordered", "sum")).to_string())
        print(sub[sub.reordered].groupby("kind").size().to_string())
    c = C[C.scorer != "neg_cur_freq"]
    c = c.assign(sig=(c.bias_lo > 0) | (c.bias_hi < 0))
    print("\nbias by scorer (mean over settings):")
    print(c.groupby(["domain", "scorer"]).agg(bias=("bias", "mean"), A_det=("A_det", "mean"),
                                             sig=("sig", "sum"), n=("bias", "size")).round(4).to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
