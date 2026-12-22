#!/usr/bin/env python3
"""Second hub: FluSight Network (FSN) ILI component models, seasonal peak intensity.

Specification (fixed 2026-12-22, before any outcome was computed):
  forecasts  FSN component-model bins for "Season peak percentage" (bins 0.0..13.0, K=131)
  item       (model, season, region, forecast epiweek w); balanced panel of models per season
  vintage    wILI as published in ILINet issue w (Delphi epidata); if issue w is missing,
             the latest issue before w. M_w = max over the season's epiweeks >= 40 up to w,
             rounded to one decimal as FSN does.
             --final: anonymous Delphi access was rate-limited to about one request per
             20 minutes (2026-12-22), so the main run uses FINAL weekly values recovered
             from the FSN truth file instead (week 40 unavailable; a smaller M is the safe
             direction). The determined set is then an evaluation-time set: it uses
             revisions made after w. fsn_backfill_check.py measures how often the
             as-published maximum differs on the region-seasons whose vintages were obtained.
  feasible   peak bins with start >= bin(M_w): the season peak cannot be below a value
             already observed. Backfill can revise M_w down, so the rule is nearly
             determined; epsilon is measured against the truth file, not assumed.
  scores     log score on the valid bin(s) (FSN multivals, sum over valid bins), clipped
             at -10, and its support-aware version (renormalised on feasible bins).
  skill      information gain over uniform: S = log p_y + log K  vs  S_sup = log q_y + log k;
             S - S_sup = mean log(K/k) [reference deflation, >= 0] + mean log s [support error].
  events     E_tau = {peak >= tau}, tau in {2,3,4,5,6}; score p_tau = mass on bins >= tau;
             determined units: bin(M_w) >= tau (event already certain). AUC is computed for
             the complement "peak < tau" with score 1 - p_tau so determined units are
             negatives; any backfill counterexample is kept and handled by the four-block
             identity (honest share = attainable-pair weight).
  ladder     L1 threshold t = 0.01 on the complement score (t = 0.001, 0.05 sensitivity).
  bootstrap  forecast-week blocks within season, B = 500, for reordered pairs.

Usage: python -I fsn_analysis.py --data <fsn data dir> --out results
"""
import argparse
import itertools
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import certify, decompose  # noqa: E402

TARGET = "Season peak percentage"
TAUS = [2.0, 3.0, 4.0, 5.0, 6.0]
THRESH = [0.01, 0.001, 0.05]
REG = {"US National": "nat", **{f"HHS Region {k}": f"hhs{k}" for k in range(1, 11)}}
BINS = np.round(np.arange(0, 13.05, 0.1), 1)


def season_of(year, ew):
    s = np.where(ew >= 40, year, year - 1)
    return pd.Series([f"{a}/{a + 1}" for a in s])


def load(data):
    F = pd.read_parquet(os.path.join(data, "fsn_forecasts.parquet"))
    F = F[F.Target == TARGET].copy()
    F["bin"] = np.round(pd.to_numeric(F.Bin_start_incl, errors="coerce"), 1)
    F = F.dropna(subset=["bin"])
    F["season"] = season_of(F.year.values, F.ew.values).values
    F["epiweek"] = F.year * 100 + F.ew
    T_all = pd.read_csv(os.path.join(data, "target-multivals.csv"))
    T = T_all[T_all.Target == TARGET].copy()
    T["bin"] = np.round(pd.to_numeric(T["Valid Bin_start_incl"], errors="coerce"), 1)
    T = T.dropna(subset=["bin"]).groupby(["Season", "Location"]).bin.apply(lambda x: tuple(sorted(set(x))))
    if FINAL:
        V = final_series(T_all)
    else:
        V = pd.read_parquet(os.path.join(data, "ilinet_vintages.parquet"))
    return F, T, V


FINAL = False


def final_series(T_all):
    """Final weekly wILI (one decimal) from the FSN truth file: the '1 wk ahead' valid bin
    at calendar week c is the value of the following week."""
    t = T_all[T_all.Target == "1 wk ahead"].copy()
    rows = []
    for (s, loc), g in t.groupby(["Season", "Location"]):
        g = g.sort_values("Model Week")
        ep = (g.Year * 100 + g["Calendar Week"]).values
        val = pd.to_numeric(g["Valid Bin_start_incl"], errors="coerce").values
        for k in range(len(g) - 1):
            rows.append(dict(region=REG[loc], epiweek=int(ep[k + 1]), issue=999999, wili=float(val[k])))
    return pd.DataFrame(rows)


def observed_max(V, region, season, w):
    """Running max of wILI as published at issue w (latest issue <= w), season weeks >= 40."""
    s0 = int(season[:4])
    v = V[(V.region == region) & (V.epiweek >= s0 * 100 + 40) & (V.epiweek <= w)]
    if v.empty:
        return np.nan
    if (v.issue != 999999).any():                 # as-published: the latest issue <= w
        v = v[v.issue <= w]
        if v.empty:
            return np.nan
        v = v[v.issue == v.issue.max()]
    return float(np.round(v.wili.max(), 1))


def build_items(F, T, V):
    keys = F[["season", "Location", "epiweek"]].drop_duplicates()
    mx = {}
    for s, loc, w in keys.itertuples(index=False):
        mx[(s, loc, w)] = observed_max(V, REG[loc], s, w)
    F = F.assign(M=[mx[k] for k in zip(F.season, F.Location, F.epiweek)])
    F = F.dropna(subset=["M"])
    piv = F.pivot_table(index=["model", "season", "Location", "epiweek", "M"], columns="bin",
                        values="Value", aggfunc="sum").reindex(columns=BINS, fill_value=0.0).fillna(0.0)
    P = piv.values
    P = P / np.where(P.sum(1, keepdims=True) > 0, P.sum(1, keepdims=True), 1)
    meta = piv.index.to_frame(index=False)
    truth = [T.get((s, loc)) for s, loc in zip(meta.season, meta.Location)]
    ok = np.array([t is not None for t in truth])
    P, meta = P[ok], meta[ok].reset_index(drop=True)
    truth = [t for t in truth if t is not None]
    Mbin = np.floor(meta.M.values * 10 + 1e-9) / 10
    feas = BINS[None, :] >= Mbin[:, None] - 1e-9
    valid = np.zeros_like(P, dtype=bool)
    for r, t in enumerate(truth):
        valid[r, np.isin(BINS, t)] = True
    peak = np.array([max(t) for t in truth])
    pv = (P * valid).sum(1)
    s = (P * feas).sum(1)
    qv = (P * valid * feas).sum(1) / np.where(s > 0, s, 1)
    meta = meta.assign(
        peak=peak, Mbin=Mbin, k=feas.sum(1), mass_imp=1 - s,
        truth_feasible=(valid & feas).any(1),
        log_rep=np.maximum(np.log(np.clip(pv, 1e-300, 1)), -10),
        log_sup=np.maximum(np.log(np.clip(qv, 1e-300, 1)), -10))
    for tau in TAUS:
        meta[f"p{tau}"] = (P * (BINS[None, :] >= tau - 1e-9)).sum(1)
    meta["item"] = meta.season + "|" + meta.Location + "|" + meta.epiweek.astype(str)
    return meta


def panel(D):
    models = sorted(D.model.unique())
    common = set.intersection(*[set(D.loc[D.model == m, "item"]) for m in models])
    while len(common) < 300 and len(models) > 4:
        cnt = D[D.item.isin(set(D.item))].groupby("model").item.nunique()
        models = [m for m in models if m != cnt[models].idxmin()]
        common = set.intersection(*[set(D.loc[D.model == m, "item"]) for m in models])
    return models, common


def auc_blocks(score, y, det):
    A, w = decompose.four_blocks(score, y, det)
    rep = sum(w[k] * A[k] for k in A if not np.isnan(A[k]))
    w_att = w.get("aa", 0.0)
    return dict(A_rep=rep, A_att=A["aa"], w_att=w_att, rho=1 - w_att,
                A_detneg=A.get("ad", np.nan))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=int, default=500)
    ap.add_argument("--final", action="store_true",
                    help="observed maximum from FINAL ILINet values (evaluation-time determined set)")
    a = ap.parse_args()
    global FINAL
    FINAL = a.final
    F, T, V = load(a.data)
    D = build_items(F, T, V)
    print("items", len(D), "models", D.model.nunique(), "seasons", sorted(D.season.unique()), flush=True)
    rng = np.random.default_rng(20261222)
    rule, skill, models_out, pairs = [], [], [], []
    for s in sorted(D.season.unique()):
        Ds = D[D.season == s]
        models, common = panel(Ds)
        Dp = Ds[Ds.model.isin(models) & Ds.item.isin(common)].sort_values(["model", "item"])
        base = Dp[Dp.model == models[0]]
        n_items = len(base)
        rule.append(dict(season=s, models=len(models), items=n_items,
                         eps_truth_infeasible=1 - base.truth_feasible.mean()))
        # skill decomposition by month of season
        for m in models:
            d = Dp[Dp.model == m]
            ph = np.where(d.epiweek % 100 >= 40, (d.epiweek % 100 - 40) // 5, (d.epiweek % 100 + 12) // 5)
            for h, g in d.groupby(ph):
                S = (g.log_rep + np.log(len(BINS))).mean()
                Ss = (g.log_sup + np.log(g.k)).mean()
                skill.append(dict(season=s, model=m, phase=int(h), items=len(g), S_rep=S, S_sup=Ss, gap=S - Ss,
                                  deflation=np.log(len(BINS) / g.k).mean(),
                                  support_error=(g.log_rep - g.log_sup).mean(),
                                  mass_imp=g.mass_imp.mean()))
        # events: certificate, ladder, reorders
        weeks = base.epiweek.values
        uw = np.unique(weeks)
        mem = [np.flatnonzero(weeks == w_) for w_ in uw]
        draws = [np.concatenate([mem[k] for k in rng.integers(0, len(uw), len(uw))]) for _ in range(a.B)]
        for tau in TAUS:
            y = (base.peak.values < tau - 1e-9)          # complement event: peak stays below tau
            det = base.Mbin.values >= tau - 1e-9          # already reached: complement impossible
            cex = int((det & y).sum())
            if y.sum() == 0 or (~y & ~det).sum() == 0 or det.sum() == 0:
                continue
            sc = {m: 1 - Dp[Dp.model == m][f"p{tau}"].values for m in models}
            res = {m: auc_blocks(sc[m], y, det) for m in models}
            info = {}
            for m in models:
                r = res[m]
                row = dict(season=s, tau=tau, model=m, cex=cex, n=n_items, n_det=int(det.sum()), **r)
                for t in THRESH:
                    z = np.mean(sc[m][det & ~y] < t)
                    q = np.mean(sc[m][y] < t)
                    lo_d, hi_d = certify.ladder_det_interval(z, q)
                    lo, hi = certify.ladder_att_interval(r["A_rep"], r["rho"], lo_d, hi_d) if cex == 0 else (np.nan, np.nan)
                    info[(m, t)] = (lo, hi)
                    row[f"z_{t}"], row[f"q_{t}"] = z, q
                models_out.append(row)
            for i, j in itertools.combinations(models, 2):
                ri, rj = res[i], res[j]
                dr, da = ri["A_rep"] - rj["A_rep"], ri["A_att"] - rj["A_att"]
                li, ui = certify.interval(ri["A_rep"], ri["w_att"])
                lj, uj = certify.interval(rj["A_rep"], rj["w_att"])
                row = dict(season=s, tau=tau, i=i, j=j, rho=ri["rho"], cex=cex, d_rep=dr, d_att=da,
                           certified=bool(li > uj or lj > ui), reordered=bool(np.sign(dr) != np.sign(da)))
                for t in THRESH:
                    (a1, b1), (a2, b2) = info[(i, t)], info[(j, t)]
                    row[f"L1_t{t}"] = bool(a1 > b2 or a2 > b1) if cex == 0 else np.nan
                if row["reordered"]:
                    si, sj = sc[i], sc[j]
                    pr = np.mean([auc_blocks(si[d], y[d], det[d])["A_rep"] > auc_blocks(sj[d], y[d], det[d])["A_rep"]
                                  for d in draws[:200]])
                    row["p_i_better_rep"] = pr
                    row["separated_rep"] = max(pr, 1 - pr) >= 0.975
                pairs.append(row)
        print(s, len(models), "models", n_items, "items", flush=True)
    R, S, M, Pp = map(pd.DataFrame, (rule, skill, models_out, pairs))
    R.to_csv(os.path.join(a.out, "exp_H_fsn_rule.csv"), index=False)
    S.to_csv(os.path.join(a.out, "exp_H_fsn_skill.csv"), index=False)
    M.to_csv(os.path.join(a.out, "exp_H_fsn_models.csv"), index=False)
    Pp.to_csv(os.path.join(a.out, "exp_H_fsn_pairs.csv"), index=False)
    print(R.to_string())
    print(S.groupby("phase")[["gap", "deflation", "support_error", "mass_imp"]].median().round(4))
    if M.empty:
        print("no evaluable event (tau) in any season")
        return
    print(M.groupby("tau")[["rho", "cex", "n_det"]].agg(["min", "max"]))
    cols = ["certified"] + [f"L1_t{t}" for t in THRESH]
    print(Pp.groupby("tau")[cols + ["reordered"]].sum())
    print("certified & reordered:", int((Pp.certified & Pp.reordered).sum()))
    if "separated_rep" in Pp:
        print("separated reorders:", int(Pp.separated_rep.fillna(False).astype(bool).sum()))


if __name__ == "__main__":
    main()
