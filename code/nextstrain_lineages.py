#!/usr/bin/env python3
"""Exploratory: a Maher-style growth label on public Nextstrain SARS-CoV-2 lineage counts.

The original artifact's Maher pipeline (E8) has no surviving generating code and the
exact conjunctive label of Maher et al. (2022) cannot be reconstructed from the paper,
so this is a NEW, fully specified experiment, not a reproduction of E8. Specification
(fixed before any outcome was computed, 2026-12-22):

  data      Nextstrain forecasts-ncov open pango_lineages/global.tsv.gz (134 countries)
  unit      (lineage, origin month t), lineage observed globally in months t-3..t-1
  f0        global share of the lineage over months t-3..t-1
  f1        global share over months t..t+2 (outcome window)
  label     y = 1  iff  f1 >= 10 * f0  and  f1 >= 0.01
  rule      f0 > 0.1  =>  y = 0  (a share cannot exceed 1); exact, checked anyway
  origins   2020-04 .. last month with a complete outcome window
  scorers   learned (LR, GB, RF, LightGBM, XGBoost, MLP; forward-chained over origins,
            training only on origins whose outcome window closed before t) and four
            heuristics: global share, countries present, max country share,
            recent growth (share in t-1 over share in t-3..t-1)
  split     all origins; and origins >= 2024-01 (out-of-time block, reported separately)
  bootstrap origin clusters, B = 1000

Usage: python -I nextstrain_lineages.py --counts pango_global.tsv.gz --out results
"""
import argparse
import itertools
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from grid_rebuild import make_model  # noqa: E402
from supportaudit import certify, decompose  # noqa: E402

LEARNED = ["logistic_regression", "gradient_boosting", "random_forest", "lightgbm", "xgboost", "mlp"]
HEUR = ["global_share", "countries_present", "max_country_share", "recent_growth"]
FEATS = ["f0", "fprev", "lgrowth", "ncountries", "maxc", "recent", "age"]


def build(path):
    d = pd.read_csv(path, sep="\t", parse_dates=["date"])
    d["month"] = d.date.dt.year * 12 + d.date.dt.month - 1
    last_full = (d.date.max() - pd.Timedelta(days=27))
    last_month = last_full.year * 12 + last_full.month - 1  # data must cover the month
    G = d.groupby(["month", "clade"]).sequences.sum().unstack(fill_value=0)
    G = G.reindex(range(G.index.min(), G.index.max() + 1), fill_value=0)
    tot = G.sum(axis=1)
    C = d.groupby(["month", "location", "clade"]).sequences.sum()
    Ctot = d.groupby(["month", "location"]).sequences.sum()
    first_seen = G.gt(0).idxmax()
    rows = []
    t0 = 2020 * 12 + 3
    for t in range(t0, last_month - 1):
        if t + 2 > last_month:
            break
        b = list(range(t - 3, t))
        o = list(range(t, t + 3))
        pv = list(range(t - 6, t - 3))
        nb, no = tot.reindex(b).sum(), tot.reindex(o).sum()
        if nb == 0 or no == 0:
            continue
        cb = G.reindex(b).sum()
        present = cb[cb > 0].index
        f0 = cb[present] / nb
        f1 = G.reindex(o).sum()[present] / no
        npv = tot.reindex(pv).sum()
        fprev = (G.reindex(pv).sum()[present] / npv) if npv > 0 else f0 * 0
        last = G.loc[t - 1, present] / max(tot.loc[t - 1], 1)
        cc = C[C.index.get_level_values(0).isin(b)].groupby(level=[1, 2]).sum()
        ct = Ctot[Ctot.index.get_level_values(0).isin(b)].groupby(level=1).sum()
        share = (cc / ct.reindex(cc.index.get_level_values(0)).values).rename("s").reset_index()
        share = share[share.clade.isin(present)]
        maxc = share.groupby("clade").s.max().reindex(present).fillna(0)
        ncty = share[share.s > 0].groupby("clade").size().reindex(present).fillna(0)
        rows.append(pd.DataFrame(dict(
            clade=present, origin=t, f0=f0.values, f1=f1.values, fprev=fprev.values,
            lgrowth=np.log((f0.values + 1e-6) / (fprev.values + 1e-6)),
            ncountries=ncty.values, maxc=maxc.values, recent=(last.values / f0.values),
            age=(t - first_seen[present]).values)))
    X = pd.concat(rows, ignore_index=True)
    X["y"] = ((X.f1 >= 10 * X.f0) & (X.f1 >= 0.01)).astype(int)
    X["det"] = X.f0 > 0.1
    return X


def forward_chain(X, refit_every=3):
    origins = np.sort(X.origin.unique())
    P = {m: np.full(len(X), np.nan) for m in LEARNED}
    cache, k_fit = {}, 0
    for t in origins:
        tr = (X.origin + 3 <= t).values
        te = (X.origin == t).values
        if X.origin[tr].nunique() < 6 or X.y[tr].sum() < 10:
            continue
        if k_fit % refit_every == 0 or not cache:
            for m in LEARNED:
                mdl = make_model(m)
                mdl.fit(X.loc[tr, FEATS].values, X.y.values[tr])
                cache[m] = mdl
        k_fit += 1
        for m in LEARNED:
            P[m][te] = cache[m].predict_proba(X.loc[te, FEATS].values)[:, 1]
    return P


def evaluate(X, label, B, seed=0):
    scorers = HEUR + LEARNED
    res = {s: decompose.blend(X[s].values, X.y.values, X.det.values) for s in scorers}
    rho = res[scorers[0]]["rho"]
    origins = X.origin.unique()
    gidx = {o: np.flatnonzero(X.origin.values == o) for o in origins}
    rng = np.random.default_rng(seed)
    draws = []
    for _ in range(B):
        idx = np.concatenate([gidx[o] for o in rng.choice(origins, len(origins))])
        yb, db = X.y.values[idx], X.det.values[idx]
        if yb.sum() == 0 or db.sum() == 0 or ((yb == 0) & ~db).sum() == 0:
            continue
        draws.append({s: decompose.blend(X[s].values[idx], yb, db) for s in scorers})
    rows = [dict(split=label, scorer=s, n=len(X), P=int(X.y.sum()), m=int(X.det.sum()), rho=rho,
                 A_rep=r["A_rep"], A_att=r["A_att"], A_det=r["A_det"], bias=r["A_rep"] - r["A_att"],
                 bias_lo=np.percentile([d[s]["A_rep"] - d[s]["A_att"] for d in draws], 2.5),
                 bias_hi=np.percentile([d[s]["A_rep"] - d[s]["A_att"] for d in draws], 97.5))
            for s, r in res.items()]
    pairs = []
    for i, j in itertools.combinations(scorers, 2):
        dr = res[i]["A_rep"] - res[j]["A_rep"]
        da = res[i]["A_att"] - res[j]["A_att"]
        bd = np.array([d[i]["A_rep"] - d[j]["A_rep"] for d in draws])
        lo, hi = np.percentile(bd, [2.5, 97.5])
        pairs.append(dict(split=label, i=i, j=j, rho=rho, d_rep=dr, d_att=da,
                          certified=abs(dr) > rho, reordered=np.sign(dr) != np.sign(da),
                          rep_lo=lo, rep_hi=hi, separated_rep=(lo > 0) or (hi < 0),
                          pop_certified=certify.ci_certificate(lo, hi, rho, 1.0)))
    rep = {s: res[s]["A_rep"] for s in scorers}
    summ = dict(split=label, n=len(X), P=int(X.y.sum()), m=int(X.det.sum()), rho=rho,
                counterexamples=int(X.y[X.det].sum()), n_origins=len(origins),
                leader_rep=max(rep, key=rep.get),
                leader_att=max(scorers, key=lambda s: res[s]["A_att"]),
                possible_winners=";".join(certify.possible_winners(rep, 1 - rho)),
                top3_certified=certify.topk_certified(rep, 1 - rho, 3), n_boot=len(draws))
    return rows, pairs, summ


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--counts", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=int, default=1000)
    a = ap.parse_args()
    X = build(a.counts)
    print("examples", len(X), "positives", X.y.sum(), "determined", X.det.sum(),
          "cex", int(X.y[X.det].sum()), "origins", X.origin.nunique(), flush=True)
    P = forward_chain(X)
    for m, p in P.items():
        X[m] = p
    X["global_share"] = X.f0
    X["countries_present"] = X.ncountries
    X["max_country_share"] = X.maxc
    X["recent_growth"] = X.recent
    X = X.dropna(subset=LEARNED)
    out_rows, out_pairs, out_summ = [], [], []
    t_split = 2024 * 12
    for label, Xs in [("all", X), ("2024+", X[X.origin >= t_split])]:
        if Xs.det.sum() == 0 or Xs.y.sum() == 0:
            out_summ.append(dict(split=label, n=len(Xs), note="no determined or no positive"))
            continue
        r, p, s = evaluate(Xs.reset_index(drop=True), label, a.B)
        out_rows += r
        out_pairs += p
        out_summ.append(s)
        print(pd.DataFrame(r)[["scorer", "A_rep", "A_att", "A_det", "bias"]].round(4).to_string())
        print(s, flush=True)
    pd.DataFrame(out_rows).to_csv(os.path.join(a.out, "exp_F_nextstrain_scorers.csv"), index=False)
    pd.DataFrame(out_pairs).to_csv(os.path.join(a.out, "exp_F_nextstrain_pairs.csv"), index=False)
    pd.DataFrame(out_summ).to_csv(os.path.join(a.out, "exp_F_nextstrain_summary.csv"), index=False)


if __name__ == "__main__":
    main()
