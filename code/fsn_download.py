#!/usr/bin/env python3
"""Download the FluSight Network (FSN) component-model forecasts, 2010/11-2018/19,
keeping only the seasonal peak-intensity and peak-week bin rows, plus the truth file and
ILINet vintages from the Delphi epidata API (no key needed).

Usage: python -I fsn_download.py --out <data dir>
Source: https://github.com/FluSightNetwork/cdc-flusight-ensemble (public).
"""
import argparse
import gzip
import io
import json
import os
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

REPO = "FluSightNetwork/cdc-flusight-ensemble"
RAW = f"https://raw.githubusercontent.com/{REPO}/master/"
KEEP = {"Season peak percentage", "Season peak week"}
REGIONS = {"US National": "nat", **{f"HHS Region {k}": f"hhs{k}" for k in range(1, 11)}}


def get(url, tries=5):
    for t in range(tries):
        try:
            req = urllib.request.Request(url, headers={"Accept-Encoding": "gzip", "User-Agent": "research-client"})
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    b = gzip.decompress(b)
                return b
        except Exception:
            time.sleep(2 * (t + 1))
    raise RuntimeError(url)


def list_files():
    top = json.loads(get(f"https://api.github.com/repos/{REPO}/contents/model-forecasts"))
    sha = [d["sha"] for d in top if d["name"] == "component-models"][0]
    tree = json.loads(get(f"https://api.github.com/repos/{REPO}/git/trees/{sha}?recursive=1"))
    assert not tree.get("truncated"), "tree truncated"
    return [t["path"] for t in tree["tree"] if t["path"].endswith(".csv")]


CACHE = None


def fetch(path):
    model = path.split("/")[0]
    name = os.path.basename(path)
    cpath = os.path.join(CACHE, model, name.replace(".csv", ".parquet"))
    if os.path.exists(cpath):
        return pd.read_parquet(cpath)
    ew, yr = name.split("-")[0][2:], name.split("-")[1]
    d = pd.read_csv(io.BytesIO(get(RAW + "model-forecasts/component-models/" + path)))
    d.columns = [c.strip().lower() for c in d.columns]   # header case varies across files
    d = d.rename(columns={"location": "Location", "target": "Target", "type": "Type",
                          "bin_start_incl": "Bin_start_incl", "value": "Value"})
    need = {"Location", "Target", "Type", "Bin_start_incl", "Value"}
    if not need <= set(d.columns):
        print("SKIP unparseable header:", path, list(d.columns)[:8], flush=True)
        return pd.DataFrame(columns=["model", "year", "ew", "Location", "Target", "Bin_start_incl", "Value"])
    d = d[d.Target.isin(KEEP) & (d.Type.str.lower() == "bin")]
    d = d.assign(model=model, ew=int(ew), year=int(yr))
    d = d[["model", "year", "ew", "Location", "Target", "Bin_start_incl", "Value"]].copy()
    d["Bin_start_incl"] = d.Bin_start_incl.astype(str)
    os.makedirs(os.path.dirname(cpath), exist_ok=True)
    d.to_parquet(cpath)
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    global CACHE
    CACHE = os.path.join(a.out, "raw")
    files = list_files()
    print("files", len(files), flush=True)
    out = []
    with ThreadPoolExecutor(16) as ex:
        for k, d in enumerate(ex.map(fetch, files)):
            out.append(d)
            if k % 500 == 0:
                print(k, flush=True)
    F = pd.concat(out, ignore_index=True)
    F["Bin_start_incl"] = pd.to_numeric(F.Bin_start_incl, errors="coerce")
    F.to_parquet(os.path.join(a.out, "fsn_forecasts.parquet"))
    open(os.path.join(a.out, "target-multivals.csv"), "wb").write(get(RAW + "scores/target-multivals.csv"))
    # ILINet vintages: every (epiweek, issue) for each region and season
    rows = []
    for reg in REGIONS.values():
        for s in range(2010, 2019):
            url = (f"https://api.delphi.cmu.edu/epidata/fluview/?regions={reg}"
                   f"&epiweeks={s}30-{s + 1}25&issues={s}40-{s + 1}25")
            r = json.loads(get(url))
            assert r["result"] == 1, (reg, s, r.get("message"))
            rows += r["epidata"]
            time.sleep(0.3)
    pd.DataFrame(rows).to_parquet(os.path.join(a.out, "ilinet_vintages.parquet"))
    print("done", len(F), len(rows))


if __name__ == "__main__":
    main()
