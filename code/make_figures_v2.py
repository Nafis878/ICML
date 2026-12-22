#!/usr/bin/env python3
"""Figures for the second revision, drawn only from result CSVs.

fig1_overview      (a) mechanism; (b) Theorem 1 on one FluSight board: identified intervals
                   from published scores and from two counts per team, honest values;
                   (c) the certificate on every real pairwise comparison (FluSight, FluSight
                   Network, grid, readmission, lineages, classification study)
fig2_seasons       slope of skill vs horizon: support-aware minus hub reference,
                   every team-season, week-block 95% intervals
figB_skillgap      ensemble skill gap by horizon (appendix)
figA_synthetic     certification and reordering rates in the controlled study
figC_membership    false certifications under imperfect membership (Theorem 4)

Usage: python make_figures_v2.py RESULTS_DIR FIG_DIR
"""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_figures import (AXIS, BLUE, INK, INK2, ORANGE, panel_mechanism,  # noqa: E402
                          plt, save)

SEASON_COL = {"2023-24": "#9DC3DE", "2024-25": "#4E89AE", "2025-26": "#2B5C8F", "2026-27": "#17375A"}


def panel_seasons(ax, dec, refs):
    e = dec[dec.model == "FluSight-ensemble"]
    for s, d in e.groupby("season"):
        d = d.sort_values("horizon")
        ax.plot(d.horizon, d.gap, color=SEASON_COL[s], lw=2, marker="o", ms=4,
                mec="white", mew=0.8)
        ax.text(3.08, d.gap.iloc[-1], s, color=INK, fontsize=6.0, va="center")
    r = refs[refs.model != "FluSight-equal_cat"].copy()
    clim = r.skill_clim_rep - r.skill_clim_sup
    ax.axhline(0, color=AXIS, lw=0.8)
    ax.text(0.0, 0.004, f"same gap vs. climatology: median {clim.median():+.3f}",
            fontsize=5.9, color=INK2, va="bottom")
    ax.set_xticks(range(4))
    ax.set_xlim(-0.15, 3.65)
    ax.set_ylim(-0.005, 0.105)
    ax.set_xlabel("horizon (weeks ahead)")
    ax.set_ylabel("skill gap, ensemble\n(hub ref. \u2212 support-aware ref.)")
    ax.set_title("(b) Skill gap grows with horizon", pad=4)


def real_pairs(res):
    out = []
    op = pd.read_csv(os.path.join(res, "exp_A_ovr_pairs.csv"))
    op = op[(op.metric != "macro OvR AUC") & (op.i != "FluSight-equal_cat") & (op.j != "FluSight-equal_cat")]
    sig = pd.read_csv(os.path.join(res, "exp_A_reorder_significance.csv"))
    sig = sig[sig.metric.str.startswith("AUC")]
    key = lambda d: d.season + "|" + d.metric + "|" + d.i + "|" + d.j  # noqa: E731
    sepset = set(key(sig[sig.separated_rep]))
    mpa = os.path.join(res, "exp_A_multiplicity.csv")
    if os.path.exists(mpa):   # same rule as the second hub: Holm over all non-reference pairs
        ma = pd.read_csv(mpa)
        sepset = set(key(ma[ma.holm_rep.astype(bool)]))
    op["sep_reordered"] = key(op).isin(sepset) & op.reordered
    out.append(op.assign(source="FluSight OvR AUC")[["source", "rho", "d_rep", "d_att", "certified", "reordered", "sep_reordered"]])
    g = pd.read_csv(os.path.join(res, "exp_B_grid_pairs.csv"))
    out.append(g.assign(source="grid", sep_reordered=False)[["source", "rho", "d_rep", "d_att", "certified", "reordered", "sep_reordered"]])
    c = pd.read_csv(os.path.join(res, "exp_C_readmission_pairs.csv"))
    c = c[c.variant == "with disposition"]
    out.append(c.assign(source="readmission", sep_reordered=False)[["source", "rho", "d_rep", "d_att", "certified", "reordered", "sep_reordered"]])
    fp = os.path.join(res, "exp_H_fsn_pairs.csv")
    if os.path.exists(fp):
        h = pd.read_csv(fp)
        mp = os.path.join(res, "exp_H_fsn_multiplicity.csv")
        if os.path.exists(mp):   # Holm over all pairs (primary multiplicity-corrected test)
            h = pd.read_csv(mp)
            h["sep_reordered"] = h.holm_all.astype(bool) & h.reordered.astype(bool)
        else:
            h["sep_reordered"] = h.separated_rep.fillna(False).astype(bool) & h.reordered.astype(bool)
        out.append(h.assign(source="FluSight Network")[["source", "rho", "d_rep", "d_att", "certified", "reordered", "sep_reordered"]])
    ln = os.path.join(res, "exp_F_nextstrain_pairs.csv")
    if os.path.exists(ln):
        g2 = pd.read_csv(ln)
        g2 = g2[g2.split == "all"]
        out.append(g2.assign(source="lineages", sep_reordered=False)[["source", "rho", "d_rep", "d_att", "certified", "reordered", "sep_reordered"]])
    return pd.concat(out, ignore_index=True)


def panel_cert(ax, P):
    cert = P.certified.astype(bool)
    # strict reversals only: pairs whose honest scores tie exactly are not counted as reordered
    strict = P.d_att.abs() > 1e-12 if "d_att" in P else True
    rev = P.reordered.astype(bool) & strict
    sep = P.sep_reordered.astype(bool) & strict
    x, y = P.rho, P.d_rep.abs()
    o = ~cert & ~rev
    ax.scatter(x[o], y[o], s=7, color="#b5b5b5", lw=0, zorder=2)
    ax.scatter(x[cert], y[cert], s=7, color=BLUE, lw=0, zorder=3)
    ax.scatter(x[rev & ~sep], y[rev & ~sep], s=18, color=ORANGE, marker="D", edgecolor="white", lw=0.6, zorder=4)
    ax.scatter(x[sep], y[sep], s=26, color=ORANGE, marker="D", edgecolor=INK, lw=0.8, zorder=5)
    t = np.linspace(0, 0.8, 50)
    ax.plot(t, t, color=INK, lw=0.9, zorder=6)
    ax.fill_between(t, t, 1, color=BLUE, alpha=0.05, lw=0, zorder=1)
    ax.text(0.49, 0.47, r"$|\Delta_{\mathrm{rep}}|=\rho$", fontsize=6.5, color=INK, va="center")
    ax.set_xlim(0, 0.8)
    ax.set_ylim(0, 0.5)
    ax.set_xlabel(r"determined share $\rho$")
    ax.set_ylabel(r"reported AUC gap $|\Delta_{\mathrm{rep}}|$")
    ax.set_title("C   Which pairs can reorder", pad=4)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], ls="", marker="o", ms=3.5, color=BLUE),
         Line2D([], [], ls="", marker="o", ms=3.5, color="#b5b5b5"),
         Line2D([], [], ls="", marker="D", ms=4, color=ORANGE, mec="white"),
         Line2D([], [], ls="", marker="D", ms=4.5, color=ORANGE, mec=INK)]
    lab = [f"certified, above line ({int(cert.sum())}); none reordered",
           f"not certified ({int((~cert).sum())})",
           f"reversed ({int(rev.sum())})",
           f"\u2026 of which Holm-significant before ({int(sep.sum())})"]
    ax.legend(h, lab, loc="upper center", bbox_to_anchor=(0.42, -0.25), fontsize=6.0,
              ncol=1, handletextpad=0.2, borderaxespad=0)


def panel_intervals(ax, res, season="2024-25", cls="decrease", t=0.01):
    """Theorem 1 on one real board: identified intervals of the honest AUC from published scores
    (L0) and from two threshold counts per model (L1), with the honest value."""
    from supportaudit import certify
    O = pd.read_csv(os.path.join(res, "exp_A_ovr_auc.csv"))
    O = O[(O.season == season) & (O.cls == cls) & (O.model != "FluSight-equal_cat")].dropna(subset=["A_rep"])
    G = pd.read_csv(os.path.join(res, "exp_G_ladder_models.csv"))
    G = G[(G.season == season) & (G.cls == cls) & np.isclose(G.t, t)].set_index("model")
    O = O.sort_values("A_rep", ascending=False).reset_index(drop=True)
    rho = O.rho.iloc[0]
    L0 = [certify.interval(m, 1 - rho) for m in O.A_rep]
    L1 = [(G.att_lo[m], G.att_hi[m]) for m in O.model]
    for y, ((a0, b0), (a1, b1), m, h) in enumerate(zip(L0, L1, O.A_rep, O.A_att)):
        ax.plot([a0, b0], [y, y], color="#d9d9d9", lw=4.2, solid_capstyle="butt", zorder=2)
        ax.plot([a1, b1], [y, y], color=BLUE, lw=2.0, solid_capstyle="butt", zorder=3)
        ax.plot(m, y, "o", ms=3.2, color=INK, mec="white", mew=0.5, zorder=4)
        ax.plot(h, y, "|", ms=6.5, mew=1.4, color=ORANGE, zorder=5)
    pw0 = sum(b >= max(a for k2, (a, _) in enumerate(L0) if k2 != k) for k, (_, b) in enumerate(L0))
    pw1 = sum(b >= max(a for k2, (a, _) in enumerate(L1) if k2 != k) for k, (_, b) in enumerate(L1))
    ax.set_ylim(len(O) - 0.4, -0.8)
    ax.set_yticks([0, len(O) - 1], ["1st", f"{len(O)}th"], fontsize=6.2)
    ax.set_xlim(0.35, 1.005)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("honest AUC (attainable units)")
    ax.set_ylabel("team, by reported AUC", labelpad=1)
    ax.set_title("B   What the scores identify", pad=4)
    ax.text(0.36, -0.6, f"possible honest leaders\n  scores only: {pw0} of {len(O)}\n  + two counts: {pw1} of {len(O)}",
            fontsize=5.9, color=INK, va="top", linespacing=1.25)
    from matplotlib.lines import Line2D
    h = [Line2D([], [], color="#d9d9d9", lw=4.2), Line2D([], [], color=BLUE, lw=2.0),
         Line2D([], [], ls="", marker="o", ms=3.2, color=INK), Line2D([], [], ls="", marker="|", ms=6.5, mew=1.4, color=ORANGE)]
    ax.legend(h, ["from published scores", "+ two counts per team", "reported", "honest"],
              loc="upper center", bbox_to_anchor=(0.45, -0.25), fontsize=6.0, ncol=2,
              handletextpad=0.3, columnspacing=0.8, borderaxespad=0)


def cls_pairs(res):
    fp = os.path.join(res, "exp_J_cls_pairs.csv")
    if not os.path.exists(fp):
        return None
    c = pd.read_csv(fp)
    return pd.DataFrame(dict(source="classification", rho=c.rho_eff, d_rep=c.d_rep, d_att=c.d_att,
                             certified=c.certified_l0.astype(bool), reordered=c.reordered.astype(bool),
                             sep_reordered=c.holm_rep.astype(bool) & c.reordered.astype(bool)))


def table_pairs(res):
    """Panel C: every pair with honest scores on the boards of the identification table, built
    exactly as board_pairs.py builds them (vaccination excluded: its rule is falsified)."""
    import board_pairs
    rows = []
    for source, board, rep, att, w, holm in board_pairs.boards(res):
        rows.extend(board_pairs.pairs_of(source, board, rep, att, w, holm))
    P = pd.DataFrame(rows)
    P = P[P.group != "vaccination"].reset_index(drop=True)
    return P.assign(sep_reordered=P.holm_before & P.reordered)[
        ["source", "group", "board", "i", "j", "rho", "d_rep", "d_att", "certified", "reordered", "sep_reordered"]]


def figure1(res, figdir):
    P = table_pairs(res)
    fig, axs = plt.subplots(1, 3, figsize=(7.0, 2.35),
                            gridspec_kw=dict(width_ratios=[0.8, 1, 1], wspace=0.55))
    panel_mechanism(axs[0], res)
    panel_intervals(axs[1], res)
    panel_cert(axs[2], P)
    save(fig, figdir, "fig1_overview")
    # skill gap (appendix figure)
    dec = pd.read_csv(os.path.join(res, "exp_A_skill_decomp.csv"))
    refs = pd.read_csv(os.path.join(res, "exp_A_references.csv"))
    fig, ax = plt.subplots(figsize=(3.3, 2.3))
    panel_seasons(ax, dec, refs)
    ax.set_title("Ensemble skill gap by horizon", pad=4)
    save(fig, figdir, "figB_skillgap")
    return P


def figure_membership(res, figdir):
    fp = os.path.join(res, "exp_K_synthetic_membership.csv")
    if not os.path.exists(fp):
        return
    d = pd.read_csv(fp)
    fig, axs = plt.subplots(1, 3, figsize=(6.6, 2.1), sharey=True)
    col = {"naive": ORANGE, "robust": BLUE, "audited": "#17375A"}
    lab = {"naive": "naive (flag taken as exact)", "robust": "robust (known miss budget)",
           "audited": "audited (Clopper\u2013Pearson bound)"}
    for ax, rho in zip(axs, sorted(d.rho.unique())):
        x = d[d.rho == rho]
        for c in ["naive", "robust", "audited"]:
            g = x[x.certificate == c].groupby("fn").false_cert_per_pair.max()
            ax.plot(g.index, g.values, color=col[c], lw=1.8, marker="o", ms=3.5, mec="white", label=lab[c])
        ax.set_title(f"\u03c1 = {rho}", pad=4)
        ax.set_xlabel("share of determined units missed")
        ax.set_xticks(sorted(d.fn.unique()))
    axs[0].set_ylabel("false certifications per pair\n(worst cell)")
    axs[0].legend(loc="upper left", fontsize=6.0)
    save(fig, figdir, "figC_membership")


def figure2(res, figdir):
    s = pd.read_csv(os.path.join(res, "exp_A_season_slopes.csv"))
    s = s[s.cluster == "week"].sort_values(["season", "slope_diff"])
    fig, ax = plt.subplots(figsize=(3.35, 3.3))
    y, ticks, labels = 0, [], []
    for se, d in s.groupby("season"):
        start = y
        for _, r in d.iterrows():
            sig = r.slope_diff_hi < 0 or r.slope_diff_lo > 0
            col = SEASON_COL[se] if sig else "#b5b5b5"
            ax.plot([r.slope_diff_lo, r.slope_diff_hi], [y, y], color=col, lw=1.2, solid_capstyle="round")
            ax.plot(r.slope_diff, y, "o", ms=3, color=col, mec="white", mew=0.5)
            y += 1
        n_sig = int(((d.slope_diff_hi < 0) | (d.slope_diff_lo > 0)).sum())
        ticks.append((start + y - 1) / 2)
        labels.append(f"{se}\n{n_sig}/{len(d)} sig.")
        y += 1.5
    ax.axvline(0, color=INK, lw=0.8)
    ax.set_yticks(ticks, labels, fontsize=6.4)
    ax.grid(axis="y", visible=False)
    ax.invert_yaxis()
    ax.set_xlabel("change in skill slope per week of horizon\n(support-aware minus hub reference)")
    ax.text(0.97, 0.99, "\u2190 steeper decline\nthan published", ha="right", va="top",
            fontsize=6.0, color=INK2, transform=ax.transAxes)
    save(fig, figdir, "fig2_seasons")


def figure_synth(res, figdir):
    b = pd.read_csv(os.path.join(res, "exp_D_binary.csv"))
    fig, axs = plt.subplots(1, 2, figsize=(6.4, 2.2), sharey=True)
    for ax, al in zip(axs, [True, False]):
        d = b[(b.aligned == al) & (b.pi == 0.3)]
        for rho, col in zip([0.05, 0.2, 0.5], ["#9DC3DE", "#4E89AE", "#17375A"]):
            x = d[d.rho == rho].sort_values("delta")
            ax.plot(x.delta, x.share_reordered, color=col, lw=1.8, marker="o", ms=3.5, mec="white")
            ax.plot(x.delta, x.share_certified, color=col, lw=1.2, ls="--", marker="s", ms=3, mec="white")
            ax.text(x.delta.iloc[-1] * 1.04, x.share_reordered.iloc[-1], f"\u03c1={rho}", fontsize=6, va="center")
        ax.set_xscale("log")
        ax.set_xlabel("honest separation between models (\u03b4)")
        ax.set_title("(a) weak models read the rule" if al else "(b) no model reads the rule", pad=4)
    axs[0].set_ylabel("share of pairs")
    axs[0].text(0.0052, 0.62, "dashed: certified\nsolid: reordered", fontsize=6.2, color=INK2, va="top")
    save(fig, figdir, "figA_synthetic")


def main(res, figdir):
    os.makedirs(figdir, exist_ok=True)
    P = figure1(res, figdir)
    os.makedirs(os.path.join(res, "derived"), exist_ok=True)   # build output, not a logged result
    P.to_csv(os.path.join(res, "derived", "exp_fig2c_pairs.csv"), index=False)
    figure2(res, figdir)
    figure_synth(res, figdir)
    figure_membership(res, figdir)
    print("figures written to", figdir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
