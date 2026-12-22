"""Prediction-free certificates for the Prophet Arena leaderboard (arXiv 2510.17638v2, Table 6).

Inputs: the per-market settlement audit (prophet_settled_audit.py) and the published Brier
scores (results/prophet/prophet_table6_published.csv, transcribed from Table 6; 1,367 events
resolved before 2025-10-11).  The benchmark's Brier averages squared errors within an event
and then over events, so the determined weight is the event-weighted share of markets that
had settled before the snapshot:  rho = (1/n) sum_i d_i / m_i.  Per-unit Brier lies in [0, 1],
so with w = 1 - rho (eq. blend) the identified set of each model's Brier on the open markets is
[(M - rho)/(1 - rho), M/(1 - rho)] and a pair is ordered by its published scores iff
|dM| > rho.  Published scores are rounded to 3 decimals, so a true gap lies within 0.001 of the
printed gap; both the printed and the rounding-safe verdicts are reported.

The settled share is measured on the public Prophet-Arena-Subset-3000, not on the 1,367
leaderboard events (whose per-event data are not public); the snapshot is each event's FIRST
pre-close submission, so later forecasts face at least as many settled markets.

    python -I prophet_certify.py --units results/prophet/exp_Q_prophet_units.csv
        --table results/prophet/prophet_table6_published.csv --out results/prophet
"""
import argparse
import itertools
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import certify  # noqa: E402


def rho_event(u, col):
    g = u.groupby("event_ticker").agg(d=(col, "sum"), m=("m_event", "first"))
    return g.d / g.m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--units", required=True)
    ap.add_argument("--table", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=4000)
    ap.add_argument("--cutoff", default="2025-10-11")
    a = ap.parse_args()
    u = pd.read_csv(a.units)
    for col in ("snapshot", "event_close", "close_time", "settlement_ts"):
        u[col] = pd.to_datetime(u[col], utc=True, format="ISO8601")
    cut = pd.Timestamp(a.cutoff, tz="UTC")
    rng = np.random.default_rng(0)
    rows = []
    slices = {"all": u, "paper window": u[u.event_close < cut]}
    for name, v in slices.items():
        for col in ("settled_before", "closed_before"):
            r = rho_event(v, col).to_numpy()
            bs = np.array([r[rng.integers(0, len(r), len(r))].mean() for _ in range(a.boot)])
            rows.append(dict(slice=name, rule=col, events=len(r), rho=r.mean(),
                             rho_lo=np.quantile(bs, 0.025), rho_hi=np.quantile(bs, 0.975),
                             events_with_any=int((r > 0).sum())))
    R = pd.DataFrame(rows)
    R.to_csv(os.path.join(a.out, "exp_Q_prophet_rho.csv"), index=False)
    print(R.to_string(index=False))

    T = pd.read_csv(a.table)
    scores = dict(zip(T.model, T.brier))
    names = list(scores)
    out = []
    for _, r in R[R.rule == "settled_before"].iterrows():
        for tag, rho in (("rho", r.rho), ("rho_lo", r.rho_lo)):
            w = 1 - rho
            n_pairs = n_cert = n_cert_safe = n_unc_safe = 0
            for i, j in itertools.combinations(names, 2):
                d = abs(scores[i] - scores[j])
                n_pairs += 1
                n_cert += certify.pair_certified(scores[i], scores[j], w, w)
                n_cert_safe += d - 0.001 > rho
                n_unc_safe += d + 0.001 <= rho
            pw = certify.possible_winners(scores, w, higher_is_better=False)
            mk = scores["Market Baseline"]
            vs_market = sum(certify.pair_certified(scores[n], mk, w, w) for n in names
                            if n != "Market Baseline")
            out.append(dict(slice=r.slice, rho_used=tag, rho=rho, pairs=n_pairs,
                            certified=n_cert, certified_rounding_safe=int(n_cert_safe),
                            uncertified_rounding_safe=int(n_unc_safe),
                            possible_winners=len(pw), winners=";".join(pw),
                            ordered_vs_market=vs_market))
    C = pd.DataFrame(out)
    C.to_csv(os.path.join(a.out, "exp_Q_prophet_certificates.csv"), index=False)
    with pd.option_context("display.width", 250, "display.max_colwidth", 120):
        print(C.to_string(index=False))

    # The market baseline is the one forecaster whose every prediction is public (the snapshot's
    # ask, as in the released evaluator), so its score on the determined block is observed:
    # reported Brier = (1 - rho) * open-market Brier + rho * determined-block Brier (event weights).
    u["p_mkt"] = u.yes_ask / 100.0
    u["se"] = (u.p_mkt - u.outcome) ** 2
    m_rows = []
    for name, v in {"all": u, "paper window": u[u.event_close < cut]}.items():
        for filt in (False, True):
            x = v[v.event_liquid] if filt else v
            ev = x.groupby("event_ticker")
            m = ev.m_event.first()
            rep = (ev.se.sum() / m).mean()                    # the evaluator's per-event mean
            det_w = (x.settled_before / x.m_event)
            rho_ = float(det_w.groupby(x.event_ticker).sum().mean())
            R = float((x.se * det_w).groupby(x.event_ticker).sum().mean() / rho_) if rho_ else np.nan
            H = (rep - rho_ * R) / (1 - rho_) if rho_ else rep
            m_rows.append(dict(slice=name, liquidity_filter=filt, events=int(x.event_ticker.nunique()),
                               markets=len(x), markets_per_event=len(x) / x.event_ticker.nunique(),
                               rho=rho_, market_brier_reported=rep, market_brier_on_determined=R,
                               market_brier_open=H, penalty_rho_times_R=rho_ * (R if rho_ else 0.0)))
    Mk = pd.DataFrame(m_rows)
    Mk.to_csv(os.path.join(a.out, "exp_Q_prophet_market.csv"), index=False)
    with pd.option_context("display.width", 250):
        print(Mk.to_string(index=False))


if __name__ == "__main__":
    main()
