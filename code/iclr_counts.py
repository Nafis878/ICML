#!/usr/bin/env python3
"""ICLR review benchmark: the counts behind the determined set (Appendix: Other Benchmarks).

iclr_reviewer_analysis.py prints these counts but does not store them. Same loader and the same
papers (those scored by all six released reviewer configurations).

Usage: python -I iclr_counts.py --bench <review_iclr_bench> --out results/rebuild_iclr
Writes exp_aiscientist_counts.csv (refuses to overwrite an existing file).
"""
import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from iclr_reviewer_analysis import load  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bench", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    path = os.path.join(a.out, "exp_aiscientist_counts.csv")
    if os.path.exists(path):
        sys.exit(f"{path} exists; result files are never overwritten")
    R, preds = load(a.bench)
    idx = R.index
    for d in preds.values():
        idx = idx.intersection(d.index)
    R2 = R.loc[idx]
    y, det = R2.y.values, R2.det.values
    T = pd.DataFrame([dict(papers=len(R2), accepted=int(y.sum()), negatives=int((y == 0).sum()),
                           determined=int(det.sum()), determined_accepted=int(y[det].sum()),
                           configurations=len(preds))])
    os.makedirs(a.out, exist_ok=True)
    T.to_csv(path, index=False)
    print(T.to_string(index=False))


if __name__ == "__main__":
    main()
