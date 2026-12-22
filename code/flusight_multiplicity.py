#!/usr/bin/env python3
"""Multiplicity-corrected version of the FluSight separated-reversal count (same method as
fsn_multiplicity.py for the second hub).

Family: every pair of non-reference teams, in every season, for one-vs-rest AUC of both
decrease categories. For each pair, week-block bootstrap (B = 1000) standard errors of
the reported gap Delta_rep and of the corrected gap Delta_att give two-sided normal
p-values; Holm (alpha 0.05) is applied over the whole family, separately for the
reported and the corrected gaps. A reordered pair is a separated reversal if its reported
ordering survives Holm; it "becomes separated in the opposite direction" if its corrected
ordering survives Holm.

Usage: python -I flusight_multiplicity.py --hub <hub> --cache <dir> --out results [--B 1000]
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flusight_analysis as fa  # noqa: E402
from flusight_seasons import REF, items_frame, panel, rule_check, season_of  # noqa: E402
from fsn_multiplicity import bh, holm  # noqa: E402
from supportaudit import decompose  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--hub", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=int, default=1000)
    a = ap.parse_args()
    loc, adm, orc = fa.load_reference(a.hub)
    _, rc = rule_check(loc, adm, orc)
    F = pd.read_parquet(os.path.join(a.cache, "flusight_forecasts.parquet"))
    key = ["reference_date", "location", "horizon", "output_type_id"]
    J = F.merge(rc[key + ["oracle_value", "det_ld", "det_both"]], on=key, how="inner")
    J["item"] = J.reference_date.astype(str) + "|" + J.location + "|" + J.horizon.astype(str)
    D = items_frame(J)
    D["season"] = season_of(D.reference_date)
    rng = np.random.default_rng(20261223)
    rows = []
    for s in sorted(D.season.unique()):
        Ds = D[D.season == s]
        models, common = panel(Ds)
        models = [m for m in models if m != REF]
        items = sorted(common)
        M = {m: Ds[(Ds.model == m) & Ds.item.isin(common)].set_index("item").loc[items] for m in models}
        base = M[models[0]]
        wk = base.reference_date.values
        uw = np.unique(wk)
        mem = [np.flatnonzero(wk == w) for w in uw]
        draws = [np.concatenate([mem[k] for k in rng.integers(0, len(uw), len(uw))]) for _ in range(a.B)]
        for c, cls in [(0, "large_decrease"), (1, "decrease")]:
            y = base.y.values == c
            det = base[f"i{c}"].values.astype(bool)
            S = [M[m][f"p{c}"].values for m in models]
            full = [decompose.blend(S[k], y, det) for k in range(len(models))]
            rep = np.array([f["A_rep"] for f in full])
            att = np.array([f["A_att"] for f in full])
            br, ba = [], []
            for d in draws:
                yb, db = y[d], det[d]
                if yb.sum() == 0 or ((~yb) & ~db).sum() == 0 or db.sum() == 0:
                    continue
                bb = [decompose.blend(S[k][d], yb, db) for k in range(len(models))]
                br.append([x["A_rep"] for x in bb])
                ba.append([x["A_att"] for x in bb])
            br, ba = np.array(br), np.array(ba)
            for i in range(len(models)):
                for j in range(i + 1, len(models)):
                    dr, da = rep[i] - rep[j], att[i] - att[j]
                    se_r = np.std(br[:, i] - br[:, j], ddof=1)
                    se_a = np.std(ba[:, i] - ba[:, j], ddof=1)
                    rows.append(dict(season=s, metric=f"AUC[{cls}]", i=models[i], j=models[j],
                                     d_rep=dr, d_att=da, reordered=bool(np.sign(dr) != np.sign(da)),
                                     se_rep=se_r, se_att=se_a,
                                     p_rep=2 * norm.sf(abs(dr) / se_r) if se_r > 0 else 1.0,
                                     p_att=2 * norm.sf(abs(da) / se_a) if se_a > 0 else 1.0,
                                     n_boot=len(br)))
        print(s, flush=True)
    R = pd.DataFrame(rows)
    R["holm_rep"] = holm(R.p_rep.values)
    R["holm_att"] = holm(R.p_att.values)
    R["bh_rep"] = bh(R.p_rep.values)
    R["bh_att"] = bh(R.p_att.values)
    R.to_csv(os.path.join(a.out, "exp_A_multiplicity.csv"), index=False)
    r = R.reordered.values
    print("family size", len(R), "| reordered", int(r.sum()), R[r].groupby("metric").size().to_dict())
    for c in ["holm_rep", "holm_att", "bh_rep", "bh_att"]:
        print(f"{c}: reordered & significant {int((R[c] & r).sum())}", R[R[c] & r].groupby("metric").size().to_dict())
    print("raw p_rep<=0.05 & reordered:", int(((R.p_rep <= 0.05) & r).sum()),
          "| raw p_att<=0.05 & reordered:", int(((R.p_att <= 0.05) & r).sum()))
    print(R[r & (R.holm_rep | R.holm_att | R.bh_rep | R.bh_att)]
          [["season", "metric", "i", "j", "d_rep", "d_att", "p_rep", "p_att", "holm_rep", "holm_att", "bh_rep", "bh_att"]]
          .round(5).to_string(index=False))


if __name__ == "__main__":
    main()
