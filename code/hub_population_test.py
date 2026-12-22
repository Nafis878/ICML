#!/usr/bin/env python3
"""Population certificates on both forecasting hubs (the population proposition).

p = 2 * Phi_bar((|d_rep| - rho * B) / se) with the week-block bootstrap standard error already
stored by flusight_multiplicity.py / fsn_multiplicity.py (B_boot = 1000), kernel range B = 1,
rho taken as known (final data). Holm over all pairs of each hub.
Output: results/exp_N_hub_population.csv (one row per hub).

Usage: python -I hub_population_test.py --results results
"""
import argparse
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import certify  # noqa: E402


def holm(p, alpha=0.05):
    p = np.asarray(p)
    o = np.argsort(p)
    rej = np.zeros(len(p), bool)
    for r, k in enumerate(o):
        if p[k] <= alpha / (len(p) - r):
            rej[k] = True
        else:
            break
    return rej


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    R = ap.parse_args().results
    rows = []
    m = pd.read_csv(os.path.join(R, "exp_H_fsn_multiplicity.csv"))
    m["p_pop"] = [certify.population_test(d, s, r) for d, s, r in zip(m.d_rep, m.se_boot, m.rho)]
    m["pop"] = holm(m.p_pop.values)
    rows.append(dict(hub="FluSight Network", pairs=len(m), sample_certified=int(m.certified.sum()),
                     population_certified_holm=int(m["pop"].sum()),
                     population_certified_and_reversed=int((m["pop"] & (m.d_rep * m.d_att < 0)).sum())))
    a = pd.read_csv(os.path.join(R, "exp_A_multiplicity.csv"))
    o = pd.read_csv(os.path.join(R, "exp_A_ovr_auc.csv"))
    rho = o.groupby(["season", "cls"]).rho.first().to_dict()
    a["cls"] = a.metric.str.extract(r"\[(.*)\]")[0]
    a["rho"] = [rho[(s, c)] for s, c in zip(a.season, a.cls)]
    a["p_pop"] = [certify.population_test(d, s, r) for d, s, r in zip(a.d_rep, a.se_rep, a.rho)]
    a["pop"] = holm(a.p_pop.values)
    rows.append(dict(hub="FluSight", pairs=len(a), sample_certified=int((a.d_rep.abs() > a.rho).sum()),
                     population_certified_holm=int(a["pop"].sum()),
                     population_certified_and_reversed=int((a["pop"] & (a.d_rep * a.d_att < 0)).sum())))
    T = pd.DataFrame(rows)
    T.to_csv(os.path.join(R, "exp_N_hub_population.csv"), index=False)
    print(T.to_string(index=False))


if __name__ == "__main__":
    main()
