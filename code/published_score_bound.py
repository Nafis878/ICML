#!/usr/bin/env python3
"""
Fix 2: a reordering certificate that needs only PUBLISHED scores.

From the blend identity, for any pair (i, j) of scorers,

    (1 - rho) * d_att = d_rep - rho * d_det .

If the per-pair metric is bounded so that |d_det| <= B (B = 1 for AUC, for
any [0,1]-valued pairwise kernel, and for per-row Brier), then

    |d_rep| > rho * B   ==>   sign(d_att) == sign(d_rep),

i.e. the pair cannot be reordered by removing the determined set.  The
condition needs only the two reported scores and rho (or phi for additive
metrics), which a third party can compute from the label definition alone.

The bound is tight: if |d_rep| <= rho * B there exists a feasible d_det with
|d_det| <= B that reverses the pair (choose d_det = sign(d_rep) * B).

The matching per-scorer interval for the corrected score is
    (M_rep - rho * hi) / (1 - rho)  <=  M_att  <=  (M_rep - rho * lo) / (1 - rho)
where [lo, hi] is the range of the metric on the determined block.

This script evaluates both on the result files already in ../results.
"""
import itertools
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "..", "results")
OUT = sys.argv[1] if len(sys.argv) > 1 else RES


def certify_pairs(rep, rho, B=1.0):
    """rep: dict name -> reported score.  Returns list of per-pair records."""
    out = []
    for a, b in itertools.combinations(rep, 2):
        d = rep[a] - rep[b]
        out.append({"i": a, "j": b, "d_rep": d, "threshold": rho * B,
                    "certified": abs(d) > rho * B})
    return out


def main():
    rows = []

    # 1. the 609 synthetic-grid pairs (AUC, B = 1)
    f = pd.read_csv(os.path.join(RES, "exp_flip_theorem.csv"))
    f["actual"] = f["actual"].astype(str) == "True"
    f["certified"] = f.d_rep.abs() > f.rho
    bad = f[f.certified & f.actual]
    print("=== grid: 29 settings x 21 pairs (AUC) ===")
    print(f"  pairs                      {len(f)}")
    print(f"  certified from published   {int(f.certified.sum())}"
          f" ({f.certified.mean():.1%})")
    print(f"  of which actually reordered {len(bad)}   (theorem says 0)")
    print(f"  reordered pairs            {int(f.actual.sum())}, all uncertified:"
          f" {bool((~f.certified[f.actual]).all())}")
    # without the sign-flipped duplicate scorer
    g = f[(f.i != "neg_cur_freq") & (f.j != "neg_cur_freq")]
    print(f"  excluding neg_cur_freq:    {len(g)} pairs,"
          f" {int(g.actual.sum())} reordered,"
          f" {int(g.certified.sum())} certified")
    per = f.groupby(["domain", "floor", "growth"]).agg(
        rho=("rho", "first"), pairs=("certified", "size"),
        certified=("certified", "sum"), reordered=("actual", "sum")).reset_index()
    per.to_csv(os.path.join(OUT, "exp_published_bound_grid.csv"), index=False)
    rows.append({"benchmark": "grid (29 settings)", "metric": "AUC",
                 "share": "rho", "value": float("nan"), "pairs": len(f),
                 "certified": int(f.certified.sum()),
                 "reordered": int(f.actual.sum()),
                 "certified_and_reordered": len(bad)})

    # 2. external leaderboards with published scores
    # rho = m / (q + m) from the determined and negative counts of each benchmark
    # (ICLR: 87 determined of 316 negatives; Maher: 229 of 19,058; readmission:
    # value implied identically by all four models through the blend identity).
    ext = [
        ("ICLR LLM reviewers", "exp_aiscientist_leaderboard.csv", "config",
         "reported", "corrected", 87 / 316, "AUC"),
        ("Maher label (lineages)", "exp_maher_leaderboard.csv", "method",
         "reported", "corrected", 229 / 19058, "AUC"),
        ("UCI readmission", "exp_uci_published.csv", "model",
         "reported", "corrected", 0.0184208, "AUC"),
    ]
    for name, fn, key, rc, cc, rho, metric in ext:
        t = pd.read_csv(os.path.join(RES, fn))
        rep = dict(zip(t[key], t[rc]))
        cor = dict(zip(t[key], t[cc]))
        recs = certify_pairs(rep, rho)
        n_rev = n_cert = n_bad = 0
        for r in recs:
            rev = np.sign(cor[r["i"]] - cor[r["j"]]) != np.sign(r["d_rep"])
            n_rev += rev
            n_cert += r["certified"]
            n_bad += rev and r["certified"]
        # per-scorer interval for the corrected AUC from the published score alone
        lo = {k: (v - rho) / (1 - rho) for k, v in rep.items()}
        hi = {k: v / (1 - rho) for k, v in rep.items()}
        inside = all(lo[k] - 1e-12 <= cor[k] <= hi[k] + 1e-12 for k in rep)
        print(f"\n=== {name}: rho={rho}, {len(recs)} pairs ===")
        print(f"  certified {n_cert}, reordered {n_rev},"
              f" certified-and-reordered {n_bad}")
        print(f"  corrected score inside published-only interval for all: {inside}")
        rows.append({"benchmark": name, "metric": metric, "share": "rho",
                     "value": rho, "pairs": len(recs), "certified": n_cert,
                     "reordered": int(n_rev), "certified_and_reordered": n_bad})

    # 3. FluSight: additive metric, weight phi, B = 1 for per-row Brier
    fl = pd.read_csv(os.path.join(RES, "exp_flusight_det_both.csv"))
    phi = 0.161  # panel determined-row share, det_both (paper Sec. 6)
    rep = dict(zip(fl.model, fl.M_rep))
    cor = dict(zip(fl.model, fl.M_att))
    recs = certify_pairs(rep, phi)
    n_cert = sum(r["certified"] for r in recs)
    n_rev = sum(np.sign(cor[r["i"]] - cor[r["j"]]) != np.sign(r["d_rep"])
                for r in recs)
    # Brier on a determined row with outcome 0 is p^2 >= 0, so M_det >= 0 and the
    # corrected score is bounded above by M_rep / (1 - phi) from published data.
    ub_ok = all(cor[k] <= rep[k] / (1 - phi) + 1e-12 for k in rep)
    print(f"\n=== FluSight (Brier, phi={phi}): {len(recs)} pairs ===")
    print(f"  certified {n_cert}, reordered {int(n_rev)};"
          f" max |d_rep| = {max(abs(r['d_rep']) for r in recs):.4f}")
    print(f"  M_att <= M_rep/(1-phi) for all teams: {ub_ok}")
    rows.append({"benchmark": "FluSight (10 teams)", "metric": "Brier",
                 "share": "phi", "value": phi, "pairs": len(recs),
                 "certified": n_cert, "reordered": int(n_rev),
                 "certified_and_reordered": 0})

    pd.DataFrame(rows).to_csv(os.path.join(OUT, "exp_published_bound.csv"),
                              index=False)
    print(f"\nwrote exp_published_bound.csv and exp_published_bound_grid.csv to {OUT}")


if __name__ == "__main__":
    main()
