#!/usr/bin/env python3
"""Values quoted in the paper that need more than one lookup in one logged result file.

Every value is computed here from logged result files under --results; none is typed. The
registry (audit/numbers_registry.py) reads them through tot(key). Simple lookups stay in the
registry itself.

Usage: python -I paper_derived.py --results results
Writes <results>/derived/paper_derived.csv (key, value). derived/ holds deterministic build
outputs and is rewritten on every run.
"""
import argparse
import inspect
import itertools
import math
import os
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fsn_membership_audit import cp_upper  # noqa: E402
from supportaudit import certify  # noqa: E402


def hp_costs(J):
    """Per (dataset, seed, rule, family): when the configuration chosen on honest validation AUC
    differs from the one chosen on reported validation AUC, the honest test AUC of the first
    minus that of the second."""
    out = []
    for _, g in J.groupby(["dataset", "seed", "rule", "family"]):
        a, b = g.loc[g.val_rep.idxmax()], g.loc[g.val_att.idxmax()]
        if a.config != b.config:
            out.append(b.test_att - a.test_att)
    return out


def ladder_counts(boards):
    """boards: (reported scores, lower ends, upper ends) per board. Returns the pairs certified by
    disjoint intervals and, of them, those whose interval order is opposite to the reported one
    (reversals identified), and the identified pairs."""
    cert, rev = 0, []
    for rep, lo, hi in boards:
        for i, j in itertools.combinations(list(rep), 2):
            if lo[i] > hi[j] or lo[j] > hi[i]:
                cert += 1
                if (lo[i] > hi[j]) != (rep[i] > rep[j]):
                    rev.append((i, j))
    return cert, rev


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", required=True)
    a = ap.parse_args()
    R = a.results
    rd = lambda rel, **kw: pd.read_csv(os.path.join(R, rel), low_memory=False, **kw)  # noqa: E731
    out = {}

    def put(key, value):
        out[key] = float(value)

    # ------------------------------------------------------------------ FluSight real-time audit
    V = rd("exp_I_flusight_vintage.csv")
    both = V[V.rule == "det_both"]
    for tag, lab in (("strict", "strict (Wed deadline)"), ("lenient", "lenient (reference date)")):
        g = both[both.vintage == lab]
        put(f"flusight.{tag}.rows", g.rows.sum())
        put(f"flusight.{tag}.known", g.baseline_known.sum())
        put(f"flusight.{tag}.no_vintage_share", 1 - g.baseline_known.sum() / g.rows.sum())
        for c in ("both", "final_only", "realtime_only", "realtime_flagged", "realtime_counterexamples"):
            put(f"flusight.{tag}.{c}", g[c].sum())
    # the revised share is reported per season; both vintage choices are in the range
    put("flusight.revised_share_min", V.baseline_revised_share.min())
    put("flusight.revised_share_max", V.baseline_revised_share.max())
    U = rd("exp_I_flusight_vintage_unknown.csv")
    u = U[(U.rule == "det_both") & (U.vintage == "lenient (reference date)")]
    put("flusight.lenient.final_only_unknown", u.final_only_baseline_unknown.sum())
    C = rd("exp_A_rule_check.csv")
    put("flusight.det_final", C.det_full.sum())
    put("flusight.det_final_cex", C.det_full_counterexamples.sum())

    L = rd("exp_L_ranking_stability.csv")
    fl = L[L.source == "FluSight (II)"]
    put("flusight.rho_min", fl.rho_eff.min())
    put("flusight.rho_max", fl.rho_eff.max())
    ld = fl[fl.board.str.endswith("large_decrease")]
    put("flusight.ld.rho_med", ld.rho_eff.median())
    put("flusight.ld.l0", ld.l0_certified.sum())

    # boards where published scores leave every ranking possible (Section 5.5); the falsified
    # vaccination grid is excluded as from every total
    kmax = inspect.signature(certify.count_identified_rankings).parameters["max_models"].default
    ok = L[~L.source.str.startswith("grid vaccination")]
    hi = ok[(ok.rho_eff > 0.25) & (ok.K <= kmax)]
    put("boards.rho_gt_025", len(hi))
    put("boards.rho_gt_025.all_rankings", (hi.l0_share_of_rankings == 1).sum())

    # Table 1 rho ranges per benchmark (per board; lineages: the all-origins board, whose 2024+
    # board is a subset of the same examples)
    t1 = L[L.source.str.startswith(("grid electricity", "grid vaccination", "ICLR"))
           | ((L.source == "lineages (II)") & (L.board == "all"))]
    put("table1.others.rho_min", t1.rho_eff.min())
    put("table1.others.rho_max", t1.rho_eff.max())

    # ------------------------------------------------------------------ FluSight Network
    seven = None
    final_strict = None
    for tag, root in (("final", ""), ("rt", "fsn_realtime/")):
        P = rd(root + "exp_H_fsn_multiplicity.csv")
        Mo = rd(root + "exp_H_fsn_models.csv")
        strict = (P.d_rep * P.d_att) < 0
        tie = (P.d_att == 0) & (P.d_rep != 0)
        sep = (P.d_rep == 0) & (P.d_att != 0)
        put(f"fsn.{tag}.pairs", len(P))
        put(f"fsn.{tag}.strict", strict.sum())
        put(f"fsn.{tag}.ties", tie.sum())
        put(f"fsn.{tag}.separate", sep.sum())
        put(f"fsn.{tag}.holm", (strict & P.holm_all).sum())
        put(f"fsn.{tag}.bh", (strict & P.bh_all).sum())
        put(f"fsn.{tag}.ties_holm", (tie & P.holm_all).sum())
        for tau, n in P[strict & P.holm_all].groupby("tau").size().items():
            put(f"fsn.{tag}.holm_tau{int(tau)}", n)
        put(f"fsn.{tag}.certified", P.certified.sum())
        put(f"fsn.{tag}.certified_strict", (P.certified & strict).sum())
        b = P.groupby(["season", "tau"]).rho.first()
        put(f"fsn.{tag}.boards", len(b))
        put(f"fsn.{tag}.rho_med", b.median())
        put(f"fsn.{tag}.rho_min", b.min())
        put(f"fsn.{tag}.rho_max", b.max())
        put(f"fsn.{tag}.boot", P.n_boot.max())
        if seven is None:   # the models that ignore the determining information (final data)
            med = Mo.groupby("model").A_detneg.median()
            seven = set(med[med < 0.9].index)
            put("fsn.seven", len(seven))
        inv = P.i.isin(seven) | P.j.isin(seven)
        put(f"fsn.{tag}.seven_share_pairs", inv.mean())
        put(f"fsn.{tag}.seven_share_holm", inv[strict & P.holm_all].mean())
        put(f"fsn.{tag}.boards_with_cex", (Mo.groupby(["season", "tau"]).cex.max() > 0).sum())
        key = P[strict].set_index(["season", "tau", "i", "j"]).index
        if final_strict is None:
            final_strict = key
        else:
            put("fsn.rt.strict_shared", len(key.intersection(final_strict)))
    Ru = rd("exp_H_fsn_rule.csv")
    put("fsn.models", Ru.models.max())
    put("fsn.items_min", Ru["items"].min())
    put("fsn.items_max", Ru["items"].max())
    put("fsn.final_contradictions", (Ru.eps_truth_infeasible * Ru["items"]).sum())
    Me = rd("exp_I_fsn_membership.csv")
    put("fsn.membership.units", Me.units.sum())
    put("fsn.membership.final_only", Me.final_only.sum())
    put("fsn.membership.rt_only", Me.rt_only.sum())
    put("fsn.membership.differ", Me.final_only.sum() + Me.rt_only.sum())
    put("fsn.membership.rt_flags", Me.rt_flag.sum())
    put("fsn.membership.rt_cex", Me.rt_counterexamples.sum())
    put("fsn.membership.rt_cex_cp95", cp_upper(int(Me.rt_counterexamples.sum()), int(Me.rt_flag.sum())))
    B = rd("exp_H_fsn_backfill.csv")
    put("fsn.backfill.region_seasons", B.groupby(["region", "season"]).ngroups)
    put("fsn.backfill.share_weeks_differ", (B["diff"].round(1) != 0).mean())
    put("fsn.backfill.max_revision", B["diff"].abs().max())

    # ------------------------------------------------------------------ WN18RR
    W = rd("kg/exp_R_wordnet_counts.csv").set_index("pos")
    put("kg.pointers", W.loc["all", "pointers"])
    Km = rd("kg/exp_R_kg_metrics.csv")
    log = open(os.path.join(R, "kg", "log.txt"), encoding="utf-8").read()
    nq = int(re.search(r"queries \d+/(\d+)", log).group(1))
    rep = {"MRR": "MRR_rep", "H1": "H1_rep", "H3": "H3_rep", "H10": "H10_rep"}
    exact = one_off = total = 0
    for _, r in Km.iterrows():
        for m, col in rep.items():
            total += 1
            pub, v = r[f"pub_{m}"], r[col]
            if abs(round(v, 3) - pub) < 1e-9:
                exact += 1
            elif min(abs(round(v - 1 / nq, 3) - pub), abs(round(v + 1 / nq, 3) - pub)) < 1e-9:
                one_off += 1
    put("kg.published_values", total)
    put("kg.reproduced_3dp", exact)
    put("kg.one_query_off", one_off)
    Kp = rd("kg/exp_R_kg_pairs.csv")
    tr = Kp[(Kp.metric == "MRR") & ((Kp.i == "transe") | (Kp.j == "transe"))].share_of_gap_from_det
    put("kg.mrr_gap_share_transe_min", tr.min())
    put("kg.mrr_gap_share_transe_max", tr.max())
    put("kg.mrr_gap_share_transe_mean", tr.mean())
    put("kg.h10_rise_min", (Km.H10_hon - Km.H10_rep).min())
    put("kg.h10_rise_max", (Km.H10_hon - Km.H10_rep).max())
    put("kg.mr_fall_min", (1 - Km.MR_hon / Km.MR_rep).min())
    put("kg.mr_fall_max", (1 - Km.MR_hon / Km.MR_rep).max())
    Q = rd("kg/exp_R_kg_queries.csv.gz")
    Q["r_rep"] = 1 + Q.k_f + Q.k_i + np.floor((Q.e_f + Q.e_i) / 2)
    Q["r_hon"] = 1 + Q.k_f + np.floor(Q.e_f / 2)
    for m, g in Q.groupby("model"):
        gain = 1 / g.r_hon - 1 / g.r_rep
        sel = g.top_is_anchor & g.anchor_infeasible
        put(f"kg.{m}.gain_share_infeasible_anchor", gain[sel].sum() / gain.sum() if gain.sum() else 0)
        put(f"kg.{m}.top_infeasible_no_feasible_above", ((g.k_f == 0) & (g.k_i > 0)).mean())
    put("kg.min_feasible_wrong", Q.n_f.min())
    q1 = Q[Q.model == Q.model.iloc[0]]
    put("kg.m0", np.where(q1.n_i >= 1, 1 / (1 + q1.n_i), 1 / (1 + q1.n_f)).mean())
    Rb = rd("kg/exp_R_kg_rankmetric_bounds.csv")
    mrr = Rb[Rb.metric == "MRR"]
    put("kg.witness_decimals", -math.ceil(math.log10(mrr.witness_shortfall.abs().max())))
    Kr = rd("kg/exp_R_kg_relations.csv").groupby("relation").rho.first()
    put("kg.relation_share_min", Kr.min())
    put("kg.relation_share_max", Kr.max())
    Kd = rd("kg/exp_R_kg_disagree.csv")
    put("kg.disagree_min", Kd.D.min())
    put("kg.disagree_max", Kd.D.max())
    rule = rd("kg/exp_R_kg_rule.csv")
    put("kg.triples", rule.triples.sum())
    put("kg.rule_violations", rule[["viol_db_train", "viol_db_valid", "viol_db_test"]].to_numpy().sum())
    put("kg.n_train", rule.n_train.sum())
    put("kg.n_valid", rule.n_valid.sum())
    put("kg.n_test", rule.n_test.sum())

    # ------------------------------------------------------------------ Prophet Arena
    T6 = rd("prophet/prophet_table6_published.csv")
    llm = T6[T6.model != "Market Baseline"]
    put("prophet.entries", len(T6))
    put("prophet.llms", len(llm))
    put("prophet.best_llm_gap", T6.set_index("model").brier["Market Baseline"] - llm.brier.min())
    Un = rd("prophet/exp_Q_prophet_units.csv")
    for c in ("snapshot", "event_close", "settlement_ts"):
        Un[c] = pd.to_datetime(Un[c], utc=True, format="mixed")
    s = Un[Un.settled_before]
    put("prophet.settled_median_hours", ((s.snapshot - s.settlement_ts).dt.total_seconds() / 3600).median())
    put("prophet.settled_before_close", (Un.settled_before & ~Un.closed_before).sum())
    put("prophet.settled_empty_book", ((s.yes_bid == 0) & (s.yes_ask == 100)).sum())
    put("prophet.close_first_year", Un.event_close.min().year)
    put("prophet.close_first_month", Un.event_close.min().month)
    put("prophet.close_last_year", Un.event_close.max().year)
    put("prophet.close_last_month", Un.event_close.max().month)

    # ------------------------------------------------------------------ classification
    S = rd("exp_J_cls_summary.csv")
    emp = S[S.rule == "empirical"]
    put("cls.learned.flagged", emp.flagged_total.sum())
    put("cls.learned.cex", emp.counterexamples.sum())
    put("cls.learned.rho_min", emp.rho_min.min())
    put("cls.learned.rho_max", emp.rho_max.max())
    put("cls.bias_max", S.bias_max.max())
    put("cls.hp_changed", S.hp_changed_families.sum())
    I = rd("exp_J_cls_improvement.csv")
    for c in ("gain_rep", "gain_att", "share_from_determined"):
        put(f"cls.improvement.{c}_min", I[c].min())
        put(f"cls.improvement.{c}_max", I[c].max())
        put(f"cls.improvement.{c}_med", I[c].median())
    pmax = I.p_att.max()
    e = math.floor(math.log10(pmax))
    put("cls.improvement.p_att_max_mantissa", pmax / 10 ** e)
    put("cls.improvement.p_att_max_exponent", -e)
    J = rd("exp_J_cls_models.csv")
    cost = hp_costs(J)
    put("cls.hp_cases", J.groupby(["dataset", "seed", "rule", "family"]).ngroups)
    put("cls.hp_changed_cases", len(cost))
    put("cls.hp_cost_min", min(-c for c in cost))
    put("cls.hp_cost_max", max(-c for c in cost))
    # learned rules of Table 9 (Category III): thresholds per seed, from the rule specification
    Ru = rd("exp_J_cls_rules.csv")
    for ds, g in Ru[Ru.rule == "empirical"].groupby("dataset"):
        sp = g.spec.dropna().str.extract(r"^(\w+) (<=|>=) ([\d.]+)")
        for op, tag in (("<=", "le"), (">=", "ge")):
            v = sp[sp[1] == op][2].astype(float)
            if len(v):
                put(f"clsrules.{ds}.{tag}.min", v.min())
                put(f"clsrules.{ds}.{tag}.max", v.max())
                put(f"clsrules.{ds}.{tag}.seeds", len(v))
                put(f"clsrules.{ds}.{tag}.mode", v.mode().min())
                put(f"clsrules.{ds}.{tag}.mode_seeds", (v == v.mode().min()).sum())
                for k, x in enumerate(sorted(v[v != v.mode().min()])):
                    put(f"clsrules.{ds}.{tag}.other{k}", x)
    put("clsrules.credit.flagged", Ru[Ru.dataset == "credit"].test_flagged.sum())
    put("clsrules.credit.rules", Ru[Ru.dataset == "credit"].spec.notna().sum())

    # ------------------------------------------------------------------ deep extension
    Dm = rd("cls_deep/exp_J_cls_models.csv")
    key = ["dataset", "seed", "rule", "config", "family"]
    mm = J.merge(Dm, on=key, suffixes=("", "_d"))
    put("deep.repro_rows", len(mm))
    diff = max((mm[c] - mm[c + "_d"]).abs().max() for c in ("val_rep", "val_att", "test_rep", "test_att", "w"))
    e = math.floor(math.log10(diff))
    put("deep.repro_max_diff_mantissa", diff / 10 ** e)
    put("deep.repro_max_diff_exponent", -e)
    deep = {"resnet", "ft_transformer"}
    fam = Dm.groupby(["dataset", "rule", "family"]).test_att.mean().reset_index()
    gaps = []
    for (ds, ru), g in fam.groupby(["dataset", "rule"]):
        bd = g[g.family.isin(deep)].test_att.max()
        bo = g.test_att.max()
        put(f"deep.best.{ds}.{ru}.deep", bd)
        put(f"deep.best.{ds}.{ru}.all", bo)
        if ds in ("bank", "adult"):
            gaps.append(bo - bd)
    put("deep.gap_bank_adult_min", min(gaps))
    put("deep.gap_bank_adult_max", max(gaps))
    rr = Dm[(Dm.dataset == "readmission") & (Dm.rule == "documented")]
    adet = rr.groupby("family").A_ad.mean()
    bias = (rr.test_rep - rr.test_att).groupby(rr.family).mean()
    for f in deep:
        put(f"deep.readmission.A_det.{f}", adet[f])
        put(f"deep.readmission.bias.{f}", bias[f])
    put("deep.readmission.bias_other_min", bias.drop(list(deep)).min())
    put("deep.readmission.bias_other_max", bias.drop(list(deep)).max())
    Id = rd("cls_deep/exp_J_cls_improvement.csv")
    put("deep.share_min", Id[Id.family.isin(deep)].share_from_determined.min())
    put("deep.share_max", Id[Id.family.isin(deep)].share_from_determined.max())
    put("deep.hp_changed_cases", len(hp_costs(Dm)))
    secs = [int(s) for s in re.findall(r"#\d+ (\d+)s\s*$",
                                       open(os.path.join(R, "cls_deep", "log.txt"), encoding="utf-8").read(),
                                       flags=re.M)]
    put("deep.fit_configs", len(secs))
    put("deep.fit_hours", sum(secs) / 3600)

    # ------------------------------------------------------------------ two-count disclosure (L1)
    O = rd("exp_A_ovr_auc.csv")
    Ob = O[(O.model != "FluSight-equal_cat") & O.cls.isin(["large_decrease", "decrease"])].dropna(subset=["A_rep"])
    G = rd("exp_G_ladder_models.csv")
    Hm = rd("exp_H_fsn_models.csv")
    tcol = {0.001: "0.001", 0.01: "0.01", 0.05: "0.05"}
    for t in sorted(G.t.unique()):
        Gt = G[np.isclose(G.t, t)]
        boards = []
        for (s, c), d in Ob.groupby(["season", "cls"]):
            g = Gt[(Gt.season == s) & (Gt.cls == c)].set_index("model")
            if all(m in g.index for m in d.model):
                boards.append((dict(zip(d.model, d.A_rep)), g.att_lo.to_dict(), g.att_hi.to_dict()))
        cert, rev = ladder_counts(boards)
        tag = tcol[min(tcol, key=lambda x: abs(x - t))]
        put(f"twocount.flusight.t{tag}.certified", cert)
        put(f"twocount.flusight.t{tag}.rev_id", len(rev))
        put(f"twocount.flusight.t{tag}.contains", Gt.contains.all())
        boards, contains = [], True
        for _, d in Hm.groupby(["season", "tau"]):
            lo, hi = {}, {}
            for _, x in d.iterrows():
                dlo, dhi = certify.ladder_det_interval(x[f"z_{tag}"], x[f"q_{tag}"])
                lo[x.model], hi[x.model] = certify.ladder_att_interval(x.A_rep, x.rho, dlo, dhi)
                contains &= lo[x.model] - 1e-9 <= x.A_att <= hi[x.model] + 1e-9
            boards.append((dict(zip(d.model, d.A_rep)), lo, hi))
        cert, rev = ladder_counts(boards)
        put(f"twocount.fsn.t{tag}.certified", cert)
        put(f"twocount.fsn.t{tag}.rev_id", len(rev))
        put(f"twocount.fsn.t{tag}.rev_id_with_seven", sum(i in seven or j in seven for i, j in rev))
        put(f"twocount.fsn.t{tag}.contains", contains)
    width = 1 - Hm["z_0.01"] - Hm["q_0.01"] + 2 * Hm["z_0.01"] * Hm["q_0.01"]
    in7 = Hm.model.isin(seven)
    put("fsn.width_seven", width[in7].median())
    put("fsn.width_others", width[~in7].median())

    # ------------------------------------------------------------------ FluSight details
    Sp = rd("exp_A_reorder_significance.csv")
    Sp = Sp[Sp.metric.str.startswith("AUC")]
    put("flusight.sep.reordered", len(Sp))
    put("flusight.sep.before", Sp.separated_rep.sum())
    put("flusight.sep.after_only", (Sp.separated_cor & ~Sp.separated_rep).sum())
    Mu = rd("exp_A_multiplicity.csv")
    put("flusight.mult.pairs", len(Mu))
    put("flusight.mult.reordered", Mu.reordered.sum())
    for c in ("holm_rep", "holm_att", "bh_rep", "bh_att"):
        put(f"flusight.mult.{c}", (Mu.reordered & Mu[c]).sum())
    bh = Mu[Mu.reordered & (Mu.bh_rep | Mu.bh_att)]
    put("flusight.mult.bh_any", len(bh))
    put("flusight.mult.bh_large_decrease", (bh.metric == "AUC[large_decrease]").sum())
    put("flusight.mult.bh_uvaflux", (bh.i.str.startswith("UVAFluX") | bh.j.str.startswith("UVAFluX")).sum())
    # median A_det over all models of the large-decrease boards (references included, as in the
    # experimental log), in the seasons that score UVAFluX-Ensemble
    ld = O[O.cls == "large_decrease"]
    uva = set(ld[ld.model == "UVAFluX-Ensemble"].dropna(subset=["A_det"]).season)
    md = ld[ld.season.isin(uva)].groupby("season").A_det.median()
    put("flusight.ld.median_team_adet_min", md.min())
    put("flusight.ld.median_team_adet_max", md.max())
    # skill by horizon (non-reference teams: the uniform reference FluSight-equal_cat excluded)
    Tm = rd("exp_A_season_team.csv")
    Tm = Tm[Tm.model != "FluSight-equal_cat"]
    for s, g in Tm.groupby("season"):
        put(f"flusight.skill.{s}.teams", len(g))
        put(f"flusight.skill.{s}.items", g["items"].iloc[0])
    Sl = rd("exp_A_season_slopes.csv")
    for cl, g in Sl.groupby("cluster"):
        put(f"flusight.slopes.{cl}.n", len(g))
        put(f"flusight.slopes.{cl}.steeper", (g.slope_diff < 0).sum())
        put(f"flusight.slopes.{cl}.sig", (g.slope_diff_hi < 0).sum())
        put(f"flusight.slopes.{cl}.sig_positive", (g.slope_diff_lo > 0).sum())
        for s, h in g.groupby("season"):
            put(f"flusight.slopes.{cl}.{s}.sig", (h.slope_diff_hi < 0).sum())
            put(f"flusight.slopes.{cl}.{s}.n", len(h))
    Dc = rd("exp_A_skill_decomp.csv")
    Dc = Dc[Dc.model != "FluSight-equal_cat"]
    put("flusight.gap.cells", len(Dc))
    put("flusight.gap.positive", (Dc.gap > 0).sum())
    put("flusight.gap.deflation_share_median", (Dc.deflation / Dc.gap).median())
    Rg = rd("exp_G_reference_gap.csv")
    cl = Rg[Rg.reference == "climatology"]
    put("flusight.clim.gap_median", cl.gap.median())
    put("flusight.clim.gap_q25", cl.gap.quantile(0.25))
    put("flusight.clim.gap_q75", cl.gap.quantile(0.75))
    put("flusight.clim.mean_mr_median", cl.mean_mr.median())
    put("flusight.uniform.mean_mr_median", Rg[Rg.reference == "uniform"].mean_mr.median())
    Rs = rd("exp_A_rule_sensitivity.csv")
    spec = Rs[Rs.variant == "as specified"].set_index("horizon").gap
    safe = Rs[(Rs.counterexamples == 0) & (Rs.variant != "as specified") & ~Rs.variant.str.startswith("count-only")]
    put("flusight.sens.safe_max_change", (safe.gap - safe.horizon.map(spec)).abs().max())
    put("flusight.sens.safe_variants", safe.variant.nunique())
    # FSN skill over the season (median over models, by phase)
    Fs = rd("exp_H_fsn_skill.csv").groupby("phase")[["deflation", "support_error"]].median()
    put("fsn.skill.deflation_first", Fs.deflation.iloc[0])
    put("fsn.skill.deflation_max", Fs.deflation.max())
    put("fsn.skill.support_error_first", Fs.support_error.iloc[0])
    put("fsn.skill.support_error_min", Fs.support_error.min())

    # ------------------------------------------------------------------ grid, lineages, ICLR
    Gv = rd("exp_O_grid_vintage_units.csv")
    rev_ = (Gv.base_rt - Gv.base_final).abs()
    put("grid.revision_median", rev_.median())
    put("grid.revision_p95", rev_.quantile(0.95))
    Bs = rd("exp_B_grid_scorers.csv")
    learned = ["logistic_regression", "gradient_boosting", "mlp", "random_forest", "lightgbm", "xgboost"]
    Bl = Bs[Bs.scorer.isin(learned)]
    am = Bl.groupby(["domain", "scorer"]).A_det.mean()
    put("grid.learned.adet_mean_min", am.min())
    put("grid.learned.adet_mean_max", am.max())
    bm = Bl.groupby(["domain", "scorer"]).bias.mean()
    for dom, tag in (("electricity generation share", "electricity"), ("vaccination coverage share", "vaccination")):
        put(f"grid.learned.bias_{tag}_min", bm[dom].min())
        put(f"grid.learned.bias_{tag}_max", bm[dom].max())
    Cx = rd("exp_B_counterexample_check.csv")
    vx = Cx[Cx.domain == "vaccination coverage share"]
    put("grid.vaccination.settings", len(vx))
    put("grid.vaccination.settings_with_cex", (vx.counterexamples > 0).sum())
    put("grid.vaccination.max_cex_per_setting", vx.counterexamples.max())
    # lineage robust certificates (Amendment 4): misses charged at 1/N
    Fp = rd("exp_F_nextstrain_pairs.csv")
    Pv = rd("exp_P_lineage_vintage_audit.csv").iloc[0]
    lg = open(os.path.join(R, "log_nextstrain.txt"), encoding="utf-8").read()
    ex, pos = map(int, re.search(r"examples (\d+) positives (\d+)", lg).groups())
    tot_c = tot_r = 0
    for sp, g in Fp.groupby("split"):
        rr_ = g.rho.iloc[0] + Pv.final_only / (ex - pos)
        put(f"lineage.{sp}.rho_robust", rr_)
        put(f"lineage.{sp}.certified", g.certified.sum())
        put(f"lineage.{sp}.certified_robust", (g.d_rep.abs() > rr_).sum())
        tot_c += g.certified.sum()
        tot_r += (g.d_rep.abs() > rr_).sum()
    put("lineage.certified", tot_c)
    put("lineage.certified_robust", tot_r)
    put("lineage.disagree", Pv.final_only + Pv.rt_only)
    Ic = rd("rebuild_iclr/exp_aiscientist_counts.csv").iloc[0]
    put("iclr.cp95", cp_upper(int(Ic.determined_accepted), int(Ic.determined)))
    Il = rd("rebuild_iclr/exp_aiscientist_leaderboard.csv")
    put("iclr.loss_min", (Il.reported - Il.corrected).min())
    put("iclr.loss_max", (Il.reported - Il.corrected).max())

    # ------------------------------------------------------------------ controlled study D1
    import synthetic_study  # noqa: E402  (only its generator's default number of models)
    k = inspect.signature(synthetic_study.gen_binary).parameters["K"].default
    D1 = rd("exp_D_binary.csv")
    put("d1.models", k)
    put("d1.cells", len(D1))
    put("d1.draws", D1.reps.sum())
    put("d1.pairs", D1.reps.sum() * k * (k - 1) // 2)
    put("d1.certified_and_reordered", D1.certified_and_reordered.sum())
    put("d1.max_share_certified_at_min_rho", D1[D1.rho == D1.rho.min()].share_certified.max())

    # ------------------------------------------------------------------ write
    os.makedirs(os.path.join(R, "derived"), exist_ok=True)
    path = os.path.join(R, "derived", "paper_derived.csv")
    pd.DataFrame(sorted(out.items()), columns=["key", "value"]).to_csv(path, index=False)
    print(f"wrote {path}: {len(out)} values")


if __name__ == "__main__":
    main()
