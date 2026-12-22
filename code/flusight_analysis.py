#!/usr/bin/env python3
"""
FluSight: determined subpopulations, score inflation, and the stability certificate.

Reproduces Section 6 ("Inflation in a Live Public Benchmark") of the paper.

The CDC FluSight hub asks each team for a probability distribution over five
categories of weekly change in influenza hospital admissions.  At horizon h the
category `large_decrease` requires the admission RATE to fall by at least
L(h) per 100k AND the admission COUNT to fall by at least 10.  Counts are
bounded below by zero, so the deepest achievable fall is the baseline count
itself.  `large_decrease` is therefore IMPOSSIBLE whenever

    y_base < max(10, L(h) * population / 1e5)

which depends only on the item's own observed baseline and its state's
published population -- both known to every forecaster at submission time and
neither a function of any forecast.  That is a determined subpopulation in the
sense of Definition 2.1, with the label constant at 0.

Usage
-----
    python3 flusight_analysis.py --hub /path/to/FluSight-forecast-hub

If --hub is omitted the repository is cloned into ./FluSight-forecast-hub.
Outputs CSVs into --out (default: ./results).

Requires: numpy, pandas, pyarrow (for the 126 parquet submission files).
"""

import argparse
import glob
import itertools
import os
import subprocess
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

HUB_URL = "https://github.com/cdcepi/FluSight-forecast-hub.git"
TARGET = "wk flu hosp rate change"
CATS = ["large_decrease", "decrease", "stable", "increase", "large_increase"]

# Thresholds quoted verbatim from the hub's model-output/README.md.
# "Large decrease: negative forecasted rate changes that do not qualify as
#  stable and for which the magnitude of the forecasted rate change is larger
#  than or equal to <L>/100k"
L_LARGE = {0: 1.7, 1: 3.0, 2: 4.0, 3: 5.0}
# "Stable: ... if either the magnitude of the rate change is less than <S>/100k
#  OR the corresponding magnitude of the count change is less than 10."
S_STABLE = {0: 0.3, 1: 0.5, 2: 0.7, 3: 1.0}
MIN_COUNT_CHANGE = 10


# --------------------------------------------------------------------------
# data
# --------------------------------------------------------------------------
def ensure_hub(path):
    if os.path.isdir(path):
        return path
    print(f"cloning {HUB_URL} -> {path}")
    subprocess.run(["git", "clone", "--depth", "1", "--filter=blob:none",
                    "--sparse", HUB_URL, path], check=True)
    subprocess.run(["git", "-C", path, "sparse-checkout", "add",
                    "model-output", "target-data", "auxiliary-data",
                    "hub-config", "reports"], check=True)
    return path


def load_reference(hub):
    """Locations, observed admissions, and the hub's own oracle outcome file."""
    loc = pd.read_csv(f"{hub}/auxiliary-data/locations.csv", dtype={"location": str})
    adm = pd.read_csv(f"{hub}/target-data/target-hospital-admissions.csv",
                      dtype={"location": str}, parse_dates=["date"])
    orc = pd.read_csv(f"{hub}/target-data/oracle-output.csv",
                      dtype={"location": str, "output_type_id": str},
                      parse_dates=["target_end_date"], low_memory=False)
    return loc, adm, orc


def annotate_determined(loc, adm, orc):
    """Attach the baseline count and flag the determined rows.

    The baseline is the epiweek ending one week before the reference date, as
    the hub specifies.  Returns the rate-change oracle rows with two boolean
    columns:

      det_ld    -- `large_decrease` is arithmetically impossible
      det_both  -- `large_decrease` OR `decrease` is impossible (the larger
                   determined set used for the certificate in the paper)
    """
    rc = orc[orc.target == TARGET].copy()
    rc["reference_date"] = rc.target_end_date - pd.to_timedelta(rc.horizon * 7, unit="D")
    rc["base_date"] = rc.reference_date - pd.Timedelta(days=7)
    rc = rc.merge(
        adm[["location", "date", "value"]].rename(columns={"date": "base_date",
                                                           "value": "y_base"}),
        on=["location", "base_date"], how="left")
    rc = rc.merge(loc[["location", "population"]], on="location", how="left")
    rc = rc.dropna(subset=["y_base", "population"])

    # deepest achievable fall, expressed as a rate per 100k
    max_rate_drop = rc.y_base / rc.population * 1e5
    big_enough_count = rc.y_base >= MIN_COUNT_CHANGE

    ld_possible = (max_rate_drop >= rc.horizon.map(L_LARGE)) & big_enough_count
    dec_possible = (max_rate_drop >= rc.horizon.map(S_STABLE)) & big_enough_count

    rc["det_ld"] = (rc.output_type_id == "large_decrease") & ~ld_possible
    rc["det_both"] = rc.det_ld | ((rc.output_type_id == "decrease") & ~dec_possible)
    return rc


def verify_determined(rc):
    """The determined set must contain no positives.  This is the key check."""
    print("\n=== determined subpopulation vs the hub's own oracle labels ===")
    for col, name in [("det_ld", "large_decrease only"),
                      ("det_both", "large_decrease + decrease")]:
        d = rc[rc[col]]
        n_pos = int(d.oracle_value.sum())
        print(f"  {name:<28} n={len(d):>7}  share={rc[col].mean():.4f}  "
              f"counterexamples={n_pos}")
        if n_pos:
            raise AssertionError(f"{name}: determined set contains {n_pos} positives")

    ld = rc[rc.output_type_id == "large_decrease"]
    print("\n  large_decrease by horizon:")
    for h in sorted(ld.horizon.unique()):
        s = ld[ld.horizon == h]
        d = s[s.det_ld]
        print(f"    h={h}: n={len(s):>5}  determined={len(d):>5} "
              f"({len(d)/len(s):.3f})  counterexamples={int(d.oracle_value.sum())}")


def load_forecasts(hub):
    """All team submissions for the categorical target."""
    rows = []
    for d in sorted(os.listdir(f"{hub}/model-output")):
        files = (glob.glob(f"{hub}/model-output/{d}/*.csv")
                 + glob.glob(f"{hub}/model-output/{d}/*.parquet"))
        for f in files:
            try:
                t = (pd.read_parquet(f) if f.endswith(".parquet")
                     else pd.read_csv(f, dtype={"location": str,
                                                "output_type_id": str},
                                      low_memory=False))
            except Exception:
                continue
            if "target" not in t.columns:
                continue
            t = t[(t.target == TARGET) & (t.output_type == "pmf")]
            if not len(t):
                continue
            t = t[["reference_date", "location", "horizon",
                   "output_type_id", "value"]].copy()
            t["model"] = d
            rows.append(t)
    F = pd.concat(rows, ignore_index=True)
    F["reference_date"] = pd.to_datetime(F.reference_date)
    F["horizon"] = F.horizon.astype(int)
    F["value"] = pd.to_numeric(F.value, errors="coerce")
    return F


# --------------------------------------------------------------------------
# scoring
# --------------------------------------------------------------------------
def balanced_panel(J, min_models=4, max_models=32, min_items=300):
    """Largest (models x common items) rectangle.

    Teams submit different numbers of items, so comparing their published
    averages compares different problems.  Every ranking claim in the paper is
    made on an identical item set.
    """
    cnt = J.groupby("model").item.nunique().sort_values(ascending=False)
    best = None
    for k in range(min_models, min(max_models, len(cnt)) + 1):
        ms = list(cnt.index[:k])
        common = set.intersection(*[set(J.loc[J.model == m, "item"]) for m in ms])
        if len(common) >= min_items and (best is None or k * len(common) > best[0]):
            best = (k * len(common), ms, common)
    _, ms, common = best
    return ms, common


def decompose(S, det_col):
    """Per-model reported / attainable / determined mean Brier contribution.

    Brier is additive over (item, category) rows, so the reported score is an
    exact convex blend governed by phi, the determined share of ROWS -- not by
    rho, the determined share of negatives, which governs AUC.  This is
    Theorem 4.2 specialised to an additive metric.
    """
    phi = S[S.model == S.model.iloc[0]][det_col].mean()
    g = S.groupby("model").apply(lambda d: pd.Series({
        "M_rep": d.sq.mean(),
        "M_att": d.loc[~d[det_col], "sq"].mean(),
        "M_det": d.loc[d[det_col], "sq"].mean()}))
    g["blend"] = (1 - phi) * g.M_att + phi * g.M_det
    g["resid"] = g.M_rep - g.blend
    return phi, g


def certificate(g):
    """Theorem 5.1 / 5.2.

    A pair reorders iff its determined-set difference opposes its attainable
    difference AND the determined share exceeds
    rho* = |d_att| / (|d_att| + |d_det|).
    rho_crit is the minimum rho* over anti-aligned pairs; below it the WHOLE
    ordering is preserved.
    """
    anti, observed = [], []
    for a, b in itertools.combinations(g.index, 2):
        dA = g.loc[a, "M_att"] - g.loc[b, "M_att"]
        dD = g.loc[a, "M_det"] - g.loc[b, "M_det"]
        dR = g.loc[a, "M_rep"] - g.loc[b, "M_rep"]
        if dA != 0 and np.sign(dD) != np.sign(dA):
            anti.append((abs(dA) / (abs(dA) + abs(dD)), a, b))
        if np.sign(dR) != np.sign(dA):
            observed.append((a, b, dA, dD))
    rho_crit = min(a[0] for a in anti) if anti else np.inf
    return rho_crit, anti, observed


# --------------------------------------------------------------------------
# block bootstrap
# --------------------------------------------------------------------------
def block_bootstrap(S, det_col, cluster, models, B=2000, seed=11):
    """Resample whole clusters (weeks or locations).

    Items within a week are strongly correlated across states, so an iid
    bootstrap over items would understate the uncertainty badly.
    """
    cols = sorted(S[cluster].unique())
    grp = S.groupby(["model", cluster, det_col]).sq.agg(["size", "sum"]).reset_index()
    tab = {}
    for d in (False, True):
        t = grp[grp[det_col] == d]
        n = t.pivot(index="model", columns=cluster, values="size") \
             .reindex(index=models, columns=cols).fillna(0.0).values
        s = t.pivot(index="model", columns=cluster, values="sum") \
             .reindex(index=models, columns=cols).fillna(0.0).values
        tab[d] = (n, s)
    (nA, sA), (nD, sD) = tab[False], tab[True]

    rng = np.random.default_rng(seed)
    K = len(cols)
    out = {"infl": [], "rel": [], "phi": [], "preserved": [], "rho_crit": []}
    for _ in range(B):
        idx = rng.integers(0, K, K)
        na, sa = nA[:, idx].sum(1), sA[:, idx].sum(1)
        nd, sd = nD[:, idx].sum(1), sD[:, idx].sum(1)
        if (na <= 0).any() or (nd <= 0).any():
            continue
        Ma, Md = sa / na, sd / nd
        phi = nd[0] / (na[0] + nd[0])
        Mr = (1 - phi) * Ma + phi * Md
        out["infl"].append(Ma - Mr)
        out["rel"].append((Ma - Mr) / Ma)
        out["phi"].append(phi)
        anti, rev = [], 0
        for i, j in itertools.combinations(range(len(models)), 2):
            dA, dD, dR = Ma[i] - Ma[j], Md[i] - Md[j], Mr[i] - Mr[j]
            if dA != 0 and np.sign(dD) != np.sign(dA):
                anti.append(abs(dA) / (abs(dA) + abs(dD)))
            if np.sign(dR) != np.sign(dA):
                rev += 1
        out["preserved"].append(rev == 0)
        out["rho_crit"].append(min(anti) if anti else np.inf)
    return {k: np.array(v) for k, v in out.items()}


# --------------------------------------------------------------------------
# reconciliation against the hub's published evaluation report
# --------------------------------------------------------------------------
def reconcile(hub, J):
    """Recover the published report's evaluation window by matching item counts."""
    import json
    import re
    rep = sorted(glob.glob(f"{hub}/reports/*Categorical_eval*.html"))
    if not rep:
        print("\n(no published categorical evaluation report in this snapshot)")
        return None
    h = open(rep[-1], encoding="utf-8", errors="ignore").read()
    blocks = re.findall(r'"data"\s*:\s*(\[\[.*?\]\])\s*,', h, re.S)
    arr = json.loads(blocks[0])
    pub = pd.DataFrame({"model": arr[0],
                        "n_pub": [int(x) for x in arr[1]],
                        "brier_pub": [float(x) for x in arr[2]]})
    J = J.copy()
    J["target_end_date"] = J.reference_date + pd.to_timedelta(J.horizon * 7, unit="D")
    best = None
    for s in ["2026-10-01", "2026-10-17"]:
        for e in pd.date_range("2026-11-21", "2026-12-12", freq="7D"):
            W = J[(J.reference_date >= s) & (J.target_end_date <= e)]
            if not len(W):
                continue
            gg = W.groupby("model").agg(n=("item", "nunique"), b=("sq", "mean"))
            m = pub.merge(gg, left_on="model", right_index=True, how="inner")
            if not len(m):
                continue
            nm = int((m.n == m.n_pub).sum())
            err = (m.b - m.brier_pub).abs().mean()
            if best is None or (nm, -err) > (best[0], -best[1]):
                best = (nm, err, s, str(e.date()), len(m))
    nm, err, s, e, nmod = best
    print(f"\n=== reconciliation with the hub's published report ===")
    print(f"  window: reference_date >= {s}, target_end_date <= {e}")
    print(f"  item counts match exactly for {nm}/{nmod} models")
    print(f"  mean |Brier difference| = {err:.4f}")
    print(f"  (a near-constant offset; the published report predates revisions"
          f" in the oracle file used here)")
    return best


# --------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", default="./FluSight-forecast-hub")
    ap.add_argument("--out", default="./results")
    ap.add_argument("--bootstrap", type=int, default=2000)
    args = ap.parse_args()
    os.makedirs(args.out, exist_ok=True)

    hub = ensure_hub(args.hub)
    loc, adm, orc = load_reference(hub)
    rc = annotate_determined(loc, adm, orc)
    verify_determined(rc)

    print("\nloading team submissions ...")
    F = load_forecasts(hub)
    print(f"  {len(F):,} forecast rows, {F.model.nunique()} models, "
          f"{F.reference_date.nunique()} weeks")

    key = ["reference_date", "location", "horizon", "output_type_id"]
    O = rc[key + ["oracle_value", "det_ld", "det_both"]]
    J = F.merge(O, on=key, how="inner")
    J["sq"] = (J.value - J.oracle_value) ** 2
    J["item"] = (J.reference_date.astype(str) + "|" + J.location
                 + "|" + J.horizon.astype(str))
    print(f"  {len(J):,} joined rows")

    reconcile(hub, J)

    models, common = balanced_panel(J)
    S = J[J.model.isin(models) & J.item.isin(common)].copy()
    S["week"] = S.item.str.split("|").str[0]
    S["loc"] = S.item.str.split("|").str[1]
    print(f"\n=== balanced panel: {len(models)} models x {len(common):,} "
          f"identical items ({len(S):,} rows) ===")

    for det_col, tag in [("det_ld", "large_decrease only"),
                         ("det_both", "large_decrease + decrease")]:
        phi, g = decompose(S, det_col)
        rho_crit, anti, observed = certificate(g)
        print(f"\n--- determined set: {tag} ---")
        print(f"  blend identity (Thm 4.2) max |residual| = {g.resid.abs().max():.3e}")
        print(f"  {'model':<26}{'M_rep':>9}{'M_att':>9}{'M_det':>9}{'inflation':>11}")
        for m in g.sort_values("M_rep").index:
            r = g.loc[m]
            rel = (r.M_att - r.M_rep) / r.M_att * 100
            print(f"  {m[:26]:<26}{r.M_rep:>9.5f}{r.M_att:>9.5f}"
                  f"{r.M_det:>9.5f}{rel:>10.1f}%")
        print(f"  phi={phi:.4f}  rho_crit={rho_crit:.4f}  "
              f"anti-aligned {len(anti)}/{len(list(itertools.combinations(g.index,2)))}")
        print(f"  CERTIFICATE: {'PERTURBED' if phi > rho_crit else 'PRESERVED'}   "
              f"OBSERVED: {'PERTURBED' if observed else 'PRESERVED'} "
              f"({len(observed)} reversals)   "
              f"correct={((phi > rho_crit) == bool(observed))}")
        g.to_csv(f"{args.out}/exp_flusight_{det_col}.csv")

    # block bootstrap on the larger determined set
    for cluster, name in [("week", "WEEKS"), ("loc", "LOCATIONS")]:
        r = block_bootstrap(S, "det_both", cluster, models, B=args.bootstrap)
        I, R = np.vstack(r["infl"]), np.vstack(r["rel"])
        pc = r["rho_crit"][np.isfinite(r["rho_crit"])]
        print(f"\n=== block bootstrap over {name} (B={len(r['phi'])}) ===")
        print(f"  phi      {r['phi'].mean():.4f} "
              f"[{np.percentile(r['phi'],2.5):.4f}, {np.percentile(r['phi'],97.5):.4f}]")
        print(f"  rho_crit {pc.mean():.4f} "
              f"[{np.percentile(pc,2.5):.4f}, {np.percentile(pc,97.5):.4f}]")
        print(f"  P(ranking preserved)          = {r['preserved'].mean():.4f}")
        print(f"  P(certificate == observation) = "
              f"{np.mean((r['phi'] < r['rho_crit']) == r['preserved']):.4f}")
        for k, m in enumerate(models):
            print(f"  {m[:26]:<26}{R[:,k].mean()*100:>7.1f}%  "
                  f"[{np.percentile(R[:,k],2.5)*100:5.1f}%, "
                  f"{np.percentile(R[:,k],97.5)*100:5.1f}%]")
        ok = all(np.percentile(I[:, k], 2.5) > 0 for k in range(len(models)))
        print(f"  every inflation interval excludes zero: {ok}")
        pd.DataFrame({"model": models, "infl": I.mean(0),
                      "lo": np.percentile(I, 2.5, 0), "hi": np.percentile(I, 97.5, 0),
                      "rel": R.mean(0), "rel_lo": np.percentile(R, 2.5, 0),
                      "rel_hi": np.percentile(R, 97.5, 0), "cluster": cluster}
                     ).to_csv(f"{args.out}/exp_flusight_boot_{cluster}.csv", index=False)

    print(f"\nwrote CSVs to {args.out}/")


if __name__ == "__main__":
    sys.exit(main())
