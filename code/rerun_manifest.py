#!/usr/bin/env python3
"""Compare a full rerun with the logged results, file by file.

Writes audit/rerun_manifest.csv with one row per file under either root:
  path, status (identical | differs | logged_only | rerun_only), bytes and SHA-256 of both copies,
  and for CSV files that differ a short description (shape, largest numeric difference, number
  of differing text cells, columns that differ).
The run logs (run_stages.txt, run_failures.txt) and the rerun's figure directory are skipped.

Usage: python -I code/rerun_manifest.py --logged results --rerun results_rerun
"""
import argparse
import csv
import gzip
import hashlib
import io
import os

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_TOP = {"figs"}
SKIP_FILES = {"run_stages.txt", "run_failures.txt"}


def walk(root):
    out = {}
    for d, dirs, files in os.walk(root):
        r = os.path.relpath(d, root).replace("\\", "/")
        if r == ".":
            dirs[:] = [x for x in dirs if x not in SKIP_TOP]
        for f in files:
            p = f if r == "." else f"{r}/{f}"
            if p in SKIP_FILES or "__pycache__" in p:
                continue
            out[p] = os.path.join(d, f)
    return out


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_csv(path):
    if path.endswith(".gz"):
        return pd.read_csv(io.BytesIO(gzip.decompress(open(path, "rb").read())), low_memory=False)
    return pd.read_csv(path, low_memory=False)


def describe(a, b):
    try:
        A, B = read_csv(a), read_csv(b)
    except Exception as e:  # noqa: BLE001
        return f"not comparable as CSV ({type(e).__name__})"
    if list(A.columns) != list(B.columns):
        extra = sorted(set(A.columns) ^ set(B.columns))
        return f"columns differ: {extra[:6]}"
    if A.shape != B.shape:
        return f"rows {len(A)} logged vs {len(B)} rerun"
    num = [c for c in A.columns if pd.api.types.is_numeric_dtype(A[c]) and pd.api.types.is_numeric_dtype(B[c])]
    other = [c for c in A.columns if c not in num]
    maxd, cols = 0.0, []
    for c in num:
        x, y = A[c].to_numpy(float), B[c].to_numpy(float)
        both_nan = np.isnan(x) & np.isnan(y)
        d = np.where(both_nan, 0.0, np.abs(x - y))
        d = np.where(np.isnan(d), np.inf, d)
        if d.size and d.max() > 0:
            cols.append(c)
            maxd = max(maxd, float(d.max()))
    ntext = 0
    for c in other:
        k = int(((A[c].astype(str) != B[c].astype(str)) & ~(A[c].isna() & B[c].isna())).sum())
        if k:
            cols.append(c)
            ntext += k
    if not cols:
        return "same values (bytes differ: formatting or row order)"
    return f"max |numeric diff| {maxd:.3g}; text cells differing {ntext}; columns {cols[:8]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--logged", default="results")
    ap.add_argument("--rerun", default="results_rerun")
    ap.add_argument("--out", default=os.path.join(REPO, "audit", "rerun_manifest.csv"))
    a = ap.parse_args()
    L = walk(os.path.join(REPO, a.logged) if not os.path.isabs(a.logged) else a.logged)
    R = walk(os.path.join(REPO, a.rerun) if not os.path.isabs(a.rerun) else a.rerun)
    rows = []
    for p in sorted(set(L) | set(R)):
        r = dict(path=p, status="", bytes_logged="", bytes_rerun="", sha256_logged="", sha256_rerun="", detail="")
        if p in L:
            r.update(bytes_logged=os.path.getsize(L[p]), sha256_logged=sha(L[p]))
        if p in R:
            r.update(bytes_rerun=os.path.getsize(R[p]), sha256_rerun=sha(R[p]))
        if p in L and p in R:
            r["status"] = "identical" if r["sha256_logged"] == r["sha256_rerun"] else "differs"
            if r["status"] == "differs" and p.endswith((".csv", ".csv.gz")):
                r["detail"] = describe(L[p], R[p])
        else:
            r["status"] = "logged_only" if p in L else "rerun_only"
        rows.append(r)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    n = pd.Series([r["status"] for r in rows]).value_counts().to_dict()
    print(f"wrote {os.path.relpath(a.out, REPO)}: {len(rows)} files {n}")


if __name__ == "__main__":
    main()
