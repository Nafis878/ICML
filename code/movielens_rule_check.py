#!/usr/bin/env python
"""E38 (exactness check only): can a MovieLens rating predate the movie's release year?

Candidate rule (sequential recommendation, leave-one-out with full ranking): at a test
interaction at time t, an item whose title year is later than t's year cannot be the item the
user rated. The rule is used only if no rating in the whole dataset violates it.

For each dataset this script reports
  * the number of ratings and of violations (rating year < title year), with the worst cases;
  * for the leave-one-out test set (each user's last rating), the share of catalogue items the
    rule would mark as impossible, and the share of items first rated after t (exact in
    hindsight but not knowable at t: at best Category II).
No model is trained here.

Usage: python -I movielens_rule_check.py --data <folder with ml-1m.zip and/or ml-20m.zip> --out results/movielens
"""
import argparse
import io
import os
import re
import zipfile

import numpy as np
import pandas as pd

YEAR = re.compile(r"\((\d{4})\)\s*$")


def load(zpath):
    z = zipfile.ZipFile(zpath)
    names = z.namelist()
    if any(n.endswith("ratings.dat") for n in names):  # ml-1m
        rn = [n for n in names if n.endswith("ratings.dat")][0]
        mn = [n for n in names if n.endswith("movies.dat")][0]
        r = pd.read_csv(io.BytesIO(z.read(rn)), sep="::", engine="python",
                        names=["userId", "movieId", "rating", "timestamp"])
        m = pd.read_csv(io.BytesIO(z.read(mn)), sep="::", engine="python",
                        names=["movieId", "title", "genres"], encoding="latin-1")
    else:
        rn = [n for n in names if n.endswith("ratings.csv")][0]
        mn = [n for n in names if n.endswith("movies.csv")][0]
        r = pd.read_csv(io.BytesIO(z.read(rn)))
        m = pd.read_csv(io.BytesIO(z.read(mn)))
    m["year"] = m.title.str.strip().str.extract(YEAR, expand=False).astype(float)
    return r, m


def check(name, r, m):
    r = r.merge(m[["movieId", "year", "title"]], on="movieId", how="left")
    r["ryear"] = pd.to_datetime(r.timestamp, unit="s", utc=True).dt.year
    has = r.year.notna()
    viol = has & (r.ryear < r.year)
    worst = (r[viol].assign(gap=r.year - r.ryear).sort_values("gap", ascending=False)
             .drop_duplicates("movieId").head(10)[["movieId", "title", "ryear", "gap"]])
    first = r.groupby("movieId").timestamp.min()
    # leave-one-out: each user's last rating
    last = r.sort_values(["userId", "timestamp"]).groupby("userId").tail(1)
    items = m[m.movieId.isin(first.index)][["movieId", "year"]].copy()
    items["first"] = items.movieId.map(first)
    yrs = items.year.to_numpy()
    fts = items["first"].to_numpy()
    rho_year = np.array([(yrs > y).mean() for y in last.ryear.to_numpy()])
    rho_first = np.array([(fts > t).mean() for t in last.timestamp.to_numpy()])
    row = dict(dataset=name, ratings=len(r), movies=len(items), ratings_without_year=int((~has).sum()),
               violations=int(viol.sum()), violating_movies=int(r[viol].movieId.nunique()),
               rating_years=f"{r.ryear.min()}-{r.ryear.max()}", users=len(last),
               rho_release_year_mean=rho_year.mean(), rho_release_year_median=np.median(rho_year),
               rho_first_rating_mean=rho_first.mean(), rho_first_rating_median=np.median(rho_first))
    return row, worst.assign(dataset=name)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results", "movielens"))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    rows, worst = [], []
    for z in ("ml-1m.zip", "ml-20m.zip", "ml-25m.zip", "ml-32m.zip"):
        p = os.path.join(a.data, z)
        if not os.path.exists(p):
            continue
        r, m = load(p)
        row, w = check(z[:-4], r, m)
        rows.append(row)
        worst.append(w)
        print(row, flush=True)
    if not rows:
        raise SystemExit("no MovieLens archive found")
    pd.DataFrame(rows).to_csv(os.path.join(a.out, "exp_S_movielens_rule.csv"), index=False)
    pd.concat(worst).to_csv(os.path.join(a.out, "exp_S_movielens_violations.csv"), index=False)


if __name__ == "__main__":
    main()
