#!/usr/bin/env python3
"""Size of the WordNet 3.0 database the WN18RR rule is read from (Section 5.2, Table 6).

Counts synsets, pointers and self-pointers in the Princeton WNdb-3.0 data files with the same
reader as kg_pos_study.py (satellite adjectives count as adjectives).

Usage: python -I kg_wordnet_counts.py --data <folder with wndb/dict> --out results/kg
Writes exp_R_wordnet_counts.csv (refuses to overwrite an existing file).
"""
import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kg_pos_study import read_wordnet  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", required=True, help="folder with wndb/dict/data.*")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    path = os.path.join(a.out, "exp_R_wordnet_counts.csv")
    if os.path.exists(path):
        sys.exit(f"{path} exists; result files are never overwritten")
    syn = read_wordnet(os.path.join(a.data, "wndb", "dict"))
    rows = []
    for pos in ("n", "v", "a", "r", "all"):
        items = [(k, v) for k, v in syn.items() if pos == "all" or k[1] == pos]
        ptrs = [(k, p) for k, (_, ps) in items for p in ps]
        rows.append(dict(pos=pos, synsets=len(items), pointers=len(ptrs),
                         self_pointers=sum(1 for k, p in ptrs if (p[1], p[2]) == k)))
    os.makedirs(a.out, exist_ok=True)
    T = pd.DataFrame(rows)
    T.to_csv(path, index=False)
    print(T.to_string(index=False))


if __name__ == "__main__":
    main()
