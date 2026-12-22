#!/usr/bin/env python3
"""FluSight one-vs-rest AUC under the REAL-TIME determined set (Category II analysis, rev. 4).

The paper's certificates are about the honest score on the final-data partition D_final
(exact: 0 counterexamples). A forecaster at submission time could only know the real-time
partition D_t (flusight_vintage_audit.py): it misses some D_final rows, adds others, and
contains a few rows whose category occurred (determined POSITIVES). Here, on the items whose
baseline is in an archived vintage, we ask:
  (a) how many pairs certified with the published share rho_final are reordered under the
      real-time honest score H_t (the naive certificate is NOT guaranteed for H_t);
  (b) the T4 robust certificate for H_t, using the real-time honest share
      w_t = (1 - pi_t)(1 - rho_t) known to the hub after the outcome: by the theorem it never
      certifies a reordered pair;
  (c) reorderings under H_t vs under H_final.
Panels, seasons and the reference model are as in flusight_seasons.py.

Usage: python -I flusight_realtime.py --hub <hub> --cache <cache> --out results
"""
import argparse
import itertools
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import flusight_analysis as fa  # noqa: E402
import flusight_vintage_audit as va  # noqa: E402
from flusight_seasons import REF, items_frame, panel, rule_check, season_of  # noqa: E402
from supportaudit import certify, decompose  # noqa: E402


def honest_four(s, y, det):
    A, w = decompose.four_blocks(s, y, det)
    return A["aa"], w["aa"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    loc, adm, orc = fa.load_reference(a.hub)
    _, rc = rule_check(loc, adm, orc)
    ts = pd.read_parquet(os.path.join(a.hub, "target-data", "time-series.parquet"))
    ts = ts[ts.target == "wk inc flu hosp"].copy()
    ts["as_of"] = pd.to_datetime(ts.as_of)
    ts["target_end_date"] = pd.to_datetime(ts.target_end_date)
    ts["location"] = ts.location.astype(str).str.zfill(2)
    rc["location"] = rc.location.astype(str).str.zfill(2)
    F = pd.read_parquet(os.path.join(a.cache, "flusight_forecasts.parquet"))
    F["location"] = F.location.astype(str).str.zfill(2)
    key = ["reference_date", "location", "horizon", "output_type_id"]
    out_pairs, out_sum = [], []
    for label, lag in [("lenient", 0), ("strict", 3)]:
        R = va.realtime_flags(rc, ts, loc, lag)
        R = R[R.rt_known]
        J = F.merge(R[key + ["oracle_value", "det_ld", "det_both", "rt_both"]], on=key, how="inner")
        J["item"] = J.reference_date.astype(str) + "|" + J.location + "|" + J.horizon.astype(str)
        rt = J.groupby(["item", "output_type_id"]).rt_both.first().unstack(fill_value=False)
        D = items_frame(J)
        D["season"] = season_of(D.reference_date)
        for s in sorted(D.season.unique()):
            Ds = D[D.season == s]
            models, common = panel(Ds)
            models = [m for m in models if m != REF]
            if len(models) < 2:
                continue
            items = sorted(common)
            M = {m: Ds[(Ds.model == m) & Ds.item.isin(common)].set_index("item").loc[items] for m in models}
            base = M[models[0]]
            for c, cls in [(0, "large_decrease"), (1, "decrease")]:
                y = base.y.values == c
                det_f = base[f"i{c}"].values.astype(bool)
                det_t = rt.reindex(items)[cls].fillna(False).values.astype(bool) if cls in rt else np.zeros(len(items), bool)
                if y.sum() == 0 or (~y).sum() == 0:
                    continue
                rho_f = det_f.sum() / (~y).sum()
                rows = {}
                for m in models:
                    sc = M[m][f"p{c}"].values
                    rep = decompose.auc(sc, y)
                    hf, wf = honest_four(sc, y, det_f)
                    ht, wt = honest_four(sc, y, det_t)
                    rows[m] = dict(rep=rep, hf=hf, ht=ht, wt=wt)
                wt = rows[models[0]]["wt"]
                pi_t = (y & det_t).sum() / y.sum()
                rho_t = ((~y) & det_t).sum() / (~y).sum()
                for i, j in itertools.combinations(models, 2):
                    ri, rj = rows[i], rows[j]
                    dr = ri["rep"] - rj["rep"]
                    li, ui = certify.interval(ri["rep"], wt)
                    lj, uj = certify.interval(rj["rep"], wt)
                    out_pairs.append(dict(
                        vintage=label, season=s, metric=f"AUC[{cls}]", i=i, j=j, d_rep=dr,
                        rho_final=rho_f, rho_rt=rho_t, pi_rt=pi_t, w_rt=wt,
                        d_final=ri["hf"] - rj["hf"], d_rt=ri["ht"] - rj["ht"],
                        cert_naive=abs(dr) > rho_f,
                        cert_robust=bool(li > uj or lj > ui),
                        reord_final=np.sign(dr) != np.sign(ri["hf"] - rj["hf"]),
                        reord_rt=np.sign(dr) != np.sign(ri["ht"] - rj["ht"])))
    P = pd.DataFrame(out_pairs)
    os.makedirs(a.out, exist_ok=True)
    P.to_csv(os.path.join(a.out, "exp_I_flusight_realtime_pairs.csv"), index=False)
    g = P.groupby(["vintage", "metric"])
    S = g.apply(lambda d: pd.Series(dict(
        pairs=len(d), rho_final_med=d.rho_final.median(), rho_rt_med=d.rho_rt.median(),
        pi_rt_max=d.pi_rt.max(),
        cert_naive=int(d.cert_naive.sum()), cert_robust=int(d.cert_robust.sum()),
        naive_cert_reordered_rt=int((d.cert_naive & d.reord_rt).sum()),
        robust_cert_reordered_rt=int((d.cert_robust & d.reord_rt).sum()),
        reordered_final=int(d.reord_final.sum()), reordered_rt=int(d.reord_rt.sum()),
        reorder_disagree=int((d.reord_final != d.reord_rt).sum()))))
    S.to_csv(os.path.join(a.out, "exp_I_flusight_realtime_summary.csv"))
    pd.set_option("display.width", 250)
    print(S.to_string())


if __name__ == "__main__":
    main()
