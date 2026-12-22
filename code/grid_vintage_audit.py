#!/usr/bin/env python3
"""Timing audit of the electricity-share rule (rev. 4): Category I or II?

Rule (protocol/protocol.json): Y = 1[outc > g * base] with shares in [0, 1], where base is the
mean share over the 3 years ending at origin t and outc the mean over t+1..t+3. A unit with
g * base >= 1 cannot be positive (outc <= 1): it is determined. With FINAL data this is exact.
The timing question is whether the membership a forecaster could compute at origin t, from the
data AS FIRST PUBLISHED, agrees with the final membership.

Vintages: every version of owid-energy-data.csv in the git history of github.com/owid/energy-data
(first version 2020-09). The real-time baseline of (series s, origin t) uses the shares of
t-2, t-1, t in the version that introduced data year t. Auditable units: (s, t) present in that
version, which must postdate the first version (2020-09). Years already in the first version, and
series that entered the file later with back-filled history, cannot be audited and are excluded. Units: (series, origin) with complete final windows and final base >= 0.02 (the
lowest protocol floor). Reported per growth factor g in {1.10, 1.25, 1.50}: memberships under
final vs real-time data, disagreements, and real-time counterexamples (flagged in real time,
outcome positive on final data), with Clopper-Pearson 95% upper bounds.

Usage: python -I grid_vintage_audit.py --repo <energy-data clone (blobless)> --git <git.exe>
                                       --energy <final owid-energy-data.csv> --cache <dir> --out results
"""
import argparse
import io
import os
import subprocess

import numpy as np
import pandas as pd
from scipy.stats import beta

SOURCES = ["coal", "gas", "hydro", "nuclear", "oil", "solar", "wind", "biofuel"]
GROWTH = [1.10, 1.25, 1.50]
FLOOR = 0.02


def cp_upper(k, n, alpha=0.05):
    return 1.0 if n == 0 or k >= n else float(beta.ppf(1 - alpha, k + 1, n - k))


def long_shares(e):
    e = e[e.iso_code.notna() & ~e.iso_code.astype(str).str.startswith("OWID")]
    rows = []
    for s in SOURCES:
        c = f"{s}_share_elec"
        if c not in e.columns:
            continue
        d = e[["country", "year", c]].dropna().rename(columns={c: "f"})
        d["series"] = d.country + "|" + s
        d["f"] = d.f / 100.0
        rows.append(d[["series", "year", "f"]])
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame(columns=["series", "year", "f"])


def vintages(repo, git, cache):
    os.makedirs(cache, exist_ok=True)
    log = subprocess.run([git, "-C", repo, "log", "--reverse", "--format=%H %cI", "--",
                          "owid-energy-data.csv"], capture_output=True, text=True, check=True).stdout.split("\n")
    out = []
    for line in filter(None, log):
        h, date = line.split()
        f = os.path.join(cache, f"{date[:10]}_{h[:10]}.parquet")
        if not os.path.exists(f):
            raw = subprocess.run([git, "-C", repo, "show", f"{h}:owid-energy-data.csv"],
                                 capture_output=True, check=True).stdout
            e = pd.read_csv(io.BytesIO(raw), low_memory=False)
            keep = [c for c in ["country", "iso_code", "year"] + [f"{s}_share_elec" for s in SOURCES] if c in e.columns]
            e[keep].to_parquet(f)
        out.append((date[:10], h, long_shares(pd.read_parquet(f))))
        print(date[:10], h[:10], "rows", len(out[-1][2]), "max year", out[-1][2].year.max() if len(out[-1][2]) else None,
              flush=True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--git", required=True)
    ap.add_argument("--energy", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    V = vintages(a.repo, a.git, a.cache)
    final = long_shares(pd.read_csv(a.energy, low_memory=False))
    fin = final.set_index(["series", "year"]).f
    # first version containing (series, year)
    first = {}
    for k, (date, h, d) in enumerate(V):
        for key in zip(d.series, d.year):
            first.setdefault(key, k)
    vals = [d.set_index(["series", "year"]).f for _, _, d in V]
    # the version that introduced data year t at all (any series). A (series, t) value is a
    # genuine first publication only if it appeared in that version: series added to the file
    # later arrive with back-filled history, which is not real-time information.
    intro = {}
    for k, (_, _, d) in enumerate(V):
        for t in d.year.unique():
            intro.setdefault(int(t), k)
    rows = []
    for (s, t), k in first.items():
        if k == 0 or k != intro[int(t)]:             # before the repository, or back-filled later
            continue
        need_b = [(s, t - 2), (s, t - 1), (s, t)]
        need_o = [(s, t + 1), (s, t + 2), (s, t + 3)]
        if not all(x in fin.index for x in need_b + need_o):
            continue
        if not all(x in vals[k].index for x in need_b):
            continue
        base_f = float(np.mean([fin[x] for x in need_b]))
        if base_f < FLOOR:
            continue
        base_r = float(np.mean([vals[k][x] for x in need_b]))
        outc = float(np.mean([fin[x] for x in need_o]))
        rows.append(dict(series=s, origin=t, vintage=V[k][0], base_final=base_f, base_rt=base_r, outc=outc))
    U = pd.DataFrame(rows)
    U.to_csv(os.path.join(a.out, "exp_O_grid_vintage_units.csv"), index=False)
    print("auditable units", len(U), "origins", sorted(U.origin.unique()) if len(U) else [],
          "| median |base_rt - base_final|", float((U.base_rt - U.base_final).abs().median()) if len(U) else None)
    res = []
    for g in GROWTH:
        f = g * U.base_final >= 1 - 1e-12
        r = g * U.base_rt >= 1 - 1e-12
        y = U.outc > g * U.base_final
        cex = int((r & y).sum())
        res.append(dict(g=g, units=len(U), final_flag=int(f.sum()), rt_flag=int(r.sum()),
                        both=int((f & r).sum()), final_only=int((f & ~r).sum()), rt_only=int((r & ~f).sum()),
                        final_counterexamples=int((f & y).sum()), rt_counterexamples=cex,
                        rt_cex_cp95=cp_upper(cex, int(r.sum())),
                        disagree_cp95=cp_upper(int((f != r).sum()), len(U))))
    R = pd.DataFrame(res)
    R.to_csv(os.path.join(a.out, "exp_O_grid_vintage_audit.csv"), index=False)
    print(R.to_string(index=False))


if __name__ == "__main__":
    main()
