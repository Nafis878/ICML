#!/usr/bin/env python3
"""Ranking stability and identification across every real leaderboard (Theorems 3.1, 3.3, 4.1).

A leaderboard is a set of models scored on the same units with a common determined share.
For each one, from the result tables already produced:
  Kendall tau / Spearman between reported and honest (support-aware) rankings,
  winner change, top-3 overlap,
  L0 (published scores only): number of identified rankings (T1, exact count when K <= 22),
     possible winners, median width of the identified rank range,
  L1 (two threshold counts per model, where available): the same, plus reversals that the
     disclosure IDENTIFIES (T2: impossible at L0, possible at L1).

Usage: python -I ranking_stability.py --results results
"""
import argparse
import itertools
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import kendalltau, spearmanr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import certify  # noqa: E402


def board_stats(source, key, rep, att, w, lad=None):
    """rep, att: dict model -> score; w: honest share; lad: dict model -> (lo, hi) at L1."""
    names = list(rep)
    K = len(names)
    r, h = pd.Series(rep), pd.Series(att)
    names_, L, U = certify._bounds(rep, w)
    rr = certify.rank_ranges(rep, w)
    out = dict(source=source, board=key, K=K, rho_eff=1 - w,
               kendall=kendalltau(r, h).statistic if K > 2 else np.nan,
               spearman=spearmanr(r, h).statistic if K > 2 else np.nan,
               winner_changed=r.idxmax() != h.idxmax(),
               top3_overlap=len(set(r.nlargest(3).index) & set(h.nlargest(3).index)) if K >= 4 else np.nan,
               pairs=K * (K - 1) // 2,
               # strict reversals; pairs whose honest scores tie exactly are counted separately
               reordered=sum((rep[i] - rep[j]) * (att[i] - att[j]) < 0
                             for i, j in itertools.combinations(names, 2)),
               tied_after=sum(att[i] == att[j] and rep[i] != rep[j]
                              for i, j in itertools.combinations(names, 2)),
               l0_certified=sum(L[i] > U[j] or L[j] > U[i] for i, j in itertools.combinations(names, 2)),
               l0_identified_rankings=certify.count_identified_rankings(rep, w),
               l0_possible_winners=len(certify.possible_winners(rep, w)),
               l0_median_rank_range=float(np.median([b - a for a, b in rr.values()])))
    out["honest_leader_in_l0_possible"] = h.idxmax() in certify.possible_winners(rep, w)
    import math
    n_rank = out["l0_identified_rankings"]     # None when K > 22 (exact count not attempted)
    out["l0_share_of_rankings"] = np.nan if n_rank is None else n_rank / math.factorial(K)
    if lad:
        Ll = {m: lad[m][0] for m in names}
        Ul = {m: lad[m][1] for m in names}
        pw = [m for m in names if all(Ul[m] >= Ll[o] for o in names if o != m)]
        ranges = []
        for m in names:
            best = 1 + sum(Ll[o] > Ul[m] for o in names if o != m)
            worst = K - sum(Ul[o] < Ll[m] for o in names if o != m)
            ranges.append(worst - best)
        cert = [(i, j) for i, j in itertools.combinations(names, 2) if Ll[i] > Ul[j] or Ll[j] > Ul[i]]
        rev_id = [(i, j) for i, j in cert if (Ll[i] > Ul[j]) != (rep[i] > rep[j])]
        out.update(l1_certified=len(cert), l1_reversals_identified=len(rev_id),
                   l1_reversals_identified_true=sum(np.sign(att[i] - att[j]) != np.sign(rep[i] - rep[j])
                                                    for i, j in rev_id),
                   l1_possible_winners=len(pw), l1_median_rank_range=float(np.median(ranges)),
                   l1_contains_honest=all(Ll[m] - 1e-9 <= att[m] <= Ul[m] + 1e-9 for m in names))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    a = ap.parse_args()
    R = a.results
    rows = []
    # FluSight one-vs-rest AUC (reference model excluded, as in the pairs)
    O = pd.read_csv(os.path.join(R, "exp_A_ovr_auc.csv"))
    O = O[(O.model != "FluSight-equal_cat") & O.cls.isin(["large_decrease", "decrease"])]
    G = pd.read_csv(os.path.join(R, "exp_G_ladder_models.csv"))
    G = G[np.isclose(G.t, 0.01)]
    for (s, c), d in O.groupby(["season", "cls"]):
        d = d.dropna(subset=["A_rep"])
        g = G[(G.season == s) & (G.cls == c)].set_index("model")
        lad = {m: (g.att_lo[m], g.att_hi[m]) for m in d.model if m in g.index}
        rows.append(board_stats("FluSight (II)", f"{s} {c}", dict(zip(d.model, d.A_rep)),
                                dict(zip(d.model, d.A_att)), 1 - d.rho.iloc[0],
                                lad if len(lad) == len(d) else None))
    # FluSight Network
    H = pd.read_csv(os.path.join(R, "exp_H_fsn_models.csv"))
    for (s, tau), d in H.groupby(["season", "tau"]):
        rho = d.rho.iloc[0]
        lad = {}
        for _, x in d.iterrows():
            dlo, dhi = certify.ladder_det_interval(x["z_0.01"], x["q_0.01"])
            lad[x.model] = certify.ladder_att_interval(x.A_rep, rho, dlo, dhi)
        rows.append(board_stats("FluSight Network (II)", f"{s} tau={tau}", dict(zip(d.model, d.A_rep)),
                                dict(zip(d.model, d.A_att)), 1 - rho, lad))
    # energy / vaccination grid
    B = pd.read_csv(os.path.join(R, "exp_B_grid_scorers.csv"))
    B = B[B.scorer != "neg_cur_freq"]   # exact negation of cur_freq: excluded from every grid count
    for (dom, f, g), d in B.groupby(["domain", "floor", "growth"]):
        # electricity: exact; timing audited for origins 2020-22 only (Category I there);
        # vaccination: the U=1 bound is falsified (see the feasibility audit)
        lab = "grid electricity (I)" if str(dom).startswith("elec") else "grid vaccination (rule falsified)"
        rows.append(board_stats(lab, f"{dom} floor={f} growth={g}", dict(zip(d.scorer, d.A_rep)),
                                dict(zip(d.scorer, d.A_att)), 1 - d.rho.iloc[0]))
    # readmission (earlier experiment)
    C = pd.read_csv(os.path.join(R, "exp_C_readmission.csv"))
    for v, d in C.groupby("variant"):
        rows.append(board_stats("readmission CV (I)", v, dict(zip(d.model, d.A_rep)),
                                dict(zip(d.model, d.A_att)), 1 - d.rho.iloc[0]))
    # lineages
    F = pd.read_csv(os.path.join(R, "exp_F_nextstrain_scorers.csv"))
    for sp, d in F.groupby("split"):
        rows.append(board_stats("lineages (II)", sp, dict(zip(d.scorer, d.A_rep)),
                                dict(zip(d.scorer, d.A_att)), 1 - d.rho.iloc[0]))
    # ICLR reviewer benchmark (empirical rule: max rating <= 5 => rejected; 87 of 316 negatives)
    fi = os.path.join(R, "rebuild_iclr", "exp_aiscientist_leaderboard.csv")
    if os.path.exists(fi):
        I = pd.read_csv(fi)
        rows.append(board_stats("ICLR reviews (III)", "all", dict(zip(I.config, I.reported)),
                                dict(zip(I.config, I.corrected)), 1 - 87 / 316))
    # classification study
    fp = os.path.join(R, "exp_J_cls_models.csv")
    if os.path.exists(fp):
        J = pd.read_csv(fp)
        for (ds, seed, rule), d in J.groupby(["dataset", "seed", "rule"]):
            cat = d.category.iloc[0]
            lad = dict(zip(d.config, zip(d.ladder_lo, d.ladder_hi)))
            rows.append(board_stats(f"classification {ds} ({cat})", f"seed {seed} {rule}",
                                    dict(zip(d.config, d.test_rep)), dict(zip(d.config, d.test_att)),
                                    d.w.iloc[0], lad))
    T = pd.DataFrame(rows)
    T.to_csv(os.path.join(R, "exp_L_ranking_stability.csv"), index=False)
    agg = T.groupby("source").agg(boards=("board", "size"), K_med=("K", "median"),
                                  rho_med=("rho_eff", "median"), kendall_med=("kendall", "median"),
                                  kendall_min=("kendall", "min"), winner_changed=("winner_changed", "sum"),
                                  reordered=("reordered", "sum"), tied_after=("tied_after", "sum"),
                                  pairs=("pairs", "sum"),
                                  l0_certified=("l0_certified", "sum"),
                                  l0_unique_rankings=("l0_identified_rankings", lambda x: int((x == 1).sum())),
                                  l0_pw_med=("l0_possible_winners", "median"),
                                  l0_share_rankings_med=("l0_share_of_rankings", "median"),
                                  l0_rank_range_med=("l0_median_rank_range", "median"),
                                  leader_in_pw=("honest_leader_in_l0_possible", "mean"),
                                  l1_certified=("l1_certified", "sum"),
                                  l1_rev_id=("l1_reversals_identified", "sum"),
                                  l1_rev_true=("l1_reversals_identified_true", "sum"),
                                  l1_pw_med=("l1_possible_winners", "median"))
    agg.to_csv(os.path.join(R, "exp_L_ranking_stability_summary.csv"))
    pd.set_option("display.width", 250)
    print(agg.round(3).to_string())


if __name__ == "__main__":
    main()
