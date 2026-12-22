#!/usr/bin/env python3
"""
ICLR review benchmark: determined papers, inflated reviewer scores, and the
certificate on a leaderboard we did not build.

Reproduces Section 9 ("The Certificate on Benchmarks We Did Not Build").

The benchmark released with the AI Scientist (arXiv:2408.06292) contains 500
ICLR submissions with their individual reviewer ratings and real accept/reject
outcomes, plus released per-paper predictions from six LLM-reviewer
configurations.  Papers whose MAXIMUM reviewer rating is at most 5 are never
accepted: a feature-identifiable subpopulation with an estimated epsilon of 0.

Two leaderboards are scored here:

  (a) six rating-derived statistics  -- labels external, scorers ours
  (b) the six released LLM-reviewer configurations -- a published comparison
      of methods

Note the honest result for (b): the certificate correctly predicts that the
ordering is NOT safe, and two of fifteen pairs do reorder -- but the bootstrap
shows those pairs were never separated to begin with, so this is not an
overturned conclusion.  The script prints that explicitly.

Usage
-----
    python3 iclr_reviewer_analysis.py --bench /path/to/review_iclr_bench

The benchmark directory is `review_iclr_bench/` inside
https://github.com/SakanaAI/AI-Scientist (clone with GIT_LFS_SKIP_SMUDGE=1).

Requires: numpy, pandas, scipy.
"""

import argparse
import glob
import itertools
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import rankdata


def fast_auc(y, s):
    """AUC via rank sum (Mann-Whitney U)."""
    y = np.asarray(y)
    n1 = int(y.sum())
    n0 = y.size - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    r = rankdata(s)
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def load(bench):
    """Ratings with the determined flag, plus the six released prediction files."""
    R = pd.read_csv(f"{bench}/ratings_subset.tsv", sep="\t")
    R = R[R.decision != "Unknown"].copy()
    rate_cols = [c for c in R.columns if c.isdigit()]
    M = R[rate_cols].astype(float).values
    R["y"] = R.decision.str.startswith("Accept").astype(int)
    # determined: no reviewer rated it above 5
    R["det"] = np.nanmax(M, axis=1) <= 5
    R = R.set_index("paper_id")

    preds = {}
    for f in sorted(glob.glob(f"{bench}/llm_reviews/*.csv")):
        name = (os.path.basename(f)
                .replace("_pages_all.csv", "")
                .replace("-2024-05-13", "").replace("-20240620", "")
                .replace("-2024-07-18", "").replace("_temp_0_1", ""))
        d = pd.read_csv(f).drop_duplicates("paper_id").set_index("paper_id")
        preds[name] = d
    return R, preds


def metrics(y_true, y_pred):
    tp = int(((y_pred == 1) & (y_true == 1)).sum())
    fp = int(((y_pred == 1) & (y_true == 0)).sum())
    fn = int(((y_pred == 0) & (y_true == 1)).sum())
    tn = int(((y_pred == 0) & (y_true == 0)).sum())
    acc = (tp + tn) / len(y_true)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    spec = tn / (tn + fp) if tn + fp else 0.0
    return dict(acc=acc, f1=f1, prec=prec, rec=rec, bal=(rec + spec) / 2)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", default="./review_iclr_bench")
    ap.add_argument("--out", default="./results")
    ap.add_argument("--bootstrap", type=int, default=5000)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    R, preds = load(args.bench)
    idx = R.index
    for d in preds.values():
        idx = idx.intersection(d.index)
    R2 = R.loc[idx]
    y, det = R2.y.values, R2.det.values
    rho = ((y == 0) & det).sum() / (y == 0).sum()

    print("=== benchmark ===")
    print(f"  papers {len(R2)}, accepted {int(y.sum())}")
    print(f"  determined (max rating <= 5): {int(det.sum())}, "
          f"of which accepted: {int(y[det].sum())}")
    print(f"  rho (determined share of negatives) = {rho:.4f}")

    # ---- leaderboard of the six released reviewer configurations, by AUC ----
    scores = {k: d.loc[idx, "Overall"].astype(float).values for k, d in preds.items()}
    keep_det = det | (y == 1)
    rep, cor, dets = {}, {}, {}
    for k, v in scores.items():
        rep[k] = fast_auc(y, v)
        cor[k] = fast_auc(y[~det], v[~det])
        dets[k] = fast_auc(y[keep_det], v[keep_det])

    print("\n=== six released reviewer configurations (AUC) ===")
    print(f"{'configuration':<46}{'REPORTED':>10}{'CORRECTED':>11}{'bias':>9}")
    for k in sorted(rep, key=lambda k: -rep[k]):
        print(f"{k:<46}{rep[k]:>10.4f}{cor[k]:>11.4f}{rep[k]-cor[k]:>+9.4f}")
    o_rep = sorted(rep, key=lambda k: -rep[k])
    o_cor = sorted(cor, key=lambda k: -cor[k])
    print(f"  ranking changes: {o_rep != o_cor}   winner changes: {o_rep[0] != o_cor[0]}")

    anti, reversals = [], []
    for i, j in itertools.combinations(rep, 2):
        dA, dD, dR = cor[i] - cor[j], dets[i] - dets[j], rep[i] - rep[j]
        if dA == 0 or np.isnan(dA):
            continue
        if np.sign(dD) != np.sign(dA):
            anti.append(abs(dA) / (abs(dA) + abs(dD)))
        if np.sign(dR) != np.sign(dA):
            reversals.append((i, j, dA, dD))
    rho_crit = min(anti) if anti else np.inf
    print(f"  rho={rho:.4f}  rho_crit={rho_crit:.4f}  "
          f"certificate={'PERTURBED' if rho > rho_crit else 'PRESERVED'}  "
          f"observed={'PERTURBED' if reversals else 'PRESERVED'} "
          f"({len(reversals)} reversals)")
    for i, j, dA, dD in reversals:
        print(f"    REVERSAL {i[:30]} vs {j[:30]}: "
              f"d_att={dA:+.4f} d_det={dD:+.4f} "
              f"rho*={abs(dA)/(abs(dA)+abs(dD)):.4f}")

    pd.DataFrame([dict(config=k, reported=rep[k], corrected=cor[k], A_det=dets[k])
                  for k in rep]).to_csv(
        f"{args.out}/exp_aiscientist_leaderboard.csv", index=False)

    # ---- are the reversed pairs actually separated?  (the honest check) ----
    print(f"\n=== stratified bootstrap of the reversals (B={args.bootstrap}) ===")
    rng = np.random.default_rng(17)
    pos_i, neg_i = np.where(y == 1)[0], np.where(y == 0)[0]
    keys = list(scores)
    pairs = [(i, j) for i, j, _, _ in reversals]
    res = {p: {"rep_ab": 0, "cor_ab": 0, "flip": 0, "n": 0} for p in pairs}
    rank_change = 0
    for _ in range(args.bootstrap):
        bi = np.concatenate([rng.choice(pos_i, pos_i.size, True),
                             rng.choice(neg_i, neg_i.size, True)])
        yb, db = y[bi], det[bi]
        if yb[~db].sum() < 5 or (yb[~db] == 0).sum() < 5:
            continue
        rb = {k: fast_auc(yb, scores[k][bi]) for k in keys}
        cb = {k: fast_auc(yb[~db], scores[k][bi][~db]) for k in keys}
        if sorted(rb, key=lambda k: -rb[k]) != sorted(cb, key=lambda k: -cb[k]):
            rank_change += 1
        for (a, c) in pairs:
            d = res[(a, c)]
            d["n"] += 1
            ra, ca = rb[a] > rb[c], cb[a] > cb[c]
            d["rep_ab"] += ra
            d["cor_ab"] += ca
            d["flip"] += (ra != ca)
    print(f"  P(reported and corrected orderings differ) = {rank_change/args.bootstrap:.3f}")
    rows = []
    for (a, c) in pairs:
        d = res[(a, c)]
        n = max(d["n"], 1)
        print(f"  {a[:34]} vs {c[:34]}")
        print(f"     P(A above B | reported ) = {d['rep_ab']/n:.3f}")
        print(f"     P(A above B | corrected) = {d['cor_ab']/n:.3f}")
        print(f"     P(pair reverses)         = {d['flip']/n:.3f}")
        rows.append(dict(pair=f"{a} vs {c}", p_rep=d["rep_ab"]/n,
                         p_cor=d["cor_ab"]/n, p_flip=d["flip"]/n))
    pd.DataFrame(rows).to_csv(f"{args.out}/exp_aiscientist_bootstrap.csv", index=False)
    print("  NOTE: probabilities near 0.5 before correction mean the pair was")
    print("        never separated.  The determined set disturbs an ordering")
    print("        that was not established, which is NOT an overturned result.")

    # ---- headline accuracy / F1 / balanced accuracy, and the degenerate config ----
    print("\n=== headline metrics, reported vs corrected ===")
    rows = []
    for k, d in preds.items():
        yp = (d.loc[idx, "Decision"].astype(str).str.strip().str.lower()
              .str.startswith("accept").values.astype(int))
        rows.append(dict(config=k,
                         **{f"rep_{a}": b for a, b in metrics(y, yp).items()},
                         **{f"cor_{a}": b for a, b in metrics(y[~det], yp[~det]).items()},
                         accepts=int(yp.sum()),
                         accepts_determined=int(yp[det].sum())))
    T = pd.DataFrame(rows)
    for m in ["acc", "f1", "bal"]:
        s = T.sort_values(f"rep_{m}", ascending=False)
        o_r, o_c = list(s.config), list(T.sort_values(f"cor_{m}", ascending=False).config)
        print(f"  {m.upper():<4} ranking changes: {o_r != o_c}   "
              f"winner changes: {o_r[0] != o_c[0]}")
    print("\n  how often each configuration accepts a determined paper:")
    for _, r in T.sort_values("accepts_determined", ascending=False).iterrows():
        print(f"    {r.config[:46]:<46}{r.accepts_determined:>3}/{int(det.sum())}"
              f"   (accepts {r.accepts}/{len(idx)} overall)")
    T.to_csv(f"{args.out}/exp_aiscientist_headline.csv", index=False)
    print(f"\nwrote CSVs to {args.out}/")


if __name__ == "__main__":
    sys.exit(main())
