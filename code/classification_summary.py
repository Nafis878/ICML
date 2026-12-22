#!/usr/bin/env python3
"""Summary tables of the classification study (revision 4), from exp_J_cls_*.csv only.

Writes
  results/exp_J_cls_summary.csv       one row per (dataset, rule): support, ranking stability,
                                      selection, significance before/after, certificates
  results/exp_J_cls_prev_summary.csv  prevalence sensitivity (test-set downsampling)
and prints both.

Usage: python -I classification_summary.py --results results
"""
import argparse
import os

import numpy as np
import pandas as pd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    R = ap.parse_args().results
    rules = pd.read_csv(os.path.join(R, "exp_J_cls_rules.csv"))
    sel = pd.read_csv(os.path.join(R, "exp_J_cls_selection.csv"))
    pairs = pd.read_csv(os.path.join(R, "exp_J_cls_pairs.csv"))
    prev = pd.read_csv(os.path.join(R, "exp_J_cls_prevalence.csv"))
    rows = []
    for (ds, rule), s in sel.groupby(["dataset", "rule"], sort=False):
        r = rules[(rules.dataset == ds) & (rules.rule == rule)]
        p = pairs[(pairs.dataset == ds) & (pairs.rule == rule)]
        specs = r.spec.dropna().value_counts()
        rows.append(dict(
            dataset=ds, rule=rule, category=s.category.iloc[0], seeds=len(s),
            spec_modal=specs.index[0] if len(specs) else "",
            spec_distinct=len(specs),
            test_flagged_mean=r.test_flagged.mean(),
            counterexamples=int(r.test_counterexamples.sum()),
            flagged_total=int(r.test_flagged.sum()),
            eps_upper95_max=r.eps_upper95.max(),
            rho_med=s.rho_eff.median(), rho_min=s.rho_eff.min(), rho_max=s.rho_eff.max(),
            bias_mean=s.bias_mean.mean(), bias_max=s.bias_max.max(),
            winner_changed=int(s.winner_changed.sum()),
            val_selection_changed=int(s.val_selection_changed.sum()),
            honest_cost_mean=s.honest_cost_of_rep_selection.mean(),
            honest_cost_max=s.honest_cost_of_rep_selection.max(),
            family_winner_changed=int((s.family_winner_rep != s.family_winner_att).sum()),
            hp_changed_families=int(s.hp_selection_changed_families.sum()),
            hp_cost_mean=s.hp_honest_cost_mean.mean(),
            kendall_med=s.kendall.median(), kendall_min=s.kendall.min(),
            top3_overlap_min=int(s.top3_overlap.min()),
            pairs=int(s.pairs.sum()), reordered=int(s.reordered.sum()),
            reordered_cross_family=int(s.reordered_cross_family.sum()),
            reordered_sig_rep_holm=int(s.reordered_sig_rep_holm.sum()),
            reordered_sig_att_holm=int(s.reordered_sig_att_holm.sum()),
            reordered_sig_rep_bh=int(s.reordered_sig_rep_bh.sum()),
            sig_rep_holm=int(p.holm_rep.sum()), sig_att_holm=int(p.holm_att.sum()),
            sig_status_changed=int((p.holm_rep != p.holm_att).sum()),
            sig_lost=int((p.holm_rep & ~p.holm_att).sum()),
            sig_gained=int((~p.holm_rep & p.holm_att).sum()),
            certified_l0=int(s.certified_l0.sum()), certified_l1=int(s.certified_l1.sum()),
            cert_l0_and_reordered=int(s.cert_l0_and_reordered.sum()),
            cert_l1_and_reordered=int(s.cert_l1_and_reordered.sum()),
            reversals_identified_l1=int(s.reversals_identified_l1.sum()),
            pop_certified_holm=int(s.pop_certified_holm.sum()),
            possible_winners_med=s.possible_winners.median(),
            median_rank_range_med=s.median_rank_range.median()))
    T = pd.DataFrame(rows)
    # other metrics: average precision and precision at k (rankings by the metric itself)
    from scipy.stats import kendalltau
    M = pd.read_csv(os.path.join(R, "exp_J_cls_models.csv"))
    extra = []
    for (ds, rule), g in M.groupby(["dataset", "rule"], sort=False):
        kt_ap, kt_pk, wc_ap, wc_pk = [], [], 0, 0
        for _, d in g.groupby("seed"):
            kt_ap.append(kendalltau(d.AP_rep, d.AP_att).statistic)
            kt_pk.append(kendalltau(d.Pk_rep, d.Pk_att).statistic)
            wc_ap += int(d.config.iloc[d.AP_rep.values.argmax()] != d.config.iloc[d.AP_att.values.argmax()])
            wc_pk += int(d.config.iloc[d.Pk_rep.values.argmax()] != d.config.iloc[d.Pk_att.values.argmax()])
        extra.append(dict(dataset=ds, rule=rule,
                          ap_shift_mean=float((g.AP_att - g.AP_rep).mean()),
                          ap_kendall_med=float(np.nanmedian(kt_ap)), ap_winner_changed=wc_ap,
                          pk_shift_mean=float((g.Pk_att - g.Pk_rep).mean()),
                          pk_kendall_med=float(np.nanmedian(kt_pk)), pk_winner_changed=wc_pk))
    T = T.merge(pd.DataFrame(extra), on=["dataset", "rule"], how="left")
    T.to_csv(os.path.join(R, "exp_J_cls_summary.csv"), index=False)
    P = (prev.groupby(["dataset", "rule", "fraction"], sort=False)
         .agg(rho_med=("rho_eff", "median"), bias_mean=("bias_mean", "mean"),
              reordered_mean=("reordered", "mean"), certified_mean=("certified_l0", "mean"),
              winner_changed=("winner_changed", "sum")).reset_index())
    P.to_csv(os.path.join(R, "exp_J_cls_prev_summary.csv"), index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 60)
    print(T.T.to_string())
    print(P.round(4).to_string())


if __name__ == "__main__":
    main()
