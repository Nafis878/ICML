"""Which Prophet Arena markets were already settled when the benchmark took its snapshot?

Prophet-Arena-Subset-3000 (Hugging Face, MIT) has one row per resolved Kalshi event, captured
"at its first pre-close submission".  Every outcome of the event is a binary market and the
benchmark's Brier averages the squared error over all of them.  A Kalshi market can close and
settle before its event does (for example, a "mention" market closes as soon as the word is
said).  Kalshi's public trade API (no key) reports each market's close_time and settlement_ts,
so membership in the determined set is exact and was public before the snapshot:

    determined  <=>  settlement_ts < snapshot_time        (strict)
    closed      <=>  close_time    < snapshot_time        (closed early, settlement pending)

No forecast is used.  Outputs per-market and per-event tables, with the benchmark's default
liquidity filter (skip an event if any market has yes_ask + no_ask > 1.03) evaluated from the
snapshot's own book.

    python -I prophet_settled_audit.py --csv subset_data_3000.csv --cache <dir> --out <results dir>
"""
import argparse
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

API = "https://api.elections.kalshi.com/trade-api/v2"


def get(url, tries=6):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "research-audit/1.0"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and k < tries - 1:
                time.sleep(5 * (k + 1))
                continue
            if e.code == 404:
                return {"markets": [], "cursor": ""}
            raise
        except (urllib.error.URLError, TimeoutError):
            if k < tries - 1:
                time.sleep(5 * (k + 1))
                continue
            raise


def markets_of(event, cache):
    path = os.path.join(cache, event + ".json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    out = []
    for base in ("/historical/markets", "/markets"):
        cursor = ""
        while True:
            q = {"event_ticker": event, "limit": 1000}
            if cursor:
                q["cursor"] = cursor
            js = get(API + base + "?" + urllib.parse.urlencode(q))
            out += js.get("markets", [])
            cursor = js.get("cursor") or ""
            time.sleep(0.25)
            if not cursor:
                break
        if out:
            break
    json.dump(out, open(path, "w", encoding="utf-8"))
    return out


def ts(s):
    return pd.Timestamp(s).tz_convert("UTC") if s else pd.NaT


def norm(s):
    return " ".join(str(s).split()).casefold()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max_spread", type=float, default=1.03)
    a = ap.parse_args()
    os.makedirs(a.cache, exist_ok=True)
    os.makedirs(a.out, exist_ok=True)
    d = pd.read_csv(a.csv)
    rows = []
    for i, ev in enumerate(d.itertuples()):
        mk = markets_of(ev.event_ticker, a.cache)
        names = json.loads(ev.markets)
        outcome = json.loads(ev.market_outcome)
        book = json.loads(ev.market_data)
        snap = ts(ev.snapshot_time)
        by = {}
        for m in mk:
            for key in (m.get("yes_sub_title"), m.get("subtitle"), m.get("no_sub_title")):
                if key:
                    by.setdefault(norm(key), m)
        ya = np.array([float(book[n]["yes_ask"]) / 100 for n in names])
        na = np.array([float(book[n]["no_ask"]) / 100 for n in names])
        liquid = bool(np.all(ya + na <= a.max_spread))
        for n in names:
            m = by.get(norm(n))
            r = dict(event_ticker=ev.event_ticker, category=ev.category, m_event=len(names),
                     market=n, outcome=outcome[n], snapshot=snap, event_close=ts(ev.close_time),
                     yes_bid=book[n].get("yes_bid"), yes_ask=book[n].get("yes_ask"),
                     no_ask=book[n].get("no_ask"), event_liquid=liquid, matched=m is not None)
            if m is not None:
                r.update(ticker=m.get("ticker"), result=m.get("result"),
                         close_time=ts(m.get("close_time")), settlement_ts=ts(m.get("settlement_ts")),
                         can_close_early=m.get("can_close_early"))
            rows.append(r)
        if (i + 1) % 250 == 0:
            print(i + 1, "events", flush=True)
    u = pd.DataFrame(rows)
    u["settled_before"] = u.matched & (u.settlement_ts < u.snapshot)
    u["closed_before"] = u.matched & (u.close_time < u.snapshot)
    u["result_agrees"] = np.where(u.matched, (u.result == "yes").astype(float) == u.outcome, np.nan)
    u["w"] = 1.0 / u.m_event
    u.to_csv(os.path.join(a.out, "exp_Q_prophet_units.csv"), index=False)

    def summ(v, tag):
        n_ev = v.event_ticker.nunique()
        W = v.w.sum()
        s = dict(scope=tag, events=n_ev, markets=len(v), matched=int(v.matched.sum()),
                 result_disagree=int((v.result_agrees == 0).sum()),
                 settled_before=int(v.settled_before.sum()), closed_before=int(v.closed_before.sum()),
                 settled_yes=int((v.settled_before & (v.outcome == 1)).sum()),
                 settled_no=int((v.settled_before & (v.outcome == 0)).sum()),
                 events_with_settled=int(v[v.settled_before].event_ticker.nunique()),
                 rho_unweighted=float(v.settled_before.mean()),
                 rho_event_weighted=float((v.w * v.settled_before).sum() / W),
                 rho_closed_event_weighted=float((v.w * v.closed_before).sum() / W))
        return s
    S = [summ(u, "all events"), summ(u[u.event_liquid], "default liquidity filter")]
    for c, g in u.groupby("category"):
        S.append(summ(g, "cat:" + c))
    S = pd.DataFrame(S)
    S.to_csv(os.path.join(a.out, "exp_Q_prophet_settled.csv"), index=False)
    with pd.option_context("display.width", 220, "display.max_columns", 30):
        print(S.to_string(index=False))


if __name__ == "__main__":
    main()
