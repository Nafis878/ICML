#!/usr/bin/env python3
"""Category-II membership audit for the FluSight Network hub (exploratory, rev. 4).

The FSN determined rule ("the running maximum has already reached bin tau, so peak >= tau
is certain") is applied with FINAL wILI. With the ILINet vintages that could be retrieved
(fsn_backfill_check.py -> exp_H_fsn_backfill.csv; 2010/11, nat/hhs1/hhs2) we compare, per
(region, week, tau), the real-time flag bin(M_published) >= tau with the final flag
bin(M_final) >= tau, and count real-time flags whose event did not occur (counterexamples).

The measured disagreement rate e gives a Clopper-Pearson upper bound e_bar (95%). By T4 the
certificate stays sound for the real-time target if rho is replaced by rho + e_bar (every
disagreement moves at most one unit; positives entering the set lower w further, and the
bound w >= (1 - e_bar)(1 - rho - e_bar) is used). We report how many published FSN
certificates survive this inflation. Covers whatever vintages are cached (all 99 region-seasons
since E32; the full real-time rerun is fsn_analysis.py without --final, see run_all.ps1).

Usage: python -I fsn_membership_audit.py --results results
"""
import argparse
import os

import numpy as np
import pandas as pd
from scipy.stats import beta

TAUS = [2.0, 3.0, 4.0, 5.0, 6.0]


def cp_upper(k, n, alpha=0.05):
    return 1.0 if n == 0 else float(beta.ppf(1 - alpha, k + 1, n - k)) if k < n else 1.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    a = ap.parse_args()
    B = pd.read_csv(os.path.join(a.results, "exp_H_fsn_backfill.csv"))
    peak = B.groupby(["region", "season"]).M_final.max().rename("peak")
    B = B.join(peak, on=["region", "season"])
    rows = []
    for tau in TAUS:
        f = B.M_final >= tau - 1e-9
        r = B.M_published_41 >= tau - 1e-9
        occurred = B.peak >= tau - 1e-9
        rows.append(dict(tau=tau, units=len(B), final_flag=int(f.sum()), rt_flag=int(r.sum()),
                         both=int((f & r).sum()), final_only=int((f & ~r).sum()),
                         rt_only=int((r & ~f).sum()), rt_counterexamples=int((r & ~occurred).sum())))
    T = pd.DataFrame(rows)
    k = int((T.final_only + T.rt_only).sum())
    n = int(T.units.sum())
    e_hat, e_bar = k / n, cp_upper(k, n)
    T.to_csv(os.path.join(a.results, "exp_I_fsn_membership.csv"), index=False)
    print(T.to_string(index=False))
    print(f"disagreements {k}/{n} = {e_hat:.4f}; 95% Clopper-Pearson upper bound {e_bar:.4f}")
    Pp = pd.read_csv(os.path.join(a.results, "exp_H_fsn_pairs.csv"))
    w_bar = (1 - e_bar) * (1 - (Pp.rho + e_bar).clip(upper=1))
    li = ((Pp.d_rep.abs()) > (1 - w_bar))      # common-share certificate at the inflated share
    out = dict(pairs=len(Pp), certified_published=int(Pp.certified.sum()),
               certified_robust=int(li.sum()),
               robust_and_reordered=int((li & Pp.reordered.astype(bool)).sum()),
               e_hat=e_hat, e_bar=e_bar)
    print(out)
    pd.DataFrame([out]).to_csv(os.path.join(a.results, "exp_I_fsn_robust_cert.csv"), index=False)


if __name__ == "__main__":
    main()
