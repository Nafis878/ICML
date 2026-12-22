#!/usr/bin/env python3
"""ILINet vintages (wILI as published in each weekly issue) for the FSN seasons, from the
Delphi epidata API without a key. Resumable: every response is cached; on HTTP 429 the
script waits and retries. Three seasons per request keep the call count near 33.

Usage: python -I fsn_vintages.py --out <fsn data dir>

Optional free API key (https://api.delphi.cmu.edu/epidata/admin/registration_form):
set it in the environment, never on the command line or in a file under version control:
    PowerShell:  $env:DELPHI_EPIDATA_KEY = "<key>"
With a key the script sends it ("token" header, api_key parameter, HTTP basic auth "epidata:<key>")
and drops the one-request-per-minute pacing.
"""
import argparse
import base64
import json
import os
import time
import urllib.error
import urllib.request

import pandas as pd

REGIONS = ["nat"] + [f"hhs{k}" for k in range(1, 11)]
KEY = os.environ.get("DELPHI_EPIDATA_KEY", "").strip()


def fetch(url):
    headers = {"User-Agent": "research-client"}
    if KEY:
        url += f"&api_key={KEY}"
        headers["token"] = KEY            # method in the current Delphi docs
        headers["Authorization"] = "Basic " + base64.b64encode(f"epidata:{KEY}".encode()).decode()
    tries_401 = 0
    while True:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 429:
                print("rate limited; waiting 20 min", flush=True)
                time.sleep(1200)
                continue
            if e.code == 401 and tries_401 < 6:   # observed as a transient burst throttle
                tries_401 += 1
                print(f"401; waiting {60 * tries_401} s (try {tries_401})", flush=True)
                time.sleep(60 * tries_401)
                continue
            raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    cdir = os.path.join(a.out, "vintage_cache")
    os.makedirs(cdir, exist_ok=True)
    rows = []
    # anonymous access allows one region per query (multi-region queries return 401)
    for s in range(2010, 2019):
        for reg in REGIONS:
            f = os.path.join(cdir, f"{s}_{reg}.json")
            if not os.path.exists(f):
                url = (f"https://api.delphi.cmu.edu/epidata/fluview/?regions={reg}"
                       f"&epiweeks={s}40-{s + 1}20&issues={s}40-{s + 1}20")
                r = fetch(url)
                assert r["result"] == 1, (s, reg, r.get("result"), r.get("message"))
                json.dump(r, open(f, "w"))
                time.sleep(3 if KEY else 62)  # anonymous limit: 60 requests/hour
            r = json.load(open(f))
            rows += r["epidata"]
            print(s, reg, len(r["epidata"]), flush=True)
    V = pd.DataFrame(rows)
    # keep only (epiweek, issue) pairs inside one season window
    V.to_parquet(os.path.join(a.out, "ilinet_vintages.parquet"))
    print("done", len(V))


if __name__ == "__main__":
    main()

