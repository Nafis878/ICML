#!/usr/bin/env python3
"""Experiment A: FluSight across seasons.

  A0  rule check: reconstruct the hub's oracle category from observed admissions
      under the current thresholds, per season (the README says 2023-24 used
      different thresholds), plus the threshold-free rule "baseline count < 10".
  A1  per-season balanced panels: item-level BS_rep vs BS_sup, ranking.
  A2  skill against uniform-5 vs uniform-on-support references, by horizon, with
      week-block AND location-block bootstraps; exact skill-gap decomposition.
  A3  alternative references: leave-one-season-out climatology, with and without
      support restriction; FluSight-baseline_cat as reference.
  A4  multiclass one-vs-rest AUC with class-specific determined negatives and the
      published-score certificate (binary and macro).
  A5  rule sensitivity: thresholds x {0.9, 1.1}, population x {0.95, 1.05},
      baseline lag 2 weeks; counterexamples and effect on the ensemble skill gap.

Usage: python flusight_seasons.py --hub <FluSight-forecast-hub> --out <results> [--cache <dir>]
"""
import argparse
import itertools
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flusight_analysis as fa  # noqa: E402
from flusight_support import build_items, horizon_bootstrap, item_scores  # noqa: E402
from supportaudit import certify, decompose, scoring  # noqa: E402

ENS = "FluSight-ensemble"
BASE = "FluSight-baseline_cat"
REF = "FluSight-equal_cat"


def season_of(d):
    d = pd.to_datetime(d)
    y = np.where(d.dt.month >= 8, d.dt.year, d.dt.year - 1)
    return pd.Series([f"{a}-{str(a + 1)[2:]}" for a in y], index=d.index)


# ---------------------------------------------------------------- A0
def classify(delta_count, delta_rate, h, L=fa.L_LARGE, S=fa.S_STABLE):
    Lh, Sh = h.map(L), h.map(S)
    stable = (delta_rate.abs() < Sh) | (delta_count.abs() < fa.MIN_COUNT_CHANGE)
    big = delta_rate.abs() >= Lh
    up = delta_rate > 0
    return np.select(
        [stable, up & big, up & ~big, ~up & ~big, ~up & big],
        ["stable", "large_increase", "increase", "decrease", "large_decrease"], default="?")


def rule_check(loc, adm, orc):
    rc = fa.annotate_determined(loc, adm, orc)
    obs = rc[rc.oracle_value == 1].copy()
    obs = obs.merge(adm[["location", "date", "value"]].rename(
        columns={"date": "target_end_date", "value": "y_tgt"}),
        on=["location", "target_end_date"], how="left").dropna(subset=["y_tgt"])
    dc = obs.y_tgt - obs.y_base
    dr = dc / obs.population * 1e5
    obs["recon"] = classify(dc, dr, obs.horizon)
    obs["season"] = season_of(obs.reference_date)
    out = obs.groupby("season").apply(lambda d: pd.Series({
        "items": len(d), "agree_current_rule": (d.recon == d.output_type_id).mean()}))
    # threshold-free rule: any decrease needs a fall of >= 10, impossible if y_base < 10
    rc["det_count"] = rc.output_type_id.isin(["large_decrease", "decrease"]) & (rc.y_base < 10)
    rc["season"] = season_of(rc.reference_date)
    s2 = rc.groupby("season").apply(lambda d: pd.Series({
        "rows": len(d),
        "det_full": int(d.det_both.sum()), "det_full_counterexamples": int(d[d.det_both].oracle_value.sum()),
        "det_count": int(d.det_count.sum()), "det_count_counterexamples": int(d[d.det_count].oracle_value.sum())}))
    return out.join(s2), rc


# ---------------------------------------------------------------- helpers
def items_frame(J):
    P, O, I, meta = build_items(J)
    sc = item_scores(P, O, I)
    D = meta.assign(**sc)
    for c in range(5):
        D[f"p{c}"] = P[:, c]
        D[f"i{c}"] = I[:, c]
    D["y"] = O.argmax(1)
    D["item"] = (D.reference_date.astype(str) + "|" + D.location + "|" + D.horizon.astype(str))
    return D


def panel(D, min_items=300):
    cnt = D.groupby("model").item.nunique().sort_values(ascending=False)
    best = None
    sets = {m: set(D.loc[D.model == m, "item"]) for m in cnt.index}
    for k in range(4, min(32, len(cnt)) + 1):
        ms = list(cnt.index[:k])
        common = set.intersection(*[sets[m] for m in ms])
        if len(common) >= min_items and (best is None or k * len(common) > best[0]):
            best = (k * len(common), ms, common)
    if best is None:
        return [], set()
    return best[1], best[2]


def team_rows(Dp, models, season):
    rows = []
    for m in models:
        d = Dp[Dp.model == m]
        rows.append(dict(season=season, model=m, items=len(d), BS_rep=d.bs_rep.mean(),
                         BS_sup=d.bs_sup.mean(), mass_imp=d.mass_imp.mean()))
    t = pd.DataFrame(rows)
    t["rank_rep"] = t.BS_rep.rank().astype(int)
    t["rank_sup"] = t.BS_sup.rank().astype(int)
    return t


def skill_decomp_rows(Dp, models, season):
    rows = []
    for m in models:
        for h, d in Dp[Dp.model == m].groupby("horizon"):
            r = scoring.skill_gap_decomposition(d.bs_rep, d.bs_sup, d.n_feas)
            rows.append(dict(season=season, model=m, horizon=h, **r,
                             share_of_reported=r["gap"] / r["S_hub"] if r["S_hub"] else np.nan))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- A3 climatology
def climatology(rc_all):
    """Per (location, horizon, season) leave-one-season-out category frequencies."""
    obs = rc_all[rc_all.oracle_value == 1][["location", "horizon", "season", "output_type_id"]]
    seasons = sorted(obs.season.unique())
    out = []
    for s in seasons:
        o = obs[obs.season != s]
        f = (o.groupby(["location", "horizon"]).output_type_id.value_counts()
             .unstack(fill_value=0).reindex(columns=fa.CATS, fill_value=0) + 0.5)
        f = f.div(f.sum(1), axis=0)
        f.columns = [f"c{k}" for k in range(5)]
        out.append(f.reset_index().assign(season=s))
    return pd.concat(out, ignore_index=True)


def reference_rows(Dp, models, clim, season):
    d = Dp.merge(clim, on=["location", "horizon", "season"], how="left")
    C = d[[f"c{k}" for k in range(5)]].values
    ok = ~np.isnan(C).any(1)
    d, C = d[ok], C[ok]
    O = np.eye(5)[d.y.values]
    I = d[[f"i{k}" for k in range(5)]].values.astype(bool)
    r = scoring.support_scores(C, O, I)
    d = d.assign(clim_rep=r["bs_rep"], clim_sup=r["bs_sup"])
    base = Dp[Dp.model == BASE].set_index("item")[["bs_rep", "bs_sup"]] if BASE in models else None
    rows = []
    for m in models:
        x = d[d.model == m]
        row = dict(season=season, model=m, items=len(x),
                   skill_unif5=1 - x.bs_rep.mean() / 0.8,
                   skill_unifF=1 - x.bs_sup.mean() / (1 - (1 / x.n_feas).mean()),
                   skill_clim_rep=1 - x.bs_rep.mean() / x.clim_rep.mean(),
                   skill_clim_sup=1 - x.bs_sup.mean() / x.clim_sup.mean())
        if base is not None and m != BASE:
            b = base.loc[x.item]
            row["skill_base_rep"] = 1 - x.bs_rep.mean() / b.bs_rep.mean()
            row["skill_base_sup"] = 1 - x.bs_sup.mean() / b.bs_sup.mean()
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- A4 OvR AUC
def ovr_rows(Dp, models, season):
    rows, macro = [], {}
    for m in models:
        d = Dp[Dp.model == m].sort_values("item")
        P = d[[f"p{k}" for k in range(5)]].values
        I = d[[f"i{k}" for k in range(5)]].values.astype(bool)
        res = decompose.ovr_blocks(P, d.y.values, I)
        lo, hi, rep, att = [], [], [], []
        for r in res:
            rows.append(dict(season=season, model=m, cls=fa.CATS[r["c"]], **{k: r[k] for k in ("rho", "A_rep", "A_att", "A_det")}))
            if np.isnan(r["A_rep"]):
                continue
            l, u = certify.interval(r["A_rep"], 1 - r["rho"])
            lo.append(l); hi.append(u); rep.append(r["A_rep"]); att.append(r["A_att"])
        macro[m] = dict(rep=np.mean(rep), att=np.mean(att), lo=np.mean(lo), hi=np.mean(hi))
    pairs = []
    T = pd.DataFrame(rows)
    for cls in ["large_decrease", "decrease"]:
        t = T[T.cls == cls].set_index("model")
        if t.rho.isna().all():
            continue
        rho = t.rho.iloc[0]
        for i, j in itertools.combinations(models, 2):
            dr = t.A_rep[i] - t.A_rep[j]
            da = t.A_att[i] - t.A_att[j]
            pairs.append(dict(season=season, metric=f"AUC[{cls}]", rho=rho, i=i, j=j, d_rep=dr, d_att=da,
                              certified=abs(dr) > rho, reordered=np.sign(dr) != np.sign(da)))
    for i, j in itertools.combinations(models, 2):
        a, b = macro[i], macro[j]
        dr, da = a["rep"] - b["rep"], a["att"] - b["att"]
        pairs.append(dict(season=season, metric="macro OvR AUC", rho=np.nan, i=i, j=j, d_rep=dr, d_att=da,
                          certified=bool(a["lo"] > b["hi"] or b["lo"] > a["hi"]),
                          reordered=np.sign(dr) != np.sign(da)))
    return T, pd.DataFrame(pairs)


# ---------------------------------------------------------------- A5 sensitivity
def sensitivity(loc, adm, orc, F, ens_items):
    rows = []
    variants = {"as specified": dict()}
    for f in (0.9, 1.1):
        variants[f"thresholds x{f}"] = dict(scale=f)
    for f in (0.95, 1.05):
        variants[f"population x{f}"] = dict(pop=f)
    variants["baseline lag 2 weeks"] = dict(lag=14)
    variants["count-only rule (y_base < 10)"] = dict(count_only=True)
    for name, v in variants.items():
        L = {h: x * v.get("scale", 1) for h, x in fa.L_LARGE.items()}
        S = {h: x * v.get("scale", 1) for h, x in fa.S_STABLE.items()}
        l2 = loc.copy()
        l2["population"] = l2.population * v.get("pop", 1)
        rc = orc[orc.target == fa.TARGET].copy()
        rc["reference_date"] = rc.target_end_date - pd.to_timedelta(rc.horizon * 7, unit="D")
        rc["base_date"] = rc.reference_date - pd.Timedelta(days=v.get("lag", 7))
        rc = rc.merge(adm[["location", "date", "value"]].rename(
            columns={"date": "base_date", "value": "y_base"}), on=["location", "base_date"], how="left")
        rc = rc.merge(l2[["location", "population"]], on="location", how="left").dropna(subset=["y_base", "population"])
        rate = rc.y_base / rc.population * 1e5
        big = rc.y_base >= fa.MIN_COUNT_CHANGE
        if v.get("count_only"):
            ldp, dep = big, big
        else:
            ldp = (rate >= rc.horizon.map(L)) & big
            dep = (rate >= rc.horizon.map(S)) & big
        rc["det"] = ((rc.output_type_id == "large_decrease") & ~ldp) | ((rc.output_type_id == "decrease") & ~dep)
        cex = int(rc[rc.det].oracle_value.sum())
        key = ["reference_date", "location", "horizon", "output_type_id"]
        J = F[F.model == ENS].merge(rc[key + ["oracle_value", "det"]], on=key, how="inner")
        J["det_both"] = J.det
        J["item"] = J.reference_date.astype(str) + "|" + J.location + "|" + J.horizon.astype(str)
        J = J[J.item.isin(ens_items)]
        if cex:
            # an unsafe rule: score only items where the flagged set is not contradicted
            bad = set(J.loc[J.det & (J.oracle_value == 1), "item"])
            J = J[~J.item.isin(bad)]
        P, O, I, meta = build_items(J)
        sc = item_scores(P, O, I)
        D = meta.assign(**sc)
        for h, d in D.groupby("horizon"):
            r = scoring.skill_gap_decomposition(d.bs_rep, d.bs_sup, d.n_feas)
            rows.append(dict(variant=name, counterexamples=cex, det_rows=int(rc.det.sum()),
                             horizon=h, items=len(d), S_hub=r["S_hub"], S_sup=r["S_sup"], gap=r["gap"]))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--cache", default=None)
    ap.add_argument("--B", type=int, default=2000)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    loc, adm, orc = fa.load_reference(a.hub)
    chk, rc = rule_check(loc, adm, orc)
    print("=== A0 rule check ===\n", chk.round(4).to_string())
    chk.to_csv(f"{a.out}/exp_A_rule_check.csv")

    cache = os.path.join(a.cache, "flusight_forecasts.parquet") if a.cache else None
    if cache and os.path.exists(cache):
        F = pd.read_parquet(cache)
    else:
        F = fa.load_forecasts(a.hub)
        if cache:
            os.makedirs(a.cache, exist_ok=True)
            F.to_parquet(cache)
    key = ["reference_date", "location", "horizon", "output_type_id"]
    J = F.merge(rc[key + ["oracle_value", "det_ld", "det_both"]], on=key, how="inner")
    J["item"] = J.reference_date.astype(str) + "|" + J.location + "|" + J.horizon.astype(str)
    D = items_frame(J)
    D["season"] = season_of(D.reference_date)
    print(f"{len(D):,} (model, item) forecasts; seasons {sorted(D.season.unique())}")

    clim = climatology(rc)
    teams, decomp, refs, ovr, ovr_pairs, slopes = [], [], [], [], [], []
    for s in sorted(D.season.unique()):
        Ds = D[D.season == s]
        models, common = panel(Ds)
        if not models:
            print(f"season {s}: no balanced panel")
            continue
        Dp = Ds[Ds.model.isin(models) & Ds.item.isin(common)].copy()
        print(f"\n=== season {s}: {len(models)} teams x {len(common):,} items ===")
        t = team_rows(Dp, models, s)
        print(t.round(4).to_string(index=False))
        teams.append(t)
        decomp.append(skill_decomp_rows(Dp, models, s))
        refs.append(reference_rows(Dp, models, clim, s))
        T, Pp = ovr_rows(Dp, models, s)
        ovr.append(T)
        ovr_pairs.append(Pp)
        nonref = [m for m in models if m != REF]
        for clus in ("week", "location"):
            Db = Dp if clus == "week" else Dp.assign(reference_date=Dp.location)
            hb = horizon_bootstrap(Db, nonref, B=a.B)
            slopes.append(hb.assign(season=s, cluster=clus))

    pd.concat(teams).to_csv(f"{a.out}/exp_A_season_team.csv", index=False)
    pd.concat(decomp).to_csv(f"{a.out}/exp_A_skill_decomp.csv", index=False)
    pd.concat(refs).to_csv(f"{a.out}/exp_A_references.csv", index=False)
    pd.concat(ovr).to_csv(f"{a.out}/exp_A_ovr_auc.csv", index=False)
    pd.concat(ovr_pairs).to_csv(f"{a.out}/exp_A_ovr_pairs.csv", index=False)
    pd.concat(slopes).to_csv(f"{a.out}/exp_A_season_slopes.csv", index=False)

    ens_items = set(D.loc[D.model == ENS, "item"])
    sens = sensitivity(loc, adm, orc, F, ens_items)
    sens.to_csv(f"{a.out}/exp_A_rule_sensitivity.csv", index=False)
    print("\n=== A5 sensitivity (ensemble) ===\n", sens.round(4).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
