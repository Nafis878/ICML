#!/usr/bin/env python3
"""Experiment B: rebuild of the bounded-share grid under protocol/protocol.json.

Follows the protocol exactly for: target form, 3-period baseline and outcome
windows, U = 1, floors {0.02, 0.05, 0.10}, growth {1.10, 1.25, 1.50}, origin
grouping, group inclusion rule, block bootstrap over origins with B = 1000.

Deviations (logged in the output and the paper):
  D1  The protocol does not specify how learned scorers are trained. We use
      forward chaining by origin: a model predicting origin t is trained only on
      origins whose outcome window ended before t (no future information).
  D2  neg_cur_freq (exact negation of cur_freq; AUC = 1 - AUC(cur_freq)) is
      computed and reported, but excluded from headline counts.
  D3  Random forest, LightGBM and XGBoost are added (exploratory extension).

Usage: python grid_rebuild.py --protocol protocol/protocol.json --energy <owid-energy-data.csv>
                              --vacc <vaccinations.csv> --out results [--B 1000]
"""
import argparse
import itertools
import json
import os
import sys
import time
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import certify, decompose  # noqa: E402

HEURISTIC = ["cur_freq", "slope", "slope_minus_cur"]
LEARNED = ["logistic_regression", "gradient_boosting", "mlp", "random_forest", "lightgbm", "xgboost"]
PROTOCOL_SCORERS = ["cur_freq", "slope", "slope_minus_cur", "logistic_regression", "gradient_boosting", "mlp"]


# ---------------------------------------------------------------- data
def energy_series(path, sources):
    e = pd.read_csv(path)
    e = e[e.iso_code.notna() & ~e.iso_code.astype(str).str.startswith("OWID")]
    rows = []
    for s in sources:
        c = f"{s}_share_elec"
        d = e[["country", "year", c]].dropna().rename(columns={c: "f", "year": "period"})
        d["series"] = d.country + "|" + s
        d["f"] = d.f / 100.0
        rows.append(d[["series", "period", "f"]])
    return pd.concat(rows, ignore_index=True)


def vacc_series(path):
    v = pd.read_csv(path, parse_dates=["date"])
    v = v[v.iso_code.notna() & ~v.iso_code.astype(str).str.startswith("OWID")]
    v = v.dropna(subset=["people_fully_vaccinated_per_hundred"]).sort_values("date")
    v["period"] = v.date.dt.to_period("M")
    m = v.groupby(["location", "period"]).people_fully_vaccinated_per_hundred.last().reset_index()
    m["f"] = m.people_fully_vaccinated_per_hundred / 100.0
    m["series"] = m.location
    m["period"] = m.period.astype(int)  # consecutive integers per month
    return m[["series", "period", "f"]]


def windows(S, W=3, H=3):
    """(series, origin) rows with a complete baseline window ending at t and a complete
    outcome window after t, consecutive periods only."""
    out = []
    for s, d in S.sort_values("period").groupby("series"):
        p = d.period.values
        f = d.f.values
        idx = {pp: k for k, pp in enumerate(p)}
        for k, t in enumerate(p):
            need = [t - j for j in range(W - 1, -1, -1)] + [t + j for j in range(1, H + 1)]
            if not all(x in idx for x in need):
                continue
            vals = np.array([f[idx[x]] for x in need])
            out.append(dict(series=s, origin=t, f_tm2=vals[0], f_tm1=vals[1], f_t=vals[2],
                            base=vals[:W].mean(), outc=vals[W:].mean()))
    return pd.DataFrame(out)


# ---------------------------------------------------------------- models
def make_model(name):
    from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if name == "logistic_regression":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000))
    if name == "gradient_boosting":
        return GradientBoostingClassifier(random_state=0)
    if name == "mlp":
        return make_pipeline(StandardScaler(), MLPClassifier((32, 16), max_iter=500, random_state=0))
    if name == "random_forest":
        return RandomForestClassifier(300, min_samples_leaf=5, n_jobs=-1, random_state=0)
    if name == "lightgbm":
        import lightgbm as lgb
        return lgb.LGBMClassifier(n_estimators=200, learning_rate=0.05, verbose=-1, random_state=0)
    if name == "xgboost":
        import xgboost as xgb
        return xgb.XGBClassifier(n_estimators=200, learning_rate=0.05, max_depth=4,
                                 eval_metric="logloss", random_state=0, n_jobs=4)
    raise KeyError(name)


FEATS = ["f_tm2", "f_tm1", "f_t", "base", "slope"]


def forward_chain_scores(X, H=3, min_train_origins=5, refit_every=1):
    """Predict each origin from a model trained on origins whose outcome window
    ended strictly before it (origin + H < t)."""
    origins = np.sort(X.origin.unique())
    preds = {m: np.full(len(X), np.nan) for m in LEARNED}
    model_cache = {}
    for k, t in enumerate(origins):
        tr = X.origin + H < t
        te = (X.origin == t).values
        if X.loc[tr, "origin"].nunique() < min_train_origins:
            continue
        ytr = X.loc[tr, "y"].values
        if ytr.sum() < 5 or (1 - ytr).sum() < 5:
            continue
        for m in LEARNED:
            if k % refit_every == 0 or m not in model_cache:
                mdl = make_model(m)
                mdl.fit(X.loc[tr, FEATS].values, ytr)
                model_cache[m] = mdl
            preds[m][te] = model_cache[m].predict_proba(X.loc[te, FEATS].values)[:, 1]
    return preds


# ---------------------------------------------------------------- one setting
def evaluate_setting(Wd, floor, g, B, seed, refit_every):
    X = Wd[Wd.base >= floor].copy()
    X["slope"] = X.f_t - X.f_tm2
    X["y"] = (X.outc > g * X.base).astype(int)
    X["det"] = X.base >= 1.0 / g
    cex = int(X.loc[X.det, "y"].sum())
    preds = forward_chain_scores(X, refit_every=refit_every)
    for m, p in preds.items():
        X[m] = p
    X["cur_freq"] = X.f_t
    X["neg_cur_freq"] = -X.f_t
    X["slope_minus_cur"] = X.slope - X.f_t
    X = X.dropna(subset=LEARNED)
    # group inclusion: >= 1 positive and >= 1 attainable negative
    gstat = X.groupby("origin").apply(lambda d: (d.y.sum() > 0) and ((d.y == 0) & ~d.det).sum() > 0)
    X = X[X.origin.isin(gstat[gstat].index)]
    if X.y.sum() == 0 or X.det.sum() == 0 or len(X) < 50:
        return None
    scorers = HEURISTIC + ["neg_cur_freq"] + LEARNED
    res = {s: decompose.blend(X[s].values, X.y.values, X.det.values) for s in scorers}
    rho = res["cur_freq"]["rho"]
    head = [s for s in scorers if s != "neg_cur_freq"]

    # bootstrap over origins: top-1 and order changes, bias intervals
    origins = X.origin.unique()
    rng = np.random.default_rng(seed)
    gidx = {o: np.flatnonzero(X.origin.values == o) for o in origins}
    top1, order, bias = 0, 0, {s: [] for s in head}
    nb = 0
    for _ in range(B):
        pick = rng.choice(origins, len(origins))
        idx = np.concatenate([gidx[o] for o in pick])
        yb, db = X.y.values[idx], X.det.values[idx]
        if yb.sum() == 0 or ((yb == 0) & ~db).sum() == 0 or db.sum() == 0:
            continue
        rb = {s: decompose.blend(X[s].values[idx], yb, db) for s in head}
        rep = sorted(head, key=lambda s: -rb[s]["A_rep"])
        att = sorted(head, key=lambda s: -rb[s]["A_att"])
        top1 += rep[0] != att[0]
        order += rep != att
        for s in head:
            bias[s].append(rb[s]["A_rep"] - rb[s]["A_att"])
        nb += 1
    rows = []
    for s in scorers:
        r = res[s]
        bl = bias.get(s, [np.nan])
        rows.append(dict(floor=floor, growth=g, scorer=s, n=len(X), P=int(X.y.sum()),
                         m=int(X.det.sum()), rho=rho, counterexamples=cex,
                         n_origins=len(origins), A_rep=r["A_rep"], A_att=r["A_att"],
                         A_det=r["A_det"], bias=r["A_rep"] - r["A_att"],
                         bias_lo=np.nanpercentile(bl, 2.5), bias_hi=np.nanpercentile(bl, 97.5)))
    pairs = []
    for i, j in itertools.combinations(head, 2):
        dr = res[i]["A_rep"] - res[j]["A_rep"]
        da = res[i]["A_att"] - res[j]["A_att"]
        dd = res[i]["A_det"] - res[j]["A_det"]
        kind = ("learned-learned" if i in LEARNED and j in LEARNED else
                "heuristic-heuristic" if i in HEURISTIC and j in HEURISTIC else "mixed")
        in_protocol = i in PROTOCOL_SCORERS and j in PROTOCOL_SCORERS
        pairs.append(dict(floor=floor, growth=g, i=i, j=j, kind=kind, protocol_pair=in_protocol,
                          rho=rho, d_rep=dr, d_att=da, d_det=dd, certified=abs(dr) > rho,
                          reordered=np.sign(dr) != np.sign(da)))
    rep_scores = {s: res[s]["A_rep"] for s in head}
    summ = dict(floor=floor, growth=g, rho=rho, n=len(X), m=int(X.det.sum()), counterexamples=cex,
                leader_rep=max(head, key=lambda s: res[s]["A_rep"]),
                leader_att=max(head, key=lambda s: res[s]["A_att"]),
                possible_winners=";".join(certify.possible_winners(rep_scores, 1 - rho)),
                p_top1_change=top1 / max(nb, 1), p_order_change=order / max(nb, 1), n_boot=nb)
    return rows, pairs, summ


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", required=True)
    ap.add_argument("--energy", required=True)
    ap.add_argument("--vacc", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=int, default=None)
    ap.add_argument("--refit_every", type=int, default=1)
    a = ap.parse_args()
    prot = json.load(open(a.protocol))
    B = a.B or prot["inference"]["replicates"]
    floors = prot["sweep"]["frequency_floor"]
    growth = prot["sweep"]["growth_factor"]
    srcs = prot["domains"][0]["sources_used"]
    domains = {"electricity generation share": windows(energy_series(a.energy, srcs)),
               "vaccination coverage share": windows(vacc_series(a.vacc))}
    allrows, allpairs, allsumm = [], [], []
    for dname, Wd in domains.items():
        print(f"{dname}: {len(Wd):,} complete windows, {Wd.series.nunique()} series, "
              f"{Wd.origin.nunique()} origins", flush=True)
        for floor, g in itertools.product(floors, growth):
            t0 = time.time()
            r = evaluate_setting(Wd, floor, g, B, seed=int(1000 * floor + 100 * g), refit_every=a.refit_every)
            if r is None:
                print(f"  floor {floor} g {g}: not evaluable", flush=True)
                allsumm.append(dict(domain=dname, floor=floor, growth=g, evaluable=False))
                continue
            rows, pairs, summ = r
            for x in rows:
                x["domain"] = dname
            for x in pairs:
                x["domain"] = dname
            summ.update(domain=dname, evaluable=True)
            allrows += rows
            allpairs += pairs
            allsumm.append(summ)
            print(f"  floor {floor} g {g}: rho {summ['rho']:.3f} m {summ['m']} cex {summ['counterexamples']} "
                  f"leader {summ['leader_rep']}->{summ['leader_att']} p_top1 {summ['p_top1_change']:.3f} "
                  f"({time.time() - t0:.0f}s)", flush=True)
    pd.DataFrame(allrows).to_csv(f"{a.out}/exp_B_grid_scorers.csv", index=False)
    pd.DataFrame(allpairs).to_csv(f"{a.out}/exp_B_grid_pairs.csv", index=False)
    pd.DataFrame(allsumm).to_csv(f"{a.out}/exp_B_grid_settings.csv", index=False)
    P = pd.DataFrame(allpairs)
    if len(P):
        for nm, sub in [("all scorers", P), ("protocol scorers", P[P.protocol_pair])]:
            print(f"{nm}: pairs {len(sub)}, certified {int(sub.certified.sum())}, reordered "
                  f"{int(sub.reordered.sum())}, certified&reordered {int((sub.certified & sub.reordered).sum())}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
