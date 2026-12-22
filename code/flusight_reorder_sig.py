#!/usr/bin/env python3
"""Were the FluSight reorderings ever statistically separated?

For each season panel, and for every pair of teams (reference forecast excluded)
whose order differs between
  (a) BS_rep and BS_sup (item-level Brier), and
  (b) reported and corrected one-vs-rest AUC (large_decrease, decrease),
a paired week-block bootstrap gives the share of resamples in which each ordering
holds. A pair counts as separated if one ordering holds in >= 97.5% of resamples.

Usage: python flusight_reorder_sig.py --hub <hub> --out <results> --cache <dir> [--B 1000]
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flusight_analysis as fa  # noqa: E402
from flusight_seasons import REF, items_frame, panel, rule_check, season_of  # noqa: E402
from supportaudit import decompose  # noqa: E402


def week_members(d):
    wk = d.reference_date.values
    u = np.unique(wk)
    return u, [np.flatnonzero(wk == w) for w in u]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--B", type=int, default=1000)
    a = ap.parse_args()
    loc, adm, orc = fa.load_reference(a.hub)
    _, rc = rule_check(loc, adm, orc)
    F = pd.read_parquet(os.path.join(a.cache, "flusight_forecasts.parquet"))
    key = ["reference_date", "location", "horizon", "output_type_id"]
    J = F.merge(rc[key + ["oracle_value", "det_ld", "det_both"]], on=key, how="inner")
    J["item"] = J.reference_date.astype(str) + "|" + J.location + "|" + J.horizon.astype(str)
    D = items_frame(J)
    D["season"] = season_of(D.reference_date)
    rng = np.random.default_rng(20261222)
    rows = []
    for s in sorted(D.season.unique()):
        Ds = D[D.season == s]
        models, common = panel(Ds)
        models = [m for m in models if m != REF]
        Dp = Ds[Ds.model.isin(models) & Ds.item.isin(common)].sort_values(["model", "item"])
        items = sorted(common)
        base = Dp[Dp.model == models[0]].set_index("item").loc[items]
        u, mem = week_members(base.reset_index())
        draws = [np.concatenate([mem[k] for k in rng.integers(0, len(u), len(u))]) for _ in range(a.B)]
        M = {m: Dp[Dp.model == m].set_index("item").loc[items] for m in models}
        y = base.y.values
        # (a) Brier
        for i_, i in enumerate(models):
            for j in models[i_ + 1:]:
                ri, rj = M[i].bs_rep.values, M[j].bs_rep.values
                si, sj = M[i].bs_sup.values, M[j].bs_sup.values
                if np.sign(ri.mean() - rj.mean()) == np.sign(si.mean() - sj.mean()):
                    continue
                pr = np.mean([ri[d].mean() < rj[d].mean() for d in draws])
                ps = np.mean([si[d].mean() < sj[d].mean() for d in draws])
                rows.append(dict(season=s, metric="Brier (item)", i=i, j=j,
                                 d_rep=ri.mean() - rj.mean(), d_cor=si.mean() - sj.mean(),
                                 p_i_better_rep=pr, p_i_better_cor=ps,
                                 separated_rep=max(pr, 1 - pr) >= 0.975,
                                 separated_cor=max(ps, 1 - ps) >= 0.975))
        # (b) one-vs-rest AUC
        for c, cls in [(0, "large_decrease"), (1, "decrease")]:
            yc = y == c
            det = base[f"i{c}"].values.astype(bool)
            sc = {m: M[m][f"p{c}"].values for m in models}
            bl = {m: decompose.blend(sc[m], yc, det) for m in models}
            for i_, i in enumerate(models):
                for j in models[i_ + 1:]:
                    dr = bl[i]["A_rep"] - bl[j]["A_rep"]
                    da = bl[i]["A_att"] - bl[j]["A_att"]
                    if np.sign(dr) == np.sign(da):
                        continue
                    pr, pc, n = 0, 0, 0
                    for d in draws:
                        yb, db = yc[d], det[d]
                        if yb.sum() == 0 or ((~yb) & ~db).sum() == 0 or db.sum() == 0:
                            continue
                        bi, bj = decompose.blend(sc[i][d], yb, db), decompose.blend(sc[j][d], yb, db)
                        pr += bi["A_rep"] > bj["A_rep"]
                        pc += bi["A_att"] > bj["A_att"]
                        n += 1
                    pr, pc = pr / n, pc / n
                    rows.append(dict(season=s, metric=f"AUC[{cls}]", i=i, j=j, d_rep=dr, d_cor=da,
                                     p_i_better_rep=pr, p_i_better_cor=pc,
                                     separated_rep=max(pr, 1 - pr) >= 0.975,
                                     separated_cor=max(pc, 1 - pc) >= 0.975))
        print(f"season {s}: done", flush=True)
    R = pd.DataFrame(rows)
    R.to_csv(f"{a.out}/exp_A_reorder_significance.csv", index=False)
    print(R.groupby(["season", "metric"]).agg(reordered=("i", "size"),
                                              separated_rep=("separated_rep", "sum"),
                                              separated_cor=("separated_cor", "sum")).to_string())
    print(R[R.separated_rep | R.separated_cor].round(4).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
