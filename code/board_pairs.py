#!/usr/bin/env python3
"""Every pairwise comparison on the leaderboards of the identification table, one row per pair.

The boards are built exactly as in ranking_stability.py (same files, same filters), plus the
WN18RR pooled-AUC board. For each pair:
  d_rep, d_att      reported and honest score differences,
  certified         identified order from published scores (disjoint intervals),
  reordered         strict reversal (honest scores that tie exactly are not reversals),
  tied_after        honest tie of a reported non-tie,
  holm_before       the reported ordering was significant after Holm over all pairs of its
                    benchmark (where a multiplicity file exists),
  in_totals         False for the vaccination grid, whose rule is falsified.

The per-source sums are checked against exp_L_ranking_stability_summary.csv (and, for WN18RR,
against kg/exp_R_kg_certificates.csv); the script stops if any differs.

Usage: python -I board_pairs.py --results results
Writes <results>/derived/exp_L_board_pairs.csv. Files under derived/ are deterministic functions
of the logged results and are rebuilt by build.py; no logged result file is written.
"""
import argparse
import itertools
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import certify  # noqa: E402

GROUP = {  # source label in exp_L_ranking_stability.csv -> group used in the paper's tables
    "FluSight (II)": "FluSight", "FluSight Network (II)": "FluSight Network",
    "readmission CV (I)": "readmission CV", "lineages (II)": "lineages",
    "ICLR reviews (III)": "ICLR", "WN18RR AUC (I)": "WN18RR AUC",
}


def group_of(source):
    if source in GROUP:
        return GROUP[source]
    if source.startswith("grid electricity"):
        return "electricity"
    if source.startswith("grid vaccination"):
        return "vaccination"
    if source.startswith("classification"):
        return "classification"
    raise KeyError(source)


def pairs_of(source, board, rep, att, w, holm=None):
    names = list(rep)
    _, L, U = certify._bounds(rep, w)
    rows = []
    for i, j in itertools.combinations(names, 2):
        dr, da = rep[i] - rep[j], att[i] - att[j]
        rev = dr * da < 0
        rows.append(dict(source=source, group=group_of(source), board=board, i=i, j=j, rho=1 - w,
                         d_rep=dr, d_att=da, certified=bool(L[i] > U[j] or L[j] > U[i]),
                         reordered=bool(rev), tied_after=bool(da == 0 and dr != 0),
                         holm_before=bool(holm.get(frozenset((i, j)), False)) if holm is not None else False))
    return rows


def holm_map(df, flag):
    return {frozenset((a, b)): bool(f) for a, b, f in zip(df.i, df.j, df[flag])}


def boards(R):
    """Yield (source, board, rep, att, w, holm) exactly as ranking_stability.py builds them."""
    O = pd.read_csv(os.path.join(R, "exp_A_ovr_auc.csv"))
    O = O[(O.model != "FluSight-equal_cat") & O.cls.isin(["large_decrease", "decrease"])]
    MA = pd.read_csv(os.path.join(R, "exp_A_multiplicity.csv"))
    for (s, c), d in O.groupby(["season", "cls"]):
        d = d.dropna(subset=["A_rep"])
        m = MA[(MA.season == s) & (MA.metric == f"AUC[{c}]")]
        yield ("FluSight (II)", f"{s} {c}", dict(zip(d.model, d.A_rep)), dict(zip(d.model, d.A_att)),
               1 - d.rho.iloc[0], holm_map(m, "holm_rep"))
    H = pd.read_csv(os.path.join(R, "exp_H_fsn_models.csv"))
    MH = pd.read_csv(os.path.join(R, "exp_H_fsn_multiplicity.csv"))
    for (s, tau), d in H.groupby(["season", "tau"]):
        m = MH[(MH.season == s) & (MH.tau == tau)]
        yield ("FluSight Network (II)", f"{s} tau={tau}", dict(zip(d.model, d.A_rep)),
               dict(zip(d.model, d.A_att)), 1 - d.rho.iloc[0], holm_map(m, "holm_all"))
    B = pd.read_csv(os.path.join(R, "exp_B_grid_scorers.csv"))
    B = B[B.scorer != "neg_cur_freq"]
    for (dom, f, g), d in B.groupby(["domain", "floor", "growth"]):
        lab = "grid electricity" if str(dom).startswith("elec") else "grid vaccination (rule falsified)"
        yield (lab, f"{dom} floor={f} growth={g}", dict(zip(d.scorer, d.A_rep)),
               dict(zip(d.scorer, d.A_att)), 1 - d.rho.iloc[0], None)
    C = pd.read_csv(os.path.join(R, "exp_C_readmission.csv"))
    for v, d in C.groupby("variant"):
        yield ("readmission CV (I)", v, dict(zip(d.model, d.A_rep)), dict(zip(d.model, d.A_att)),
               1 - d.rho.iloc[0], None)
    F = pd.read_csv(os.path.join(R, "exp_F_nextstrain_scorers.csv"))
    for sp, d in F.groupby("split"):
        yield ("lineages (II)", sp, dict(zip(d.scorer, d.A_rep)), dict(zip(d.scorer, d.A_att)),
               1 - d.rho.iloc[0], None)
    I = pd.read_csv(os.path.join(R, "rebuild_iclr", "exp_aiscientist_leaderboard.csv"))
    yield ("ICLR reviews (III)", "all", dict(zip(I.config, I.reported)), dict(zip(I.config, I.corrected)),
           1 - 87 / 316, None)
    J = pd.read_csv(os.path.join(R, "exp_J_cls_models.csv"))
    JP = pd.read_csv(os.path.join(R, "exp_J_cls_pairs.csv"))
    for (ds, seed, rule), d in J.groupby(["dataset", "seed", "rule"]):
        cat = d.category.iloc[0]
        m = JP[(JP.dataset == ds) & (JP.seed == seed) & (JP.rule == rule)]
        yield (f"classification {ds} ({cat})", f"seed {seed} {rule}", dict(zip(d.config, d.test_rep)),
               dict(zip(d.config, d.test_att)), d.w.iloc[0], holm_map(m, "holm_rep"))
    K = pd.read_csv(os.path.join(R, "kg", "exp_R_kg_metrics.csv"))
    yield ("WN18RR AUC (I)", "pooled AUC", dict(zip(K.model, K.AUC_rep)), dict(zip(K.model, K.AUC_hon)),
           1 - K.rho.iloc[0], None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    R = ap.parse_args().results
    rows = []
    for source, board, rep, att, w, holm in boards(R):
        rows.extend(pairs_of(source, board, rep, att, w, holm))
    P = pd.DataFrame(rows)
    P["in_totals"] = P.group != "vaccination"

    # consistency with the logged identification summary
    S = pd.read_csv(os.path.join(R, "exp_L_ranking_stability_summary.csv"))
    S["group"] = S.source.map(group_of)
    S = S.groupby("group")[["pairs", "l0_certified", "reordered", "tied_after"]].sum()
    mine = P[P.group != "WN18RR AUC"].groupby("group").agg(
        pairs=("i", "size"), l0_certified=("certified", "sum"), reordered=("reordered", "sum"),
        tied_after=("tied_after", "sum"))
    bad = (S.sort_index() != mine.sort_index()).any(axis=1)
    if bad.any():
        print(pd.concat([S, mine], axis=1, keys=["summary", "pairs"])[bad])
        sys.exit("board_pairs: per-source totals differ from exp_L_ranking_stability_summary.csv")
    kc = pd.read_csv(os.path.join(R, "kg", "exp_R_kg_certificates.csv"))
    kc = int(kc[kc.disclosure == "published scores (box)"].certified.sum())
    if kc != int(P[P.group == "WN18RR AUC"].certified.sum()):
        sys.exit("board_pairs: WN18RR certified pairs differ from exp_R_kg_certificates.csv")

    os.makedirs(os.path.join(R, "derived"), exist_ok=True)
    out = os.path.join(R, "derived", "exp_L_board_pairs.csv")
    P.to_csv(out, index=False)
    T = P.groupby("group").agg(pairs=("i", "size"), certified=("certified", "sum"),
                               reordered=("reordered", "sum"), holm_reordered=(
                                   "holm_before", lambda s: int((s & P.loc[s.index, "reordered"]).sum())))
    print(T.to_string())
    print("wrote", out)


if __name__ == "__main__":
    main()
