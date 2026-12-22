#!/usr/bin/env python3
"""Rows and totals of the identification tables (Table 2, Table 7) and Figure 2C, from logged
result files only.

Inputs (under --results):
  exp_L_ranking_stability.csv / _summary.csv   per-board identification (published scores)
  exp_M_disclosure_bits_summary.csv            certified pairs with K-level disclosure
  derived/exp_L_board_pairs.csv                every pair of the table's boards (board_pairs.py)
  kg/exp_R_kg_metrics.csv, kg/exp_R_kg_certificates.csv   WN18RR pooled-AUC board
  prophet/exp_Q_prophet_certificates.csv, prophet/exp_Q_prophet_rho.csv   Prophet Arena

The vaccination grid (rule falsified) is reported in its own row and excluded from every total.
Prophet Arena publishes no per-market forecasts, so only its published-score columns exist and it
is excluded from the pooled disclosure ratio.

Usage: python -I paper_totals.py --results results
Writes <results>/derived/paper_totals.csv (key, value), rebuilt by build.py.
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import kendalltau

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from board_pairs import group_of  # noqa: E402
from supportaudit import certify  # noqa: E402

M_GROUP = {"FluSight": "FluSight", "FluSight Network": "FluSight Network",
           "grid electricity": "electricity", "grid vaccination": "vaccination",
           "readmission CV": "readmission CV", "lineages": "lineages", "ICLR reviews": "ICLR"}
OTHERS = ["readmission CV", "electricity", "lineages", "ICLR"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    R = ap.parse_args().results
    L = pd.read_csv(os.path.join(R, "exp_L_ranking_stability.csv"))
    L["group"] = L.source.map(group_of)
    M = pd.read_csv(os.path.join(R, "exp_M_disclosure_bits_summary.csv"))
    M["group"] = [("classification" if s.startswith("classification") else M_GROUP[s]) for s in M.source]
    P = pd.read_csv(os.path.join(R, "derived", "exp_L_board_pairs.csv"))

    rows = {}

    def put(key, val):
        rows[key] = val

    # ---- per group, published-score columns from the per-board file, K=8 from exp_M
    for g, d in L.groupby("group"):
        m = M[M.group == g]
        put(f"{g}.boards", len(d))
        put(f"{g}.rho_med", float(d.rho_eff.median()))
        put(f"{g}.kendall_med", float(d.kendall.median()))
        put(f"{g}.kendall_min", float(d.kendall.min()))
        put(f"{g}.win", int(d.winner_changed.sum()))
        put(f"{g}.reversed", int(d.reordered.sum()))
        put(f"{g}.pairs", int(d.pairs.sum()))
        put(f"{g}.leaders_med", float(d.l0_possible_winners.median()))
        put(f"{g}.L0", int(d.l0_certified.sum()))
        put(f"{g}.K8", int(m.cert_K8.sum()))
        put(f"{g}.K8_rev_id", int(m.rev_id_K8.sum()))

    # ---- WN18RR pooled AUC (one board, six models)
    K = pd.read_csv(os.path.join(R, "kg", "exp_R_kg_metrics.csv"))
    rep, hon = dict(zip(K.model, K.AUC_rep)), dict(zip(K.model, K.AUC_hon))
    w = 1 - float(K.rho.iloc[0])
    C = pd.read_csv(os.path.join(R, "kg", "exp_R_kg_certificates.csv"))
    pk = P[P.group == "WN18RR AUC"].set_index(["i", "j"])
    k8 = C[C.disclosure == "K=8 levels"].set_index(["i", "j"])
    g = "WN18RR AUC"
    put(f"{g}.boards", 1)
    put(f"{g}.rho_med", 1 - w)
    put(f"{g}.kendall_med", float(kendalltau(pd.Series(rep), pd.Series(hon)).statistic))
    put(f"{g}.kendall_min", rows[f"{g}.kendall_med"])
    put(f"{g}.win", int(max(rep, key=rep.get) != max(hon, key=hon.get)))
    put(f"{g}.reversed", int(pk.reordered.sum()))
    put(f"{g}.pairs", len(pk))
    put(f"{g}.leaders_med", float(len(certify.possible_winners(rep, w))))
    put(f"{g}.L0", int(C[C.disclosure == "published scores (box)"].certified.sum()))
    put(f"{g}.K8", int(k8.certified.sum()))
    # a certified pair that is honestly reversed is an identified reversal (no certificate is wrong)
    if int(k8.certified_and_wrong.sum()) != 0:
        sys.exit("WN18RR K=8 certificate is wrong; identified reversals are not defined")
    put(f"{g}.K8_rev_id", int((k8.certified & pk.reordered.reindex(k8.index)).sum()))

    # ---- Prophet Arena (published scores only, leaderboard window)
    Q = pd.read_csv(os.path.join(R, "prophet", "exp_Q_prophet_certificates.csv"))
    q = Q[(Q.slice == "paper window") & (Q.rho_used == "rho")].iloc[0]
    g = "Prophet Arena"
    put(f"{g}.rho_med", float(q.rho))
    put(f"{g}.pairs", int(q.pairs))
    put(f"{g}.leaders_med", float(q.possible_winners))
    put(f"{g}.L0", int(q.certified))

    # ---- the "four others" row of Table 2 (vaccination excluded)
    o = OTHERS
    put("others.boards", sum(rows[f"{x}.boards"] for x in o))
    put("others.rho_lo", min(rows[f"{x}.rho_med"] for x in o))
    put("others.rho_hi", max(rows[f"{x}.rho_med"] for x in o))
    put("others.kendall_min", min(rows[f"{x}.kendall_min"] for x in o))
    for c in ["win", "reversed", "pairs", "L0", "K8", "K8_rev_id"]:
        put(f"others.{c}", sum(rows[f"{x}.{c}"] for x in o))

    # ---- pooled disclosure ratio over Table 2's boards (no Prophet Arena, no vaccination)
    t2 = ["FluSight", "FluSight Network", "WN18RR AUC", "classification", "others"]
    put("table2.L0", sum(rows[f"{x}.L0"] for x in t2))
    put("table2.K8", sum(rows[f"{x}.K8"] for x in t2))
    put("table2.pairs", sum(rows[f"{x}.pairs"] for x in t2))
    put("table2.reversed", sum(rows[f"{x}.reversed"] for x in t2))
    put("pooled_ratio_K8_over_L0", rows["table2.K8"] / rows["table2.L0"])
    put("FluSight Network.ratio_K8_over_L0", rows["FluSight Network.K8"] / rows["FluSight Network.L0"])

    # ---- Figure 2C: every pair with honest scores on Table 2's boards (vaccination excluded)
    F = P[P.in_totals]
    put("fig2c.pairs", len(F))
    put("fig2c.certified", int(F.certified.sum()))
    put("fig2c.not_certified", int((~F.certified).sum()))
    put("fig2c.reversed", int(F.reordered.sum()))
    put("fig2c.holm_reversed", int((F.reordered & F.holm_before).sum()))
    put("fig2c.certified_and_reversed", int((F.certified & F.reordered).sum()))
    if rows["fig2c.pairs"] != rows["table2.pairs"] or rows["fig2c.reversed"] != rows["table2.reversed"]:
        sys.exit("Figure 2C pairs differ from Table 2 totals")

    out = os.path.join(R, "derived", "paper_totals.csv")
    T = pd.DataFrame({"key": list(rows), "value": list(rows.values())})
    T.to_csv(out, index=False)
    pd.set_option("display.max_rows", 200)
    print(T.to_string(index=False))
    print("wrote", out)


if __name__ == "__main__":
    main()
