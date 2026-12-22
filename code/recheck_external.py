#!/usr/bin/env python3
"""Re-check the published external leaderboards (ICLR reviewers, Maher label,
readmission as originally reported) with the sharp certificate: certified pairs,
possible-winner set, top-k certification, rank-distortion bound. Uses only the
reported scores and rho, then compares with the corrected scores.

Usage: python recheck_external.py --results results
"""
import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import certify  # noqa: E402

RHO = {"ICLR reviewers": 87 / 316, "Maher label": 229 / 19058}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    a = ap.parse_args()
    boards = {
        "ICLR reviewers": pd.read_csv(f"{a.results}/exp_aiscientist_leaderboard.csv").rename(columns={"config": "name"}),
        "Maher label": pd.read_csv(f"{a.results}/exp_maher_leaderboard.csv").rename(columns={"method": "name"}),
    }
    c = pd.read_csv(f"{a.results}/exp_C_readmission.csv")
    c = c[c.variant == "with disposition"].rename(columns={"model": "name", "A_rep": "reported", "A_att": "corrected"})
    boards["readmission (rebuilt)"] = c
    RHO["readmission (rebuilt)"] = float(c.rho.iloc[0])
    rows = []
    for nm, b in boards.items():
        rho = RHO[nm]
        rep = dict(zip(b.name, b.reported))
        cor = dict(zip(b.name, b.corrected))
        pairs = certify.certified_pairs(rep, 1 - rho)
        reord = sum((rep[p["i"]] - rep[p["j"]]) * (cor[p["i"]] - cor[p["j"]]) < 0 for p in pairs)
        bad = sum(p["certified"] and (rep[p["i"]] - rep[p["j"]]) * (cor[p["i"]] - cor[p["j"]]) < 0 for p in pairs)
        pw = certify.possible_winners(rep, 1 - rho)
        lead_c = max(cor, key=cor.get)
        rows.append(dict(benchmark=nm, rho=rho, models=len(rep), pairs=len(pairs),
                         certified=sum(p["certified"] for p in pairs), reordered=reord,
                         certified_and_reordered=bad,
                         kendall_bound=certify.max_rank_changes_bound(rep, 1 - rho),
                         possible_winners=len(pw), corrected_leader_in_set=lead_c in pw,
                         top1_certified=certify.topk_certified(rep, 1 - rho, 1),
                         top3_certified=certify.topk_certified(rep, 1 - rho, 3)))
    R = pd.DataFrame(rows)
    R.to_csv(f"{a.results}/exp_E_external_recheck.csv", index=False)
    print(R.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
