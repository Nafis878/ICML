"""Source of every number printed in the paper (read by code/audit_numbers.py).

Each claim is a regex over the whitespace-normalised LaTeX of one file (comments, citation and
reference keys removed); each capture group is one printed value and gets one spec:
  res(expr)  a logged result: expr is evaluated with csv(rel), at(rel, col, **row), where(rel,
             **row), tot(key) (results/derived/paper_totals.csv and paper_derived.csv), rx/rxn(rel,
             pattern) and js(rel), all relative to --results; scale=100 for percentages, abs=True
             to compare magnitudes
  par(expr)  a setting fixed before the analysis, read from protocol/ or code/ (root REPO)
  MATH       a mathematical constant, index or exponent
  ID         an identifier: a year, version, label, date or dataset name
  CITED      a number reported by a cited paper; the note says where it was checked
Values are never typed here: every res/par expression reads them from a file.

seq(file, anchor, *specs) claims the len(specs) numbers that follow the literal text `anchor`;
after= restricts the search to text after another literal (for repeated table rows).
"""
import re

M = "paper/paper.tex"
A = "paper/theory_appendix.tex"
MATH = dict(kind="math")
ID = dict(kind="id")
CITED = dict(kind="cited")

NUM = (r"(?:(?<![A-Za-z\\\d.])|(?<=\\ge)|(?<=\\le)|(?<=\\geq)|(?<=\\leq)|(?<=\\times)"
       r"|(?<=\\approx)|(?<=\\to)|(?<=\\pm))(?:\d+(?:\{,\}\d{3})*(?:\.\d+)?|\.\d+)(?!\d)")


def res(expr, **kw):
    return dict(kind="result", expr=expr, **kw)


def par(expr, **kw):
    return dict(kind="param", expr=expr, **kw)


def claim(file, regex, *specs, count=1, note=""):
    return dict(file=file, re=regex, specs=list(specs), count=count, note=note)


def seq(file, anchor, *specs, after=None, gap=300, count=1, note=""):
    pre = "" if after is None else re.escape(after) + ".*?"
    body = "".join(r".{0,%d}?(%s)" % (gap, NUM) for _ in specs)
    return claim(file, pre + re.escape(anchor) + body, *specs, count=count, note=note)


def T(key, pct=False, **kw):
    """A value from results/derived (paper_totals.py, paper_derived.py)."""
    return res(f"tot({key!r})", **({"scale": 100.0} if pct else {}), **kw)


def X(expr, pct=False, **kw):
    return res(expr, **({"scale": 100.0} if pct else {}), **kw)


def AT(rel, col, pct=False, **row):
    return X(f"at({rel!r}, {col!r}, **{row!r})", pct=pct)


def CODE(path, pattern, transform="{}", group=1):
    """A constant read from a file under the repository root (code or protocol text)."""
    return par(transform.format(f"float(rx({path!r}, {pattern!r}, {group}, REPO))"))


def JS(path, expr, scale=1):
    """A setting of a protocol JSON file, e.g. JS(CJ, "['seeds'][0]")."""
    return par(f"{scale} * js({path!r}, REPO){expr}")


def SAME(a, b, dec, pct=False):
    """One printed value standing for two results: a's value if a and b agree when rounded to the
    printed number of decimals dec (in percent if pct), else NaN, which fails the value check."""
    s = 100 if pct else 1
    return X(f"({a}) if round(({a}) * {s}, {dec}) == round(({b}) * {s}, {dec}) else float('nan')", pct=pct)


# frequently used sources
KGM = "kg/exp_R_kg_metrics.csv"
KGRHO = "at('kg/exp_R_kg_metrics.csv', 'rho', model='transe')"
PRHO = "prophet/exp_Q_prophet_rho.csv"
PSET = "prophet/exp_Q_prophet_settled.csv"
PCERT = "prophet/exp_Q_prophet_certificates.csv"
PMKT = "prophet/exp_Q_prophet_market.csv"
CLS = "exp_J_cls_summary.csv"
RT = "exp_I_flusight_realtime_summary.csv"
MDB = "exp_M_disclosure_bits_summary.csv"
READLOG = "log_uci_readmission.txt"
ALPHA_FSN = CODE("code/fsn_membership_audit.py", r"def cp_upper\(k, n, alpha=([\d.]+)\)", "100*(1-{})")
MINCC = CODE("code/flusight_analysis.py", r"MIN_COUNT_CHANGE = (\d+)")
KG_MULTI = X(r"rxn('kg/log.txt', r'multi_pos_offsets.: (\d+)')")
READ_EXP = X(f"rxn({READLOG!r}, r'expired ([\\d,]+)')")
READ_EXP_POS = X(f"rxn({READLOG!r}, r'expired [\\d,]+ \\(positive (\\d+)\\)')")
CJ = "protocol/classification.json"
CDJ = "protocol/classification_deep.json"
GPJ = "protocol/protocol.json"
DUR0 = CODE(CJ, r"duration == (\d+)")
CP95_CLS = CODE(CJ, r"one-sided (\d+)% Clopper")
ICLR_MAX = CODE("code/iclr_reviewer_analysis.py", r"np\.nanmax\(M, axis=1\) <= (\d+)")
LIN_DET = CODE("code/nextstrain_lineages.py", r'X\["det"\] = X\.f0 > ([\d.]+)')
PCT95_SLOPE = CODE("code/flusight_support.py", r'"slope_diff_lo": np\.percentile\(diff, ([\d.]+)\)', "100-2*{}")
PLV = "exp_P_lineage_vintage_audit.csv"
GVA = "exp_O_grid_vintage_audit.csv"
GVU = "exp_O_grid_vintage_units.csv"
DCF = "exp_S_data_counts.csv"
IC = "rebuild_iclr/exp_aiscientist_counts.csv"
RCERT = "exp_I_fsn_robust_cert.csv"
KGRULE = "kg/exp_R_kg_rule.csv"
KGC = "kg/exp_R_kg_certificates.csv"
OVR = "exp_A_ovr_auc.csv"
SD = "exp_A_skill_decomp.csv"
RS = "exp_A_rule_sensitivity.csv"
COV = "exp_A_season_coverage.csv"
FIX3 = "exp_fix3_reconcile.json"
DSUM = "cls_deep/exp_J_cls_summary.csv"
DPS = "cls_deep/exp_J_deep_pairs_summary.csv"
HM = "exp_H_fsn_models.csv"
GL = "exp_G_ladder_models.csv"
CR = "exp_C_readmission.csv"
KS = "exp_K_synthetic_membership.csv"
D1F = "exp_D_binary.csv"
MC = "exp_D_multiclass.csv"
MI = "exp_D_misid.csv"
POP = "exp_D_population.csv"
SEAS3 = ["2023-24", "2024-25", "2025-26"]
SEAS4 = SEAS3 + ["2026-27"]


def DCV(q):
    return AT(DCF, "value", quantity=q)


def TSET(k):
    """The k-th two-count threshold t (exp_G_ladder_models.csv)."""
    return X(f"sorted(set(csv({GL!r}).t))[{k}]")


def CLSRULE(ds, ru):
    return [AT(CLS, c, dataset=ds, rule=ru) for c in ("flagged_total", "counterexamples", "eps_upper95_max")]


def CLSROW(ds, ru, msrc):
    w = dict(dataset=ds, rule=ru)
    cols = ["rho_med", "bias_mean", "winner_changed", "seeds", "val_selection_changed", "seeds", "kendall_med",
            "kendall_min", "reordered", "reordered_sig_rep_holm", "sig_status_changed", "certified_l0"]
    return [AT(CLS, c, **w) for c in cols] + [
        AT(MDB, "cert_K8", source=msrc),
        X(f"at({CLS!r}, 'cert_l0_and_reordered', dataset={ds!r}, rule={ru!r}) + at({MDB!r}, 'rev_id_K8', source={msrc!r})")]


def PRV(col, k):
    return X(f"at('exp_J_cls_prev_summary.csv', {col!r}, dataset='readmission', rule='documented', "
             f"fraction=js({CJ!r}, REPO)['prevalence_fractions'][{k}])")


def STAB(anchor, g, keys):
    return seq(M, anchor, *[T(f"{g}.{k}") for k in keys], after="this row is excluded from every total.")


K_ALL = ["boards", "rho_med", "kendall_med", "kendall_min", "win", "reversed", "pairs", "leaders_med", "L0", "K8",
         "K8_rev_id"]
K_ONE = [k for k in K_ALL if k != "kendall_min"]

CLAIMS = [
    # ------------------------------------------------------------------ abstract
    seq(M, "nine-season influenza forecasting benchmark", T("fsn.final.holm")),
    seq(M, "three bits per model certify", T("pooled_ratio_K8_over_L0"), count=2),
    seq(M, "as the scores alone (", T("FluSight Network.ratio_K8_over_L0")),
    # ------------------------------------------------------------------ Figure 1 and introduction
    seq(M, "and the plan of the paper.}", ID, ID, ID, ID, note="stage labels 1-4"),
    seq(M, "On the final data, $", T("flusight.det_final"), T("flusight.lenient.rows")),
    seq(M, "$M_i=wH_i+(", MATH),
    seq(M, "link-prediction benchmark, $", X(KGRHO, pct=True)),
    seq(M, "order none of the $", X("len(where('kg/exp_R_kg_rankmetric_pairs.csv', metric='MRR'))"),
        count=2),
    seq(M, "pairs of six released models, and $", T("kg.mrr_gap_share_transe_min", pct=True),
        T("kg.mrr_gap_share_transe_max", pct=True)),
    seq(M, "On an influenza forecasting benchmark, $", T("fsn.final.holm")),
    # ------------------------------------------------------------------ Section 2
    seq(M, r"with outcome $Y\in\{", MATH, MATH),
    seq(M, r"For a threshold label $Y=\mathbf ", MATH, MATH, MATH),
    seq(M, r"$f_t\ge U/g\Rightarrow Y=", MATH),
    seq(M, "a function of counts only: $w=", MATH, MATH, MATH),
    # ------------------------------------------------------------------ Section 3
    seq(M, r"dynamic programming over subsets for $K\le",
        CODE("code/supportaudit/certify.py", r"max_models=(\d+)")),
    # ------------------------------------------------------------------ Section 4
    seq(M, r"with spacing $\delta=", MATH, MATH),
    seq(M, "confine $R=(R_", MATH),
    seq(M, "of weight $c_{ij}$, $", MATH),
    seq(M, r"$u_i$ and $i\to", MATH),
    # ------------------------------------------------------------------ Table 1
    seq(M, r"& fall $\ge", CODE("code/flusight_analysis.py", r"MIN_COUNT_CHANGE = (\d+)"),
        T("flusight.rho_min"), T("flusight.rho_max"), T("flusight.det_final_cex"), T("flusight.det_final"),
        T("flusight.lenient.realtime_counterexamples"), T("flusight.lenient.realtime_flagged")),
    seq(M, r"running maximum already $\ge\tau$ &", T("fsn.final.rho_min"), T("fsn.final.rho_max"),
        T("fsn.final_contradictions"), T("fsn.membership.rt_cex"), T("fsn.membership.rt_flags")),
    seq(M, "never linked by the relation's WordNet pointer & I &", X(KGRHO), T("kg.rule_violations"),
        T("kg.triples"), ID, note="WordNet 3.0"),
    seq(M, "market settled before the snapshot & I &",
        AT(PRHO, "rho", slice="paper window", rule="settled_before"),
        X(f"at({PSET!r}, 'settled_before', scope='all events') - at({PSET!r}, 'result_disagree', scope='all events')"),
        AT(PSET, "settled_before", scope="all events")),
    seq(M, "Readmission (UCI) & readmitted within", ID, X("csv('exp_C_readmission.csv').rho.iloc[0]"),
        X(f"rxn({READLOG!r}, r'expired [\\d,]+ \\(positive (\\d+)\\)')"),
        X(f"rxn({READLOG!r}, r'expired ([\\d,]+)')"), note="30-day label"),
    seq(M, "rule learned on the training split & III &", T("cls.learned.rho_min"), T("cls.learned.rho_max"),
        T("cls.learned.cex"), T("cls.learned.flagged")),
    seq(M, "bounded share or rating", T("table1.others.rho_min"), T("table1.others.rho_max"),
        X("csv('exp_B_grid_settings.csv').query(\"domain == 'electricity generation share'\").counterexamples.sum()"
          " + csv('exp_F_nextstrain_summary.csv').counterexamples.sum()"
          " + at('rebuild_iclr/exp_aiscientist_counts.csv', 'determined_accepted')"),
        note="electricity, lineages and ICLR counterexamples"),
    # ------------------------------------------------------------------ 5.1 hubs
    seq(M, "holds forecasts of $", T("fsn.models")),
    seq(M, "the baseline count is revised in $", T("flusight.revised_share_min", pct=True),
        T("flusight.revised_share_max", pct=True), T("fsn.backfill.region_seasons")),
    seq(M, "They certify $", T("fsn.final.certified"), T("fsn.final.pairs")),
    seq(M, r"\textsf{large decrease} ($\rho\approx", T("flusight.ld.rho_med")),
    seq(M, "where the theory says.} On FSN, $", T("fsn.final.strict")),
    seq(M, "once determined units are removed. For $", T("fsn.final.holm"), T("fsn.final.boot"),
        T("fsn.rt.holm")),
    seq(M, r"Seven models with median $\Adet<", CODE("code/paper_derived.py", r"med\[med < ([\d.]+)\]"),
        T("fsn.final.seven_share_pairs", pct=True), T("fsn.final.seven_share_holm", pct=True),
        T("fsn.rt.seven_share_holm", pct=True), T("FluSight.reversed"), T("FluSight.pairs")),
    seq(M, "the naive certificate (final $\\rho$) certifies $",
        AT(RT, "cert_naive", vintage="lenient", metric="AUC[decrease]"),
        AT(RT, "pairs", vintage="lenient", metric="AUC[decrease]"),
        AT(RT, "cert_robust", vintage="lenient", metric="AUC[decrease]")),
    seq(M, "reorders. On FSN, $", T("fsn.membership.rt_cex"), T("fsn.membership.rt_flags"),
        T("fsn.membership.rt_cex_cp95"), ALPHA_FSN,
        AT("exp_I_fsn_robust_cert.csv", "certified_robust"),
        AT("exp_I_fsn_robust_cert.csv", "certified_published")),
    # ------------------------------------------------------------------ 5.2 link prediction
    seq(M, "ranked against all $", X(r"rxn('kg/log.txt', r'entities (\d+)')")),
    seq(M, "Reading all $", T("kg.pointers"), ID, note="WordNet 3.0"),
    seq(M, "cannot be the answer. None of the $", T("kg.triples")),
    seq(M, "Category~I, with $\\rho=", X(KGRHO)),
    seq(M, "reproduce $", T("kg.reproduced_3dp"), T("kg.published_values"),
        X(r"rxn('kg/log.txt', r'queries \d+/(\d+)')")),
    seq(M, "because only $", X("at('kg/exp_R_kg_rankmetric_bounds.csv', 'share_queries_no_infeasible', metric='MRR', model='transe')", pct=True)),
    seq(M, "consistent with an honest MRR of $",
        X("where('kg/exp_R_kg_rankmetric_bounds.csv', metric='MRR').upper.min()")),
    seq(M, "kernel mean, and at $\\rho=", X(KGRHO)),
    seq(M, "AUC; one Hits@", ID, note="metric name Hits@10"),
    seq(M, "(paired bootstrap over test triples, $B=", CODE("code/kg_pos_study.py", r'"--boot", type=int, default=(\d+)')),
    seq(M, "TransE's MRR rises from $", AT(KGM, "MRR_rep", model="transe"), AT(KGM, "MRR_hon", model="transe"),
        ID, AT(KGM, "H1_rep", model="transe"), AT(KGM, "H1_hon", model="transe"),
        T("kg.mrr_gap_share_transe_min", pct=True), T("kg.mrr_gap_share_transe_max", pct=True),
        note="ID: metric name Hits@1"),
    seq(M, "own entity in $", AT(KGM, "top_is_anchor", pct=True, model="transe"),
        AT(KGM, "top_is_infeasible_anchor", pct=True, model="transe")),
    seq(M, "Those queries carry $", T("kg.transe.gain_share_infeasible_anchor", pct=True)),
    # ------------------------------------------------------------------ 5.3 Prophet Arena
    seq(M, "ranks $", T("prophet.llms")),
    seq(M, "On the benchmark's public sample of $", AT(PSET, "events", scope="all events"),
        AT(PSET, "settled_before", scope="all events"), AT(PSET, "markets", scope="all events"),
        T("prophet.settled_median_hours"),
        AT(PRHO, "rho", slice="paper window", rule="settled_before"),
        CODE("code/prophet_certify.py", r"rho_lo=np\.quantile\(bs, ([\d.]+)\)", "100*(1-2*{})"),
        AT(PRHO, "rho_lo", slice="paper window", rule="settled_before"),
        AT(PRHO, "rho_hi", slice="paper window", rule="settled_before")),
    seq(M, "on the leaderboard's published table they order $",
        AT(PCERT, "certified", slice="paper window", rho_used="rho"),
        AT(PCERT, "pairs", slice="paper window", rho_used="rho"),
        AT(PCERT, "possible_winners", slice="paper window", rho_used="rho"), T("prophet.entries")),
    seq(M, "interval's lower end. Settled markets add $", AT(PMKT, "penalty_rho_times_R", slice="paper window", liquidity_filter=False),
        T("prophet.best_llm_gap")),
    # ------------------------------------------------------------------ 5.4 classification
    seq(M, "Five UCI datasets: Diabetes~", ID, note="dataset name Diabetes 130-US"),
    seq(M, "three configurations each give $",
        par("sum(len(v) for v in js('protocol/classification.json', REPO)['models'].values())"),
        X("csv('exp_J_cls_selection.csv').pairs.max()")),
    seq(M, "only readmission has a material documented rule ($\\rho\\approx",
        AT(CLS, "rho_med", dataset="readmission", rule="documented"),
        T("cls.learned.cex"), T("cls.learned.flagged")),
    seq(M, "On all $", T("classification.boards")),
    seq(M, "best family, and Kendall's $\\tau$ is at least $", T("classification.kendall_min")),
    seq(M, "Yet reported AUC is inflated by up to $", T("cls.bias_max"),
        AT(CLS, "sig_status_changed", dataset="readmission", rule="documented"),
        AT(CLS, "sig_status_changed", dataset="bank", rule="empirical"),
        T("cls.improvement.share_from_determined_min", pct=True),
        T("cls.improvement.share_from_determined_max", pct=True)),
    # ------------------------------------------------------------------ Table 2 and 5.5
    seq(M, "with three bits per model (K$=", MATH, count=2, note="three bits: K=8 levels"),
    seq(M, "& leaders & L0 & K$=", MATH, count=2, note="three bits: K=8 levels"),
    *[seq(M, anchor, *[T(f"{g}.{k}") for k in keys], after="Four others: readmission cross-validation")
      for anchor, g, keys in [
          ("FluSight (II, ", "FluSight", ["boards", "rho_med", "win", "reversed", "pairs", "leaders_med", "L0", "K8", "K8_rev_id"]),
          ("FSN (II, ", "FluSight Network", ["boards", "rho_med", "win", "reversed", "pairs", "leaders_med", "L0", "K8", "K8_rev_id"]),
          ("WN18RR, AUC (I, ", "WN18RR AUC", ["boards", "rho_med", "win", "reversed", "pairs", "leaders_med", "L0", "K8", "K8_rev_id"]),
          ("Classif.\\ (I/III, ", "classification", ["boards", "rho_med", "win", "reversed", "pairs", "leaders_med", "L0", "K8", "K8_rev_id"]),
          ("Four others (", "others", ["boards", "rho_lo", "rho_hi", "win", "reversed", "pairs", "L0", "K8", "K8_rev_id"]),
      ]],
    seq(M, "Prophet A.\\ (I, ", X(f"len(where({PCERT!r}, slice='paper window', rho_used='rho'))"),
        T("Prophet Arena.rho_med"), T("Prophet Arena.pairs"), T("Prophet Arena.leaders_med"), T("Prophet Arena.L0"),
        after="Four others: readmission cross-validation"),
    seq(M, "honest leader, and on $", T("boards.rho_gt_025.all_rankings"), T("boards.rho_gt_025"),
        CODE("code/paper_derived.py", r"ok\.rho_eff > ([\d.]+)"),
        CODE("code/supportaudit/certify.py", r"max_models=(\d+)")),
    seq(M, "reported leader on $", T("FluSight Network.win"), T("FluSight Network.boards")),
    seq(M, "Three bits per model certify $", T("FluSight Network.K8"), T("FluSight Network.L0"),
        AT("exp_L_ranking_stability_summary.csv", "l1_certified", source="FluSight Network (II)"),
        T("FluSight Network.K8_rev_id"), T("table2.K8"), T("table2.L0"),
        AT(MDB, "rev_id_K64", source="FluSight Network"), AT(MDB, "rev_holm_id_K64", source="FluSight Network"),
        T("fsn.final.holm")),
    seq(M, "one disagreement rate per pair ($D_{ij}$ between $", T("kg.disagree_min"), T("kg.disagree_max"),
        X("int(where('kg/exp_R_kg_certificates.csv', disclosure='pairwise disagreement').certified.sum())"),
        T("WN18RR AUC.pairs"),
        X("int(where('kg/exp_R_kg_certificates.csv', disclosure='K=8 levels').certified.sum())"),
        X("int(where('kg/exp_R_kg_certificates.csv', disclosure='K=16 levels').certified.sum())")),
    seq(M, "falsely certifies up to $",
        X("where('exp_K_synthetic_membership.csv', certificate='naive', fn=0.1).false_cert_per_pair.max()", pct=True),
        X("sorted(set(csv('exp_K_synthetic_membership.csv').fn))[1]", pct=True),
        CODE("code/synthetic_membership.py", r"def cp_upper\(k, n, alpha=([\d.]+)\)", "100*{}")),
    seq(M, "are stricter: $", AT("exp_N_hub_population.csv", "population_certified_holm", hub="FluSight Network"),
        AT("exp_N_hub_population.csv", "pairs", hub="FluSight Network"),
        AT("exp_N_hub_population.csv", "population_certified_holm", hub="FluSight"),
        AT("exp_N_hub_population.csv", "pairs", hub="FluSight")),
    # ------------------------------------------------------------------ Figure 2
    seq(M, "item with last week's count of $", ID,
        CODE("code/flusight_analysis.py", r"MIN_COUNT_CHANGE = (\d+)"), ID, ID,
        AT("exp_L_ranking_stability.csv", "K", source="FluSight (II)", board="2024-25 decrease"),
        AT("exp_L_ranking_stability.csv", "rho_eff", source="FluSight (II)", board="2024-25 decrease"),
        AT("exp_L_ranking_stability.csv", "l0_possible_winners", source="FluSight (II)", board="2024-25 decrease"),
        T("fig2c.pairs"),
        note="6: illustrative count of the schematic panel A; 2024-25: season of panel B"),
    # ------------------------------------------------------------------ Discussion, limitations
    seq(M, "the released models keep their order once those candidates are removed, and about $",
        T("kg.mrr_gap_share_transe_mean", pct=True)),
    seq(M, "for the electricity grid only on origins", ID, ID, note="years 2020-22"),
    seq(M, "we score six released models from", ID, X(r"rxn('kg/log.txt', r'multi_pos_offsets.: (\d+)')"),
        note="2020: release year of the LibKGE checkpoints"),
    seq(M, "with the WordNet~", ID, AT(PSET, "events", scope="all events"), note="WordNet 3.0"),

    # ================================================================== appendix
    # ------------------------------------------------------------------ Table 6 (feasibility audit)
    seq(M, "timing auditable only for origins ", X(f"csv({GVU!r}).origin.min()"), X(f"csv({GVU!r}).origin.max() % 100")),
    seq(M, r"decrease categories need a count fall $\ge", MINCC, MINCC, MATH, MATH,
        T("flusight.det_final_cex"), T("flusight.det_final"), T("flusight.lenient.realtime_counterexamples"),
        T("flusight.lenient.realtime_flagged"), T("flusight.revised_share_min", pct=True),
        T("flusight.revised_share_max", pct=True), T("flusight.lenient.no_vintage_share", pct=True),
        note="10^5: rates per 100,000"),
    seq(M, "ILINet revised; vintages for all ", T("fsn.backfill.region_seasons"), T("fsn.final_contradictions"),
        T("fsn.membership.rt_cex"), T("fsn.membership.rt_flags"), T("fsn.membership.rt_cex_cp95"),
        T("fsn.membership.differ"), T("fsn.membership.units"), AT(RCERT, "e_bar"), AT(RCERT, "certified_robust"),
        AT(RCERT, "certified_published")),
    seq(M, "Readmission (UCI ", ID,
        *[CODE(CJ, r"discharge_disposition_id in \{(\d+),(\d+),(\d+),(\d+)\}", group=g) for g in (1, 2, 3, 4)],
        READ_EXP_POS, READ_EXP, note="296: UCI dataset id"),
    seq(M, "Bank (UCI ", ID, DUR0, DCV("bank_duration0_yes"), DCV("bank_duration0"), MATH,
        X(r"-round(math.log10(at('exp_S_data_counts.csv', 'value', quantity='bank_duration0')"
          r" / (rxn('log_classification.txt', r'== bank: n ([\d,]+)')"
          r" - rxn('log_classification.txt', r'== bank: n [\d,]+, positives ([\d,]+)'))))"),
        note="222: UCI dataset id; 10^-4: order of magnitude of rho (duration-0 calls among negatives)"),
    seq(M, r"Electricity (OWID) & share of generation $\le", MATH, DCV("energy_versions"),
        X("where('exp_B_counterexample_check.csv', domain='electricity generation share').counterexamples.sum()"),
        X(f"csv({GVU!r}).origin.min()"), X(f"csv({GVU!r}).origin.max() % 100"),
        X(f"(csv({GVA!r}).final_only + csv({GVA!r}).rt_only).max()"), X(f"csv({GVA!r}).units.max()"),
        X(f"csv({GVA!r}).disagree_cp95.max()"), T("grid.revision_median")),
    seq(M, r"Vaccination (OWID) & coverage $\le", MATH, MATH, DCV("vacc_series_above_1"), DCV("vacc_max_coverage"),
        T("grid.vaccination.settings_with_cex"), T("grid.vaccination.settings")),
    seq(M, "baseline global share $>", LIN_DET, AT(PLV, "rt_coverage_median", pct=True),
        AT(PLV, "final_counterexamples"), AT(PLV, "final_flag"), AT(PLV, "rt_counterexamples"), AT(PLV, "rt_flag"),
        AT(PLV, "rt_cex_cp95"), T("lineage.disagree"), AT(PLV, "units"), AT(PLV, "final_only"), AT(PLV, "rt_only"),
        T("lineage.certified_robust")),
    seq(M, r"ICLR reviews & maximum rating $\le", ICLR_MAX, AT(IC, "determined_accepted"), AT(IC, "determined"),
        T("iclr.cp95")),
    seq(M, "relation's pointer in WordNet~", ID, T("kg.rule_violations"), T("kg.triples"), T("kg.pointers"), KG_MULTI,
        note="WordNet 3.0"),
    seq(M, "Kalshi's public settlement times & I & settled result equals the recorded outcome on all ",
        X(f"at({PSET!r}, 'matched', scope='all events') - at({PSET!r}, 'result_disagree', scope='all events')"),
        AT(PSET, "settled_before", scope="all events"), AT(PSET, "settled_before", scope="default liquidity filter")),
    # ------------------------------------------------------------------ classification study (app:cls)
    seq(M, r"\textbf{Seeds and splits.} Seeds $", JS(CJ, "['seeds'][0]"), JS(CJ, "['seeds'][-1]"),
        JS(CJ, "['split']['train']", 100), JS(CJ, "['split']['val']", 100), JS(CJ, "['split']['test']", 100)),
    seq(M, "Covertype: a stratified subsample of $", JS(CJ, "['covertype_subsample']"),
        CODE("code/classification_study.py", r'default_rng\((\d+)\)\s+n = proto\["covertype_subsample"\]'),
        JS(CJ, "['covertype_positive_class']")),
    seq(M, r"\textbf{Models.} Logistic regression ($C\in\{",
        *[JS(CJ, f"['models']['logistic_regression'][{k}]['C']") for k in range(3)],
        CODE("code/classification_study.py", r"RandomForestClassifier\((\d+),"),
        *[JS(CJ, f"['models']['random_forest'][{k}]['min_samples_leaf']") for k in range(3)],
        *[JS(CJ, f"['models']['hist_gradient_boosting'][{k}]['learning_rate']") for k in range(3)],
        *[JS(CJ, f"['models']['lightgbm'][{k}]['num_leaves']") for k in range(3)],
        *[JS(CJ, f"['models']['xgboost'][{k}]['max_depth']") for k in range(3)],
        *[JS(CJ, f"['models']['mlp'][{k}]['hidden'][{h}]") for k in range(3) for h in range(k + 1)]),
    seq(M, r"\textbf{Metrics.} Reported and honest AUC, average precision, precision at $",
        JS(CJ, "['precision_at_k_fraction']", 100), JS(CJ, "['ladder_threshold']"), JS(CJ, "['bootstrap']['B']"),
        JS(CJ, "['alpha']"), X("csv('exp_J_cls_selection.csv').pairs.max()")),
    seq(M, "threshold (at the $", CODE(CJ, r"training percentiles (\d+)\.\.(\d+)", group=1),
        CODE(CJ, r"training percentiles (\d+)\.\.(\d+)", group=2),
        CODE(CJ, r"max\((\d+) units, ([\d.]+)% of training", group=1),
        CODE(CJ, r"max\((\d+) units, ([\d.]+)% of training", group=2)),
    seq(M, r"over seeds. $\varepsilon_{", CP95_CLS, CP95_CLS),
    seq(M, r"& counterexamples & $\varepsilon_{", CP95_CLS),
    seq(M, "Readmission & discharge disposition expired & I & ", *CLSRULE("readmission", "documented")),
    seq(M, "Bank & duration $=", DUR0, AT(CLS, "flagged_total", dataset="bank", rule="documented"),
        AT(CLS, "counterexamples", dataset="bank", rule="documented"),
        after="Readmission & discharge disposition expired"),
    seq(M, r"Bank & duration $\le", T("clsrules.bank.le.mode"), T("clsrules.bank.le.mode_seeds"),
        T("clsrules.bank.le.other0"), T("clsrules.bank.le.other1"), *CLSRULE("bank", "empirical")),
    seq(M, r"Adult & age $\le", T("clsrules.adult.le.min"), *CLSRULE("adult", "empirical"),
        note="one threshold in all seeds: clsrules.adult.le.mode_seeds = clsrules.adult.le.seeds"),
    seq(M, r"Covertype & elevation $\ge", T("clsrules.covertype.ge.min"), T("clsrules.covertype.ge.max"),
        T("clsrules.covertype.ge.seeds"), T("clsrules.covertype.le.min"), T("clsrules.covertype.le.max"),
        T("clsrules.covertype.le.seeds"), *CLSRULE("covertype", "empirical")),
    seq(M, "Credit & none admissible in any seed & -- & ", T("clsrules.credit.flagged")),
    seq(M, "Hyperparameter selection within a family changes in $", T("cls.hp_changed_cases"), T("cls.hp_cases"),
        T("cls.hp_cost_min"), T("cls.hp_cost_max")),
    seq(M, "Average precision and precision at $", JS(CJ, "['precision_at_k_fraction']", 100)),
    seq(M, "Classification study: five seeds per row, $",
        par("sum(len(v) for v in js('protocol/classification.json', REPO)['models'].values())"),
        X("csv('exp_J_cls_selection.csv').pairs.max()")),
    seq(M, r"& sig.\ changed & cert.\ L0 / K$=", MATH, note="three bits: K=8 levels"),
    seq(M, "Readmission & expired (I) & ", *CLSROW("readmission", "documented", "classification readmission (documented)")),
    seq(M, "Bank & duration $=", DUR0, *CLSROW("bank", "documented", "classification bank (documented)"),
        after="Readmission & expired (I) & "),
    seq(M, "Bank & learned (III) & ", *CLSROW("bank", "empirical", "classification bank (empirical)")),
    seq(M, "Adult & learned (III) & ", *CLSROW("adult", "empirical", "classification adult (empirical)")),
    seq(M, "Covertype & learned (III) & ", *CLSROW("covertype", "empirical", "classification covertype (empirical)")),
    seq(M, "Credit & none found & ", T("clsrules.credit.rules"), T("clsrules.credit.rules"),
        note="no admissible rule: no determined unit, so rho = 0 and reported = honest (bias 0)"),
    seq(M, r"Keeping a random fraction $f\in\{", *[JS(CJ, f"['prevalence_fractions'][{k}]") for k in range(4)],
        *[PRV("rho_med", k) for k in range(4)], *[PRV("bias_mean", k) for k in range(4)],
        PRV("certified_mean", 0), PRV("certified_mean", 3), PRV("reordered_mean", 0), PRV("reordered_mean", 3)),
    seq(M, "Reported gain $", T("cls.improvement.gain_rep_min"), T("cls.improvement.gain_rep_max"),
        T("cls.improvement.gain_att_min"), T("cls.improvement.gain_att_max"),
        T("cls.improvement.share_from_determined_min"), T("cls.improvement.share_from_determined_max"),
        T("cls.improvement.share_from_determined_med"), T("cls.improvement.p_att_max_mantissa"), MATH,
        T("cls.improvement.p_att_max_exponent")),
    seq(M, "TabResNet: width $", *[JS(CDJ, f"['models']['resnet'][{k}]['d']") for k in range(3)],
        *[JS(CDJ, f"['models']['resnet'][{k}]['blocks']") for k in range(3)],
        *[JS(CDJ, f"['models']['resnet'][{k}]['dropout']") for k in range(3)],
        *[JS(CDJ, f"['models']['ft_transformer'][{k}]['d_token']") for k in range(3)],
        *[JS(CDJ, f"['models']['ft_transformer'][{k}]['layers']") for k in range(3)],
        CODE("code/deep_tabular.py", r"lr, wd, batch, max_epochs, patience = \S+, \S+, (\d+)"),
        CODE("code/deep_tabular.py", r"int\(round\(([\d.]+) \* len\(idx\)\)\)", "100*{}"),
        T("deep.fit_hours"), T("deep.repro_max_diff_mantissa"), MATH, T("deep.repro_max_diff_exponent"),
        AT(DPS, "certified_l0", scope="original-family pairs"), AT(DPS, "reordered", scope="original-family pairs"),
        T("deep.best.readmission.documented.deep"), T("deep.best.readmission.documented.all"),
        T("deep.best.covertype.empirical.deep"), T("deep.best.covertype.empirical.all"),
        T("deep.gap_bank_adult_min"), T("deep.gap_bank_adult_max"),
        T("deep.readmission.A_det.ft_transformer"), T("deep.readmission.A_det.resnet"),
        T("deep.readmission.bias.ft_transformer"), T("deep.readmission.bias.resnet"),
        T("deep.readmission.bias_other_min"), T("deep.readmission.bias_other_max"),
        X(f"csv({DSUM!r}).sig_status_changed.sum()"), X(f"csv({DSUM!r}).pairs.sum()"),
        X(f"csv({DSUM!r}).kendall_min.min()"), X(f"csv({DSUM!r}).hp_changed_families.sum()"),
        X("csv('cls_deep/exp_J_deep_boards.csv').n_configs.max()"),
        T("deep.share_min", pct=True), T("deep.share_max", pct=True),
        AT(DPS, "pairs", scope="all pairs"), AT(DPS, "reordered", scope="all pairs")),
    # ------------------------------------------------------------------ forecasting hubs (app:hubs)
    seq(M, r"before the reference date, with $\ell=",
        CODE("code/flusight_vintage_audit.py", r'\("strict \(Wed deadline\)", (\d+)\)'),
        CODE("code/flusight_vintage_audit.py", r'\("lenient \(reference date\)", (\d+)\)'),
        T("flusight.strict.known"), T("flusight.lenient.known"), T("flusight.lenient.rows"),
        T("flusight.lenient.both"), T("flusight.lenient.final_only"), T("flusight.lenient.final_only_unknown"),
        T("flusight.lenient.realtime_only"), T("flusight.lenient.realtime_counterexamples"),
        T("flusight.strict.realtime_counterexamples"), T("flusight.strict.realtime_flagged"),
        AT(RT, "pairs", vintage="lenient", metric="AUC[decrease]"),
        AT(RT, "rho_final_med", vintage="lenient", metric="AUC[decrease]"),
        AT(RT, "rho_rt_med", vintage="lenient", metric="AUC[decrease]"),
        AT(RT, "rho_final_med", vintage="lenient", metric="AUC[large_decrease]"),
        AT(RT, "rho_rt_med", vintage="lenient", metric="AUC[large_decrease]"),
        X(f"csv({RT!r}).pi_rt_max.max()"),
        AT(RT, "reordered_final", vintage="lenient", metric="AUC[decrease]"),
        AT(RT, "reordered_rt", vintage="lenient", metric="AUC[decrease]"),
        AT(RT, "reordered_final", vintage="lenient", metric="AUC[large_decrease]"),
        AT(RT, "reordered_rt", vintage="lenient", metric="AUC[large_decrease]"),
        AT(RT, "reordered_final", vintage="strict", metric="AUC[large_decrease]"),
        AT(RT, "reordered_rt", vintage="strict", metric="AUC[large_decrease]")),
    seq(M, "Non-reference pairs certified with the counts of", T("twocount.flusight.t0.001.certified"),
        T("twocount.flusight.t0.01.certified"), T("twocount.flusight.t0.05.certified"), TSET(0), TSET(1), TSET(2),
        T("twocount.fsn.t0.001.certified"), T("twocount.fsn.t0.01.certified"), T("twocount.fsn.t0.05.certified"),
        TSET(0), TSET(1), T("twocount.fsn.t0.05.rev_id"), TSET(2), TSET(1), T("fsn.width_seven"), T("fsn.width_others")),
    seq(M, "Component forecasts of $", T("fsn.models"), ID, ID, ID, ID, DCV("fsn_bins"), T("fsn.models"),
        T("fsn.items_min"), T("fsn.items_max"), X(f"csv({HM!r}).tau.min()"), X(f"csv({HM!r}).tau.max()"),
        T("fsn.final.rho_min"), T("fsn.final.rho_max"), T("fsn.final.pairs"), T("fsn.final.strict"),
        T("fsn.final.holm"), T("fsn.final.bh"), X(f"csv({HM!r}).tau.min()"), X(f"csv({HM!r}).tau.max()"),
        *[T(f"fsn.final.holm_tau{k}") for k in range(2, 7)], T("fsn.final.ties"), T("fsn.final.ties_holm"), MATH,
        T("fsn.final.separate"), CODE("code/paper_derived.py", r"med\[med < ([\d.]+)\]"),
        T("fsn.final.seven_share_holm", pct=True), T("fsn.final.seven_share_pairs", pct=True),
        note="seasons 2010/11 to 2018/19; 1.0: the largest AUC"),
    seq(M, "issues within each season) for all $", T("fsn.backfill.region_seasons"),
        T("fsn.backfill.share_weeks_differ", pct=True), T("fsn.backfill.max_revision"), T("fsn.membership.units"),
        T("fsn.membership.differ"), T("fsn.membership.final_only"), T("fsn.membership.rt_only"),
        T("fsn.membership.rt_cex"), T("fsn.membership.rt_flags"), T("fsn.rt.boards_with_cex"), T("fsn.rt.boards"),
        T("fsn.rt.rho_med"), T("fsn.final.rho_med"), T("fsn.rt.certified"), T("fsn.rt.strict"),
        T("fsn.rt.strict_shared"), T("fsn.rt.ties"), T("fsn.rt.holm"), *[T(f"fsn.rt.holm_tau{k}") for k in range(2, 7)],
        T("fsn.rt.bh"), T("fsn.rt.seven_share_holm", pct=True)),
    seq(M, "reference deflation rises from $", T("fsn.skill.deflation_first"), T("fsn.skill.deflation_max"),
        T("fsn.skill.support_error_first", abs=True), T("fsn.skill.support_error_min", abs=True)),
    seq(M, "separated reversals.} Of the $", T("flusight.sep.reordered"), T("flusight.sep.before"),
        T("flusight.sep.after_only"), T("flusight.mult.pairs"), T("flusight.mult.bh_rep"), T("flusight.mult.bh_att"),
        T("flusight.mult.bh_uvaflux"), T("flusight.mult.bh_any"),
        *[AT(OVR, "A_det", season=s, model="UVAFluX-Ensemble", cls="large_decrease") for s in SEAS3],
        *[AT(OVR, "A_att", season=s, model="UVAFluX-Ensemble", cls="large_decrease") for s in SEAS3],
        T("flusight.ld.median_team_adet_min"), T("flusight.ld.median_team_adet_max")),
    # ------------------------------------------------------------------ skill on FluSight (app:flusight)
    seq(M, "categorical evaluation of ", ID, ID, ID,
        X(f"min(js({FIX3!r})['rps_item_vs_rps_pub_within_rounding'], "
          f"js({FIX3!r})['brier_item_half_vs_brier_pub_within_rounding'])"),
        X(f"js({FIX3!r})['n_models']"), X(f"js({FIX3!r})['rps_item_vs_rps_pub_max_abs_diff']"),
        X(f"js({FIX3!r})['brier_item_half_vs_brier_pub_max_abs_diff']"), note="report date 2026-12-17"),
    seq(M, "Per-season balanced panels contain $", *[T(f"flusight.skill.{s}.teams") for s in SEAS4],
        *[T(f"flusight.skill.{s}.items") for s in SEAS4], T("flusight.slopes.week.steeper"),
        T("flusight.slopes.week.n"), PCT95_SLOPE, T("flusight.slopes.week.sig"), T("flusight.slopes.location.sig"),
        T("flusight.gap.positive"), T("flusight.gap.cells"), T("flusight.gap.deflation_share_median", pct=True),
        T("flusight.clim.gap_median", abs=True), T("flusight.clim.gap_q25", abs=True), T("flusight.clim.gap_q75"),
        T("flusight.clim.mean_mr_median"), T("flusight.uniform.mean_mr_median")),
    seq(M, "scaling the thresholds by $", CODE("code/flusight_seasons.py", r"for f in \(0\.9, ([\d.]+)\):"),
        CODE("code/flusight_seasons.py", r"for f in \(0\.95, ([\d.]+)\):"),
        AT(RS, "counterexamples", variant="thresholds x1.1", horizon=0),
        AT(RS, "counterexamples", variant="population x1.05", horizon=0),
        AT(RS, "counterexamples", variant="baseline lag 2 weeks", horizon=0), T("flusight.sens.safe_max_change"),
        MINCC, AT(RS, "gap", variant="count-only rule (y_base < 10)", horizon=0),
        AT(RS, "gap", variant="count-only rule (y_base < 10)", horizon=3)),
    seq(M, "support-aware reference at horizons $", X(f"csv({SD!r}).horizon.min()"), X(f"csv({SD!r}).horizon.max()"),
        *[X(f"int(at({COV!r}, {c!r}, season='2026-27').split('-')[{k}])") for c in ("first_scored", "last_scored")
          for k in range(3)], AT(COV, "scored_weeks", season="2026-27")),
    seq(M, r"& gap h3 & steeper (sig.) \\",
        *[sp for s in SEAS4 for sp in (ID, ID,
                                       AT(SD, "S_hub", season=s, model="FluSight-ensemble", horizon=0),
                                       AT(SD, "gap", season=s, model="FluSight-ensemble", horizon=0),
                                       AT(SD, "S_hub", season=s, model="FluSight-ensemble", horizon=3),
                                       AT(SD, "gap", season=s, model="FluSight-ensemble", horizon=3),
                                       T(f"flusight.slopes.week.{s}.sig"), T(f"flusight.slopes.week.{s}.n"))],
        note="season labels"),
    seq(M, "every team-season, $", PCT95_SLOPE),
    # ------------------------------------------------------------------ other benchmarks (app:external)
    STAB("FluSight (II, ", "FluSight", K_ALL),
    STAB("FSN (II, ", "FluSight Network", K_ALL),
    STAB(r"Classif.\ (I/III, ", "classification", K_ALL),
    STAB(r"Readm.\ CV (I, ", "readmission CV", K_ALL),
    STAB("Electricity (I, ", "electricity", K_ALL),
    STAB(r"Vaccination ($\times$, ", "vaccination", K_ALL),
    STAB("Lineages (II, ", "lineages", K_ALL),
    STAB("ICLR (III, ", "ICLR", K_ONE),
    STAB("WN18RR, AUC (I, ", "WN18RR AUC", K_ONE),
    seq(M, r"Prophet A.\ (I, ", X(f"len(where({PCERT!r}, slice='paper window', rho_used='rho'))"),
        T("Prophet Arena.rho_med"), T("Prophet Arena.pairs"), T("Prophet Arena.leaders_med"), T("Prophet Arena.L0"),
        after="this row is excluded from every total."),
    seq(M, "OWID electricity-generation shares and COVID-", ID, note="disease name COVID-19"),
    seq(M, "It uses $", JS(GPJ, "['target']['baseline_window_periods']"),
        *[JS(GPJ, f"['sweep']['frequency_floor'][{k}]") for k in range(3)],
        *[JS(GPJ, f"['sweep']['growth_factor'][{k}]") for k in range(3)], JS(GPJ, "['inference']['replicates']"),
        X(r"rxn('log_grid_rebuild.txt', r'electricity generation share: ([\d,]+) complete windows')"),
        X(r"rxn('log_grid_rebuild.txt', r'electricity generation share: [\d,]+ complete windows, \d+ series, (\d+) origins')"),
        T("grid.learned.adet_mean_min"), T("grid.learned.adet_mean_max"), T("grid.learned.bias_electricity_min"),
        T("grid.learned.bias_electricity_max"), T("grid.learned.bias_vaccination_min"),
        T("grid.learned.bias_vaccination_max"), T("electricity.pairs"), T("electricity.L0"), T("electricity.reversed"),
        T("vaccination.pairs"), T("vaccination.L0"), T("vaccination.reversed"), DCV("energy_versions"),
        DCV("energy_first_year"), DCV("energy_first_month"), DCV("energy_last_year"), DCV("energy_last_month"),
        X(f"len(csv({GVU!r}))"), X(f"csv({GVU!r}).origin.min()"), X(f"csv({GVU!r}).origin.max() % 100"),
        T("grid.revision_median"), CODE("code/paper_derived.py", r"rev_\.quantile\(([\d.]+)\)", "100*{}"),
        T("grid.revision_p95"), X(f"(csv({GVA!r}).final_only + csv({GVA!r}).rt_only).max()"),
        X(f"csv({GVA!r}).units.max()"), X(f"csv({GVA!r}).disagree_cp95.max()"), X(f"csv({GVU!r}).origin.min()"),
        gap=400),
    seq(M, r"\paragraph{Readmission, patient-grouped cross-validation.} $",
        X(rf"rxn({READLOG!r}, r'n ([\d,]+), patients')"), X(rf"rxn({READLOG!r}, r'patients ([\d,]+)')"), READ_EXP, ID,
        X(f"csv({CR!r}).rho.iloc[0]"), X(f"where({CR!r}, variant='with disposition').A_det.min()"),
        X(f"where({CR!r}, variant='with disposition').bias.min()"),
        X(f"where({CR!r}, variant='with disposition').bias.max()"),
        X(f"where({CR!r}, variant='without disposition').A_det.min()"),
        X(f"where({CR!r}, variant='without disposition').A_det.max()"),
        X(rf"rxn({READLOG!r}, r'hospice ([\d,]+)')"), X(rf"rxn({READLOG!r}, r'hospice [\d,]+ \(positive (\d+)\)')"),
        note="30-day label"),
    seq(M, "Nextstrain open Pango-lineage counts, $", DCV("lineage_countries"), MATH,
        CODE("code/nextstrain_lineages.py", r"\(X\.f1 >= ([\d.]+)\)\)\.astype"), LIN_DET,
        AT("exp_F_nextstrain_summary.csv", "n", split="all"), AT("exp_F_nextstrain_summary.csv", "rho", split="all"),
        T("lineage.all.certified"), X("len(where('exp_F_nextstrain_pairs.csv', split='all'))"), ID,
        T("lineage.2024+.certified"), X("len(where('exp_F_nextstrain_pairs.csv', split='2024+'))"),
        X(f"at({DCF!r}, 'value', quantity='metadata_records') / 1e6"), AT(PLV, "validation_corr_f0"),
        AT(PLV, "rt_coverage_median", pct=True), AT(PLV, "rt_flag"), AT(PLV, "final_flag"), AT(PLV, "final_only"),
        AT(PLV, "rt_only"), T("lineage.disagree"), AT(PLV, "units"), AT(PLV, "rt_flag"), AT(PLV, "rt_cex_cp95"), MATH,
        T("lineage.certified_robust"), note="2024: first origin year of the 2024+ split; 1/N: cost of a miss"),
    seq(M, r"\paragraph{ICLR reviewers.} $", AT(IC, "papers"), AT(IC, "determined"), ICLR_MAX, AT(IC, "determined"),
        AT(IC, "negatives"), T("iclr.loss_min"), T("iclr.loss_max")),
    seq(M, "Data: the LibKGE copy of WN18RR ($", X(r"rxn('kg/log.txt', r'entities (\d+)')"),
        X(r"rxn('kg/log.txt', r'relations (\d+)')"), T("kg.n_train"), T("kg.n_valid"), T("kg.n_test"), ID,
        AT(KGRULE, "covered", relation="_derivationally_related_form"),
        AT(KGRULE, "triples", relation="_derivationally_related_form"), note="WordNet 3.0"),
    seq(M, "An entity is a synset offset. $", KG_MULTI),
    seq(M, "alone flags all $", AT(KGRULE, "viol_trainrule_test", relation="_similar_to"),
        T("kg.relation_share_min"), T("kg.relation_share_max")),
    seq(M, "LibKGE's tie rule (rank $=", MATH, MATH),
    seq(M, "reciprocal-relation scoring where the model was trained with it. Of the $", T("kg.published_values"),
        T("kg.reproduced_3dp"), ID, AT(KGM, "H1_rep", model="distmult"), AT(KGM, "H1_rep", model="rotate"),
        AT(KGM, "pub_H1", model="distmult"), AT(KGM, "pub_H1", model="rotate"),
        X(r"rxn('kg/log.txt', r'queries \d+/(\d+)')"), note="metric name Hits@1"),
    seq(M, r"\emph{Results.} Honest Hits@", ID, T("kg.h10_rise_min"), T("kg.h10_rise_max"),
        T("kg.mr_fall_min", pct=True), T("kg.mr_fall_max", pct=True), ID,
        AT(KGM, "H10_rep", model="transe"), AT(KGM, "H10_rep", model="distmult"),
        AT(KGM, "H10_hon", model="transe"), AT(KGM, "H10_hon", model="distmult"),
        AT("kg/exp_R_kg_pairs.csv", "holm_rep", metric="H10", i="transe", j="distmult"),
        AT("kg/exp_R_kg_pairs.csv", "holm_hon", metric="H10", i="transe", j="distmult"), ID,
        AT("kg/exp_R_kg_pairs.csv", "holm_rep", metric="MR", i="distmult", j="complex"),
        AT("kg/exp_R_kg_pairs.csv", "holm_hon", metric="MR", i="distmult", j="complex"),
        T("kg.transe.top_infeasible_no_feasible_above", pct=True),
        SAME("tot('kg.distmult.top_infeasible_no_feasible_above')", "tot('kg.rotate.top_infeasible_no_feasible_above')",
             1, pct=True), note="metric name Hits@10"),
    seq(M, r"\emph{Bounds.} Every query has at least $", T("kg.min_feasible_wrong"), MATH, T("kg.witness_decimals"),
        MATH, MATH, T("kg.m0")),
    seq(M, "is the mean of $|k_i-k_j|$ over the $", X("csv('kg/exp_R_kg_disagree.csv').n_det_pairs.max()"),
        *[X(f"int(where({KGC!r}, disclosure='K={k} levels').certified.sum())") for k in (2, 4, 8, 16)],
        *[X(f"int(where({KGC!r}, disclosure='K={k} levels + pairwise').certified.sum())") for k in (2, 4, 8, 16)]),
    seq(M, "Sample: Prophet-Arena-Subset-", ID, AT(PSET, "events", scope="all events"),
        T("prophet.close_first_year"), T("prophet.close_first_month"), T("prophet.close_last_year"),
        T("prophet.close_last_month"), AT(PSET, "markets", scope="all events"), note="dataset name Subset-3000"),
    seq(M, "recorded outcome on all of them. $", AT(PSET, "settled_before", scope="all events"),
        AT(PSET, "events_with_settled", scope="all events"), AT(PSET, "closed_before", scope="all events"),
        T("prophet.settled_before_close"), T("prophet.settled_empty_book"), AT(PSET, "settled_before", scope="all events"),
        AT(PRHO, "rho", slice="all", rule="settled_before"),
        CODE("code/prophet_certify.py", r"rho_lo=np\.quantile\(bs, ([\d.]+)\)", "100*(1-2*{})"),
        AT(PRHO, "rho_lo", slice="all", rule="settled_before"), AT(PRHO, "rho_hi", slice="all", rule="settled_before"),
        AT(PRHO, "rho", slice="paper window", rule="settled_before"),
        AT(PRHO, "rho_lo", slice="paper window", rule="settled_before"),
        AT(PRHO, "rho_hi", slice="paper window", rule="settled_before"),
        AT(PRHO, "events", slice="paper window", rule="settled_before"),
        *[CODE("code/prophet_certify.py", r'"--cutoff", default="(\d+)-(\d+)-(\d+)"', group=g) for g in (1, 2, 3)],
        *[AT(PSET, "rho_event_weighted", scope=f"cat:{c}") for c in ("Science and Technology", "Mentions", "Politics",
                                                                      "Sports")]),
    seq(M, "The published table covers $", CITED, CITED,
        CODE("code/prophet_certify.py", r"n_cert_safe \+= d - ([\d.]+) > rho"),
        AT(PCERT, "certified_rounding_safe", slice="paper window", rho_used="rho"),
        AT(PCERT, "certified", slice="paper window", rho_used="rho"), AT(PCERT, "rho", slice="all", rho_used="rho"),
        AT(PCERT, "certified", slice="all", rho_used="rho"), AT(PCERT, "possible_winners", slice="all", rho_used="rho"),
        note="1,367 events and 72,136 markets: yang2026prophet, section 'The Full Prophet Arena Pipeline' "
             "(arXiv 2510.17638, LaTeX source, checked 2026-12-23)"),
    seq(M, "(the ask, as in the released evaluator): reported Brier $",
        SAME(f"at({PMKT!r}, 'market_brier_reported', slice='paper window', liquidity_filter=False)",
             f"at({PMKT!r}, 'market_brier_reported', slice='all', liquidity_filter=False)", 3),
        AT(PMKT, "market_brier_on_determined", slice="paper window", liquidity_filter=False),
        AT(PMKT, "market_brier_on_determined", slice="all", liquidity_filter=False), MATH,
        AT(PMKT, "market_brier_open", slice="paper window", liquidity_filter=False),
        AT(PMKT, "market_brier_open", slice="all", liquidity_filter=False),
        AT(PCERT, "rho", slice="paper window", rho_used="rho_lo"),
        AT(PCERT, "certified", slice="paper window", rho_used="rho_lo"),
        AT(PCERT, "possible_winners", slice="paper window", rho_used="rho_lo"),
        AT(PMKT, "penalty_rho_times_R", slice="paper window", liquidity_filter=False),
        AT(PMKT, "penalty_rho_times_R", slice="all", liquidity_filter=False),
        CODE("code/prophet_settled_audit.py", r'"--max_spread", type=float, default=([\d.]+)'),
        AT(PSET, "events", scope="default liquidity filter"), AT(PSET, "events", scope="all events"),
        AT(PSET, "settled_before", scope="default liquidity filter"), note="100: the price scale of an ask, in cents"),
    # ------------------------------------------------------------------ controlled studies (app:synth)
    seq(M, "Each replicate has $n=", CODE("code/synthetic_membership.py", r'"--n", type=int, default=(\d+)'),
        CODE("code/synthetic_membership.py", r"y = rng\.random\(n\) < ([\d.]+)"), MATH,
        CODE("code/synthetic_membership.py", r"MU = \[([\d.]+),"),
        CODE("code/synthetic_membership.py", r"MU = \[[^\]]*?([\d.]+)\]"), MATH, MATH,
        CODE("code/synthetic_membership.py", r"DELTA = \[-([\d.]+),"), MATH,
        *[X(f"sorted(set(csv({KS!r}).{c}))[{k}]") for c in ("fn", "fp", "eps", "rho") for k in range(3)],
        CODE("code/synthetic_membership.py", r'"--reps", type=int, default=(\d+)'),
        CODE("code/synthetic_membership.py", r"def cp_upper\(k, n, alpha=([\d.]+)\)", "100*(1-{})"),
        CODE("code/synthetic_membership.py", r'"--n_audit", type=int, default=(\d+)'),
        X(f"csv({KS!r}).audit_bound_covers.min()", pct=True)),
    seq(M, "D1: six models, $n=", CODE("code/synthetic_study.py", r"gen_binary\(rng, (\d+), pi, rho, delta, aligned\)"),
        *[X(f"sorted(set(csv({D1F!r}).pi))[{k}]") for k in range(2)],
        *[X(f"sorted(set(csv({D1F!r}).rho))[{k}]") for k in range(3)],
        *[X(f"sorted(set(csv({D1F!r}).delta))[{k}]") for k in range(3)], X(f"csv({D1F!r}).reps.max()"),
        *[X(f"sorted(set(csv({MI!r}).miss))[{k}]", pct=True) for k in range(3)],
        *[X(f"sorted(set(csv({MI!r}).false_flag))[{k}]", pct=True) for k in range(3)],
        CODE("code/synthetic_study.py", r"Npop = ([\d_]+)"), X(f"csv({POP!r}).rho_pop.max()"),
        *[X(f"sorted(set(csv({POP!r}).n))[{k}]") for k in range(2)], T("d1.draws"), T("d1.pairs"),
        T("d1.max_share_certified_at_min_rho", pct=True), X(f"csv({D1F!r}).rho.min()"),
        X(f"sorted(set(csv({D1F!r}).rho))[1]")),
    seq(M, "D1, positive rate $", X(f"csv({D1F!r}).pi.max()"), T("d1.cells")),
    seq(M, r"block & cell & certified & reordered / wrong & cert.\ wrong \\",
        *[sp for k in range(2) for sp in (
            X(f"sorted(set(csv({MC!r}).p_imp))[{k}]"),
            *[X(f"at({MC!r}, 'share_certified', p_imp=sorted(set(csv({MC!r}).p_imp))[{k}], reads_rule={r!r})")
              for r in ("all", "none", "mixed")],
            *[X(f"at({MC!r}, 'share_reordered', p_imp=sorted(set(csv({MC!r}).p_imp))[{k}], reads_rule={r!r})")
              for r in ("all", "none", "mixed")],
            X(f"where({MC!r}, p_imp=sorted(set(csv({MC!r}).p_imp))[{k}]).certified_and_reordered.sum()"))],
        X(f"csv({MI!r}).miss.max()", pct=True),
        *[X(f"at({MI!r}, {c!r}, miss=csv({MI!r}).miss.max(), false_flag=csv({MI!r}).false_flag.min())")
          for c in ("naive_share_certified", "safe_share_certified", "naive_false_certificates",
                    "safe_false_certificates")],
        *[sp for f in ("min", "max") for sp in (
            X(f"csv({POP!r}).n.{f}()"),
            X(f"at({POP!r}, 'pop_d_att', n=csv({POP!r}).n.{f}(), delta=csv({POP!r}).delta.{f}())", abs=True),
            X(f"at({POP!r}, 'sample_cert_rate', n=csv({POP!r}).n.{f}(), delta=csv({POP!r}).delta.{f}())"),
            X(f"at({POP!r}, 'sample_cert_wrong_for_population', n=csv({POP!r}).n.{f}(), delta=csv({POP!r}).delta.{f}())"),
            X(f"csv({POP!r}).n.{f}()"),
            X(f"at({POP!r}, 'ci_cert_rate', n=csv({POP!r}).n.{f}(), delta=csv({POP!r}).delta.{f}())"),
            X(f"at({POP!r}, 'ci_cert_wrong', n=csv({POP!r}).n.{f}(), delta=csv({POP!r}).delta.{f}())"))],
        note="D4 rows: smallest n with the smallest separation, largest n with the largest"),

    # ================================================================== theory appendix
    seq(A, r"Model $i$'s reported score is $M_i=w\,H_i+(", MATH),
    seq(A, "negatives only, $w=", MATH),
    seq(A, "$w=(", MATH, MATH, count=2),
    seq(A, r"dynamic programming over subsets for $K\le", CODE("code/supportaudit/certify.py", r"max_models=(\d+)")),
    seq(A, "published scores (part~", ID, note="theorem part"),
    seq(A, "the vector $R=(R_", MATH),
    seq(A, "$H_i(R)=(M_i-(", MATH),
    seq(A, "and a reference node $", MATH, MATH, MATH, MATH, MATH),
    seq(A, "sufficient statistic for the identified rankings (", ID, ID, MATH, note="theorem parts; O(K^3)"),
    seq(A, "implement parts~", ID, ID, ID, note="theorem parts"),
    seq(A, r"of spacing $\delta=", MATH, MATH, MATH, MATH, MATH),
    seq(A, "Part~", ID, MATH, MATH, MATH, MATH, MATH, note="theorem part; constants of 1-z-q+2zq"),
    seq(A, "is parts ", ID, ID, note="theorem parts"),
    seq(A, r"whose half-width $\rho B/(", MATH),
    seq(A, "impossible mass $m=", MATH, MATH, MATH),
    seq(A, r"is the case $\pi>", MATH),
]
