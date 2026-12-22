#!/usr/bin/env python3
"""
Fixes 1 and 3 for the FluSight analysis.

Fix 1 -- score each forecast ITEM on its achievable support.
    The hub's categorical Brier averages squared errors over (item, category)
    rows.  Every item has exactly five rows, so that average is the item-level
    multi-category Brier divided by five.  The original analysis removed the
    determined rows and re-averaged over the rest; that changes the
    denominator, so most of the measured "inflation" was the share of rows
    removed.  Here every score is an item-level quantity on the same items:

      BS_rep(i)  = sum over all 5 categories (p_c - o_c)^2            (as published)
      BS_sup(i)  = sum over feasible c (q_c - o_c)^2,  q = p restricted to the
                   feasible categories and renormalised                (achievable support)

    The difference is team-specific: it is driven by how much probability the
    team put on categories that could not occur.

    Horizon analysis: the number of feasible categories grows less available
    with horizon, so a 5-category score at h=3 is often a 3- or 4-category
    problem.  We compare skill against a reference that knows the support
    (uniform over feasible categories) with skill against a reference that does
    not (uniform over all five), per horizon, with a block bootstrap over weeks.

Fix 3 -- reconcile with the hub's published categorical report.
    The report's evaluation window is recovered by item counts (as before);
    candidate metric definitions are then compared against the published
    numbers, and the oracle-output.csv snapshot that was live on the report
    date is identified from the hub's git history.

Usage:
    python flusight_support.py --hub ../../data/FluSight-forecast-hub --out ../results
"""
import argparse
import itertools
import json
import os
import re
import subprocess
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from flusight_analysis import (CATS, annotate_determined, balanced_panel,  # noqa: E402
                               load_forecasts, load_reference, verify_determined)

BASELINE = "FluSight-baseline_cat"


# --------------------------------------------------------------------------
def build_items(J):
    """One row per (model, item) with 5-category probability and outcome arrays."""
    J = J[J.output_type_id.isin(CATS)].copy()
    J["c"] = J.output_type_id.map({c: k for k, c in enumerate(CATS)})
    # determined = category impossible for this item (label fixed at 0)
    J["imp"] = J["det_both"].astype(bool)
    piv = lambda col: J.pivot_table(index=["model", "item"], columns="c",
                                    values=col, aggfunc="first")
    P = piv("value")
    O = piv("oracle_value")
    I = piv("imp")
    ok = P.notna().all(1) & O.notna().all(1) & I.notna().all(1)
    P, O, I = P[ok], O[ok], I[ok].astype(bool)
    meta = J.drop_duplicates(["model", "item"]).set_index(["model", "item"])[
        ["reference_date", "location", "horizon"]].loc[P.index]
    return P.values.astype(float), O.values.astype(float), I.values, meta.reset_index()


def item_scores(P, O, I):
    """Per-item reported Brier, achievable-support Brier, and impossible mass."""
    bs_rep = ((P - O) ** 2).sum(1)
    feas = ~I
    pf = np.where(feas, P, 0.0)
    s = pf.sum(1, keepdims=True)
    n_feas = feas.sum(1, keepdims=True)
    # all mass on impossible categories: fall back to uniform over the feasible set
    q = np.where(s > 0, pf / np.where(s > 0, s, 1.0), feas / n_feas)
    bs_sup = (np.where(feas, (q - O) ** 2, 0.0)).sum(1)
    mass_imp = np.where(I, P, 0.0).sum(1)
    # ranked probability score as the hub defines it: (1/4) sum (F_hat - F)^2
    rps = ((np.cumsum(P, 1) - np.cumsum(O, 1)) ** 2).sum(1) / 4
    # references
    u5 = np.full_like(P, 0.2)
    bs_u5 = ((u5 - O) ** 2).sum(1)
    uf = feas / n_feas
    bs_uf = (np.where(feas, (uf - O) ** 2, 0.0)).sum(1)
    if not np.allclose(O.sum(1), 1.0):
        raise AssertionError("each item must have exactly one observed category")
    if (O * I).sum() != 0:
        raise AssertionError("an impossible category was observed")
    return dict(bs_rep=bs_rep, bs_sup=bs_sup, mass_imp=mass_imp, rps=rps,
                all_imp=(s[:, 0] == 0), n_feas=n_feas[:, 0],
                bs_u5=bs_u5, bs_uf=bs_uf)


# --------------------------------------------------------------------------
def team_table(D, models):
    g = D.groupby("model")
    t = pd.DataFrame({
        "items": g.size(),
        "BS_rep": g.bs_rep.mean(),
        "BS_sup": g.bs_sup.mean(),
        "mass_imp_mean": g.mass_imp.mean(),
        "items_with_imp_mass": g.apply(lambda d: (d.mass_imp > 0).mean()),
        "all_mass_imp_items": g.all_imp.sum(),
    }).loc[models]
    t["delta"] = t.BS_rep - t.BS_sup
    t["delta_rel"] = t.delta / t.BS_sup
    t["rank_rep"] = t.BS_rep.rank().astype(int)
    t["rank_sup"] = t.BS_sup.rank().astype(int)
    return t


def horizon_table(D, models):
    rows = []
    for (m, h), d in D.groupby(["model", "horizon"]):
        if m not in models:
            continue
        rows.append({
            "model": m, "horizon": h, "items": len(d),
            "share_items_reduced_support": (d.n_feas < 5).mean(),
            "mean_feasible_categories": d.n_feas.mean(),
            "BS_rep": d.bs_rep.mean(), "BS_sup": d.bs_sup.mean(),
            "skill_vs_uniform5": 1 - d.bs_rep.mean() / d.bs_u5.mean(),
            "skill_vs_uniform_feasible": 1 - d.bs_sup.mean() / d.bs_uf.mean(),
        })
    return pd.DataFrame(rows)


def horizon_bootstrap(D, models, B=2000, seed=7):
    """Block bootstrap over reference weeks: slope of skill vs horizon, both
    references, and their difference, for every team."""
    weeks = np.array(sorted(D.reference_date.unique()))
    K = len(weeks)
    wk_index = {w: k for k, w in enumerate(weeks)}
    D = D.assign(wk=D.reference_date.map(wk_index))
    # sums per (model, horizon, week)
    agg = D.groupby(["model", "horizon", "wk"])[
        ["bs_rep", "bs_sup", "bs_u5", "bs_uf"]].sum()
    cnt = D.groupby(["model", "horizon", "wk"]).size()
    H = sorted(D.horizon.unique())
    rng = np.random.default_rng(seed)
    out = []
    for m in models:
        arr = {}
        for col in ["bs_rep", "bs_sup", "bs_u5", "bs_uf"]:
            arr[col] = np.zeros((len(H), K))
            for a, h in enumerate(H):
                try:
                    s = agg.loc[(m, h)][col]
                except KeyError:
                    continue
                arr[col][a, s.index.values] = s.values

        def slopes(idx):
            tot = {c: arr[c][:, idx].sum(1) for c in arr}
            s5 = 1 - tot["bs_rep"] / tot["bs_u5"]
            sf = 1 - tot["bs_sup"] / tot["bs_uf"]
            x = np.array(H, float)
            b5 = np.polyfit(x, s5, 1)[0]
            bf = np.polyfit(x, sf, 1)[0]
            return b5, bf, s5, sf

        b5, bf, s5, sf = slopes(np.arange(K))
        draws = [slopes(rng.integers(0, K, K)) for _ in range(B)]
        bs = np.array([d[:2] for d in draws])
        S5 = np.array([d[2] for d in draws])
        SF = np.array([d[3] for d in draws])
        diff = bs[:, 1] - bs[:, 0]
        ci = {}
        for k, h in enumerate(H):
            ci[f"skill5_h{h}_lo"] = np.percentile(S5[:, k], 2.5)
            ci[f"skill5_h{h}_hi"] = np.percentile(S5[:, k], 97.5)
            ci[f"skillF_h{h}_lo"] = np.percentile(SF[:, k], 2.5)
            ci[f"skillF_h{h}_hi"] = np.percentile(SF[:, k], 97.5)
            # share of resamples where the two references disagree on the sign
            ci[f"sign_flip_h{h}"] = np.mean(np.sign(S5[:, k]) != np.sign(SF[:, k]))
        out.append({
            "model": m,
            "slope_skill_uniform5": b5, "slope_skill_uniform_feasible": bf,
            "slope_diff": bf - b5,
            "slope_diff_lo": np.percentile(diff, 2.5),
            "slope_diff_hi": np.percentile(diff, 97.5),
            **{f"skill5_h{h}": v for h, v in zip(H, s5)},
            **{f"skillF_h{h}": v for h, v in zip(H, sf)},
            **ci,
        })
    return pd.DataFrame(out)


# --------------------------------------------------------------------------
def published_report(hub):
    """Parse the report's tables BY HEADER.

    The report holds an RPS table first and a Brier table second.  The original
    script read the first `"data"` block, i.e. the RPS table, and compared it
    with a Brier score; that is the source of the "near-constant 0.024 offset".
    """
    rep = sorted(f for f in os.listdir(f"{hub}/reports")
                 if "Categorical_eval" in f and f.endswith(".html"))
    if not rep:
        return None, None, None
    name = rep[-1]
    h = open(f"{hub}/reports/{name}", encoding="utf-8", errors="ignore").read()
    tables = {}
    for b in re.findall(r'<script type="application/json"[^>]*>(.*?)</script>', h, re.S):
        try:
            x = json.loads(b).get("x", {})
        except Exception:
            continue
        if not isinstance(x, dict) or "data" not in x or "container" not in x:
            continue
        heads = re.findall(r"<th[^>]*>(.*?)</th>", x["container"])
        kind = "brier" if "Average Brier score" in heads else (
            "rps" if "Average RPS" in heads else None)
        if kind and kind not in tables:          # first occurrence = recent window
            d = x["data"]
            tables[kind] = pd.DataFrame({
                "model": d[0], "n_pub": [int(str(v).strip()) for v in d[1]],
                f"{kind}_pub": [float(str(v).strip()) for v in d[2]]})
    pub = tables["brier"].merge(tables["rps"], on=["model", "n_pub"])
    first_block = json.loads(re.findall(r'"data"\s*:\s*(\[\[.*?\]\])\s*,', h, re.S)[0])
    first_is = "rps" if [float(v) for v in first_block[2]] == list(tables["rps"].rps_pub) \
        else "brier"
    return name, pub, first_is


def oracle_snapshot(hub, report_name):
    """Commit of oracle-output.csv live on the report date."""
    m = re.search(r"(\d{4}-\d{2}-\d{2})", report_name)
    date = m.group(1)
    git = os.environ.get("GIT", "git")
    log = subprocess.run([git, "-C", hub, "log", "--format=%H %cI",
                          f"--until={date} 23:59:59", "-n", "1", "--",
                          "target-data/oracle-output.csv"],
                         capture_output=True, text=True, check=True).stdout.split()
    head = subprocess.run([git, "-C", hub, "log", "--format=%H %cI", "-n", "1", "--",
                           "target-data/oracle-output.csv"],
                          capture_output=True, text=True, check=True).stdout.split()
    return date, log, head


def reconcile(hub, J, D, pub):
    """Recover the window by item counts; compare metric definitions."""
    J = J.copy()
    J["target_end_date"] = J.reference_date + pd.to_timedelta(J.horizon * 7, unit="D")
    D = D.copy()
    D["target_end_date"] = D.reference_date + pd.to_timedelta(D.horizon * 7, unit="D")
    best = None
    # the report covers the current season (collection began 2026-10-07)
    J = J[J.reference_date >= "2026-09-01"]
    D = D[D.reference_date >= "2026-09-01"]
    starts = sorted(J.reference_date.unique())
    ends = sorted(J.target_end_date.unique())
    for s in starts:
        for e in ends:
            if e < s:
                continue
            W = J[(J.reference_date >= s) & (J.target_end_date <= e)]
            if not len(W):
                continue
            n = W.groupby("model").item.nunique()
            m = pub.merge(n.rename("n"), left_on="model", right_index=True)
            nm = int((m.n == m.n_pub).sum())
            if best is None or nm > best[0]:
                best = (nm, s, e, len(m))
    nm, s, e, nmod = best
    W = J[(J.reference_date >= s) & (J.target_end_date <= e)]
    Wd = D[(D.reference_date >= s) & (D.target_end_date <= e)]
    # report convention: average over horizons within location, then over
    # locations (equal to the item mean on a complete grid; computed both ways)
    def loc_avg(col):
        return Wd.groupby(["model", "location", "horizon"])[col].mean() \
                 .groupby(["model", "location"]).mean().groupby("model").mean()
    cand = pd.DataFrame({
        "row_mean": W.groupby("model").sq.mean(),             # original script
        "brier_item": Wd.groupby("model").bs_rep.mean(),      # formula as printed
        "brier_locavg": loc_avg("bs_rep"),
        # the numbers the report prints are the multi-category Brier halved
        # (range [0,1]); the printed formula omits the 1/2
        "brier_item_half": Wd.groupby("model").bs_rep.mean() / 2,
        "rps_item": Wd.groupby("model").rps.mean(),
        "rps_locavg": loc_avg("rps"),
        "n": W.groupby("model").item.nunique(),
    })
    m = pub.merge(cand, left_on="model", right_index=True)
    stats = {}
    for c, ref in [("row_mean", "rps_pub"),        # what the original compared
                   ("row_mean", "brier_pub"),
                   ("brier_item", "brier_pub"), ("brier_locavg", "brier_pub"),
                   ("brier_item_half", "brier_pub"),
                   ("rps_item", "rps_pub"), ("rps_locavg", "rps_pub")]:
        d = m[c] - m[ref]
        # the report rounds to 2 decimals: a match is |diff| <= 0.005
        stats[f"{c}_vs_{ref}"] = {
            "mean_diff": d.mean(), "max_abs_diff": d.abs().max(),
            "within_rounding": int((m[c].round(2) == m[ref].round(2)).sum()),
            "n": len(m),
            "spearman": m[c].rank().corr(m[ref].rank())}
    return {"window_start": str(s.date()), "window_end": str(e.date()),
            "count_match": nm, "n_models": nmod}, m, stats


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--bootstrap", type=int, default=2000)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    loc, adm, orc = load_reference(a.hub)
    rc = annotate_determined(loc, adm, orc)
    verify_determined(rc)
    F = load_forecasts(a.hub)
    key = ["reference_date", "location", "horizon", "output_type_id"]
    J = F.merge(rc[key + ["oracle_value", "det_ld", "det_both"]], on=key, how="inner")
    J["sq"] = (J.value - J.oracle_value) ** 2
    J["item"] = (J.reference_date.astype(str) + "|" + J.location + "|"
                 + J.horizon.astype(str))
    print(f"{len(J):,} joined rows, {J.model.nunique()} models")

    P, O, I, meta = build_items(J)
    sc = item_scores(P, O, I)
    D = meta.assign(**sc)
    print(f"{len(D):,} complete (model, item) forecasts")

    # ---- fix 3 first: does our metric reproduce the published report? ----
    rep = published_report(a.hub)
    recon = None
    if rep[0]:
        name, pub, first_is = rep
        date, snap, head = oracle_snapshot(a.hub, name)
        info, m, stats = reconcile(a.hub, J, D, pub)
        print(f"\n=== FIX 3: reconciliation with {name} ===")
        print(f"  first data table in the report is the {first_is.upper()} table")
        print(f"  oracle-output.csv live on {date}: {snap}")
        print(f"  oracle-output.csv used here (HEAD): {head}")
        print(f"  same snapshot: {snap[:1] == head[:1]}")
        print(f"  window {info}")
        for k, v in stats.items():
            print(f"  {k:<26} mean diff {v['mean_diff']:+.4f}  "
                  f"max|diff| {v['max_abs_diff']:.4f}  "
                  f"equal at 2dp {v['within_rounding']}/{v['n']}  "
                  f"spearman {v['spearman']:.3f}")
        m.to_csv(f"{a.out}/exp_fix3_reconcile.csv", index=False)
        recon = {"report": name, "snapshot_on_report_date": snap,
                 "snapshot_used": head, **info,
                 **{f"{k}_{s}": v[s] for k, v in stats.items() for s in v}}
        with open(f"{a.out}/exp_fix3_reconcile.json", "w") as fh:
            json.dump(recon, fh, indent=2, default=str)

    # ---- fix 1: balanced panel, item-level scores ----
    models, common = balanced_panel(J)
    Dp = D[D.model.isin(models) & D.item.isin(common)].copy()
    full = Dp.groupby("model").item.nunique()
    keep = set.intersection(*[set(Dp.loc[Dp.model == mm, "item"]) for mm in models])
    Dp = Dp[Dp.item.isin(keep)]
    print(f"\n=== FIX 1: {len(models)} teams x {len(keep):,} identical items ===")
    T = team_table(Dp, models)
    print(T.round(4).to_string())
    T.to_csv(f"{a.out}/exp_fix1_team.csv")
    print(f"  ranking identical under both scores: "
          f"{bool((T.rank_rep == T.rank_sup).all())}")

    Ht = horizon_table(Dp, models)
    Ht.to_csv(f"{a.out}/exp_fix1_horizon.csv", index=False)
    print("\n  horizon structure (first team):")
    print(Ht[Ht.model == models[0]].round(4).to_string(index=False))

    Hb = horizon_bootstrap(Dp, models, B=a.bootstrap)
    Hb.to_csv(f"{a.out}/exp_fix1_horizon_slopes.csv", index=False)
    print("\n  skill-vs-horizon slope: uniform-5 reference vs feasible-support reference")
    print(Hb[["model", "slope_skill_uniform5", "slope_skill_uniform_feasible",
              "slope_diff", "slope_diff_lo", "slope_diff_hi"]].round(4).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
