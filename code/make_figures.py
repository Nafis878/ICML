#!/usr/bin/env python3
"""
All manuscript figures, drawn from the result CSVs (vector PDF).

Figure 1 (full width): mechanism -> consequence -> remedy.
Figure 2 (column):     skill-vs-horizon slope per FluSight team, two references.
Appendix:              stability certificate (6 scorers), dose-response,
                       grouped leaderboard before/after.

Palette: validated reference slots 1-3 (blue, orange, aqua) on white, grey for
context; identity is always also carried by a direct label or legend.

Usage: python make_figures.py RESULTS_DIR FIG_DIR
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

BLUE, ORANGE, AQUA = "#2B5C8F", "#C84B11", "#2E9BC7"  # Science (AAAS) steel blue, burnt orange, cyan
INK, INK2, GRID, AXIS = "#111111", "#4B5563", "#9CA3AF", "#8A99A8"
GREY_FILL = "#efefef"

plt.rcParams.update({
    "font.family": "Arial", "font.size": 7.5,
    "axes.edgecolor": AXIS, "axes.linewidth": 0.6, "axes.labelcolor": INK2,
    "axes.titlesize": 8, "axes.titleweight": "bold", "axes.titlecolor": INK,
    "axes.titlelocation": "left", "axes.spines.top": False,
    "axes.spines.right": False, "xtick.color": INK2, "ytick.color": INK2,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.5, "grid.linestyle": ":",
    "legend.frameon": False, "pdf.fonttype": 42, "savefig.dpi": 300,
})


def save(fig, figdir, name):
    fig.savefig(os.path.join(figdir, name + ".pdf"), bbox_inches="tight")
    fig.savefig(os.path.join(figdir, name + ".png"), bbox_inches="tight", dpi=200)
    plt.close(fig)


# --------------------------------------------------------------------------
def panel_mechanism(ax, res=None):
    """Schematic item (count 6). With res, the archive count and the threshold are read from
    exp_A_rule_check.csv and flusight_analysis.MIN_COUNT_CHANGE instead of being typed."""
    n_det, n_pos, fall = "46,146", "0", "10"
    if res is not None:
        import flusight_analysis as fa
        rc = pd.read_csv(os.path.join(res, "exp_A_rule_check.csv"))
        n_det = f"{int(rc.det_full.sum()):,}"
        n_pos = f"{int(rc.det_full_counterexamples.sum())}"
        fall = f"{fa.MIN_COUNT_CHANGE}"
    ax.set_axis_off()
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 11)
    ax.set_title("A   Impossible outcomes", pad=4)
    ax.text(0.0, 10.35, "item with last week's count = 6", fontsize=6.4,
            color=INK, va="center")
    # five categories as a vertical scale, top = large increase
    cats = ["large incr.", "increase", "stable", "decrease", "large decr."]
    imp = [False, False, False, True, True]
    x0, w, h, gap, ytop = 0.0, 5.3, 1.22, 0.2, 9.6
    ys = []
    for k, (c, bad) in enumerate(zip(cats, imp)):
        y = ytop - (k + 1) * h - k * gap
        ys.append(y)
        ax.add_patch(FancyBboxPatch(
            (x0, y), w, h, boxstyle="square,pad=0",
            linewidth=0.7 if bad else 0, edgecolor=ORANGE if bad else "none",
            facecolor="white" if bad else BLUE, hatch="/////" if bad else None))
        ax.text(x0 + w / 2, y + h / 2, c, ha="center", va="center", fontsize=6.2,
                color=INK if bad else "white", fontweight="bold",
                bbox=dict(boxstyle="square,pad=0.12", fc="white", ec="none")
                if bad else None)
    # right-hand brackets
    def bracket(y_lo, y_hi, color, text):
        xb = x0 + w + 0.25
        ax.plot([xb, xb + 0.3, xb + 0.3, xb], [y_hi, y_hi, y_lo, y_lo],
                color=color, lw=0.8)
        ax.text(xb + 0.55, (y_lo + y_hi) / 2, text, va="center", fontsize=6.0,
                color=INK, linespacing=1.15)
    bracket(ys[2], ys[0] + h, BLUE, "possible")
    bracket(ys[4], ys[3] + h, INK2, f"need a\nfall \u2265 {fall}")
    ax.text(0.0, 0.0,
            f"archive: {n_det} such rows,\n{n_pos} positives in the outcome file",
            fontsize=6.0, color=INK2, va="bottom", linespacing=1.2)


def panel_skill(ax, slopes):
    r = slopes[slopes.model == "FluSight-ensemble"].iloc[0]
    H = np.arange(4)
    s5 = np.array([r[f"skill5_h{h}"] for h in H])
    sF = np.array([r[f"skillF_h{h}"] for h in H])
    lo5 = np.array([r[f"skill5_h{h}_lo"] for h in H])
    hi5 = np.array([r[f"skill5_h{h}_hi"] for h in H])
    loF = np.array([r[f"skillF_h{h}_lo"] for h in H])
    hiF = np.array([r[f"skillF_h{h}_hi"] for h in H])
    ax.fill_between(H, lo5, hi5, color=BLUE, alpha=0.10, lw=0)
    ax.fill_between(H, loF, hiF, color=ORANGE, alpha=0.10, lw=0)
    ax.fill_between(H, sF, s5, color=INK2, alpha=0.18, lw=0)
    ax.plot(H, s5, color=BLUE, lw=2, marker="o", ms=4.5, mec="white", mew=1)
    ax.plot(H, sF, color=ORANGE, lw=2, marker="o", ms=4.5, mec="white", mew=1)
    ax.text(0.55, 0.365, "vs. hub reference (uniform over 5)",
            color=INK, fontsize=6.3, va="bottom", ha="left")
    ax.text(-0.12, 0.205, "vs. support-aware\nreference",
            color=INK, fontsize=6.3, va="top", ha="left")
    share = (s5 - sF) / s5
    ax.annotate(f"gap: {share[0]:.0%} of reported skill\nat 0 weeks, "
                f"{share[3]:.0%} at 3 weeks",
                xy=(3, (s5[3] + sF[3]) / 2), xytext=(1.0, 0.035),
                fontsize=6.3, color=INK, arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6))
    ax.set_xticks(H, [f"{h}" for h in H])
    ax.set_xlabel("horizon (weeks ahead)")
    ax.set_ylabel("Brier skill, ensemble")
    ax.set_ylim(0, 0.40)
    ax.set_xlim(-0.2, 3.2)
    ax.set_title("(b) Skill is partly arithmetic", pad=4)


def panel_certificate(ax, grid_pairs):
    f = grid_pairs
    cert = f.d_rep.abs() > f.rho
    rev = f.actual
    other = ~cert & ~rev
    ax.scatter(f.rho[other], f.d_rep.abs()[other], s=9, color="#b5b5b5", lw=0,
               label="not certified, not reordered", zorder=2)
    ax.scatter(f.rho[cert], f.d_rep.abs()[cert], s=9, color=BLUE, lw=0,
               label="certified from published scores", zorder=3)
    ax.scatter(f.rho[rev], f.d_rep.abs()[rev], s=22, color=ORANGE,
               edgecolor="white", lw=0.8, marker="D", label="actually reordered", zorder=4)
    x = np.linspace(0, 0.72, 50)
    ax.plot(x, x, color=INK, lw=0.9, zorder=5)
    ax.text(0.47, 0.50, r"$|\Delta_{\mathrm{rep}}| = \rho$", rotation=0, color=INK,
            fontsize=7, ha="left", va="bottom")
    ax.fill_between(x, x, 1.0, color=BLUE, alpha=0.05, lw=0, zorder=1)
    ax.text(0.03, 0.93, "safe without any predictions", color=INK, fontsize=6.6,
            va="top")
    ax.set_xlim(0, 0.72)
    ax.set_ylim(0, 0.95)
    ax.set_xlabel(r"determined share $\rho$")
    ax.set_ylabel(r"reported AUC gap $|\Delta_{\mathrm{rep}}|$")
    ax.set_title("(c) Certified from published scores", pad=4)
    n_c, n_r = int(cert.sum()), int(rev.sum())
    h, l = ax.get_legend_handles_labels()
    l = [f"certified ({n_c}); none reordered", "not certified",
         f"reordered ({n_r}); all below the line"]
    order = [1, 0, 2]
    ax.legend([h[i] for i in order], [l[i] for i in [0, 1, 2]],
              loc="upper center", bbox_to_anchor=(0.45, -0.24), fontsize=6.2,
              ncol=1, handletextpad=0.2, borderaxespad=0)


def figure1(res, figdir):
    slopes = pd.read_csv(os.path.join(res, "exp_fix1_horizon_slopes.csv"))
    f = pd.read_csv(os.path.join(res, "exp_flip_theorem.csv"))
    f["actual"] = f.actual.astype(str) == "True"
    f = f[(f.i != "neg_cur_freq") & (f.j != "neg_cur_freq")]
    fig, axs = plt.subplots(1, 3, figsize=(7.0, 2.35),
                            gridspec_kw=dict(width_ratios=[0.8, 1, 1], wspace=0.5))
    panel_mechanism(axs[0])
    panel_skill(axs[1], slopes)
    panel_certificate(axs[2], f)
    save(fig, figdir, "fig1_overview")


# --------------------------------------------------------------------------
def figure2(res, figdir):
    s = pd.read_csv(os.path.join(res, "exp_fix1_horizon_slopes.csv"))
    s = s[s.model != "FluSight-equal_cat"].sort_values("slope_skill_uniform5")
    y = np.arange(len(s))
    fig, ax = plt.subplots(figsize=(3.35, 2.75))
    ax.axvline(0, color=AXIS, lw=0.8, zorder=1)
    for k, (_, r) in enumerate(s.iterrows()):
        ax.plot([r.slope_skill_uniform5, r.slope_skill_uniform_feasible], [k, k],
                color=AXIS, lw=1.6, zorder=2, solid_capstyle="round")
    ax.scatter(s.slope_skill_uniform5, y, s=26, color=BLUE, edgecolor="white",
               lw=1, zorder=3, label="hub reference")
    ax.scatter(s.slope_skill_uniform_feasible, y, s=26, color=ORANGE,
               edgecolor="white", lw=1, zorder=3, label="support-aware reference")
    for k, (_, r) in enumerate(s.iterrows()):
        sig = r.slope_diff_hi < 0
        ax.text(0.056, k, f"{r.slope_diff:+.3f}" + ("" if sig else " n.s."),
                va="center", ha="right", fontsize=6.2, color=INK if sig else INK2)
    ax.set_yticks(y, [m.replace("FluSight-", "FS-") for m in s.model], fontsize=6.6)
    ax.set_xlabel("change in Brier skill per week of horizon")
    ax.set_xlim(-0.068, 0.058)
    ax.set_xticks([-0.06, -0.04, -0.02, 0, 0.02])
    ax.grid(axis="y", visible=False)
    ax.text(0.056, len(s) - 0.45, "difference", ha="right", fontsize=6.2,
            color=INK2, va="bottom")
    ax.legend(loc="upper center", fontsize=6.2, handletextpad=0.2, ncol=2,
              bbox_to_anchor=(0.42, -0.2), columnspacing=1.2)
    save(fig, figdir, "fig2_horizon_slopes")


# --------------------------------------------------------------------------
def figure_cert(res, figdir):
    c = pd.read_csv(os.path.join(res, "exp_stability_certificate_6scorers.csv"))
    c["rho_crit_plot"] = c.rho_crit.clip(upper=1.0)
    fig, ax = plt.subplots(figsize=(3.35, 2.6))
    x = np.linspace(0, 1, 10)
    ax.plot(x, x, color=INK, lw=0.8)
    pres = c.observed_preserved.astype(str) == "True"
    ax.scatter(c.rho_crit_plot[pres], c.rho[pres], s=22, color=BLUE,
               edgecolor="white", lw=0.8, label=f"preserved ({pres.sum()})")
    ax.scatter(c.rho_crit_plot[~pres], c.rho[~pres], s=26, color=ORANGE,
               edgecolor="white", lw=0.8, marker="D",
               label=f"perturbed ({(~pres).sum()})")
    ax.set_xlabel(r"certificate threshold $\rho_{\mathrm{crit}}$ (capped at 1)")
    ax.set_ylabel(r"determined share $\rho$")
    ax.text(0.6, 0.5, r"$\rho = \rho_{\mathrm{crit}}$", fontsize=7, color=INK)
    ax.set_xlim(0, 1.03)
    ax.set_ylim(0, 0.72)
    ax.legend(loc="upper right", fontsize=6.6)
    save(fig, figdir, "figA_certificate")


def figure_dose(res, figdir):
    d = pd.read_csv(os.path.join(res, "exp_dose_response.csv"))
    fig, axs = plt.subplots(1, 2, figsize=(6.8, 2.2), sharey=True)
    for ax, dom, ttl in zip(axs, ["influenza HA", "vaccination coverage"],
                            ["(a) influenza HA", "(b) vaccination coverage"]):
        t = d[d.domain == dom]
        ax.plot(t.growth, t.rho, color=BLUE, lw=2)
        ax.plot(t.growth, t.rho_star.clip(upper=1), color=AQUA, lw=2)
        ax.plot(t.growth, t.flip_prob, color=ORANGE, lw=2)
        g = t.growth.iloc[-1]
        ax.text(g + 0.02, t.rho.iloc[-1], r"$\rho$", color=INK, va="center")
        ax.text(g + 0.02, min(t.rho_star.iloc[-1], 1), r"$\rho^*$", color=INK, va="center")
        ax.text(g + 0.02, t.flip_prob.iloc[-1], "P(top-1 flip)", color=INK,
                va="center", fontsize=6.6)
        ax.set_title(ttl, pad=3)
        ax.set_xlabel("growth factor $g$")
        ax.set_xlim(1.08, 2.12)
    axs[0].set_ylim(-0.02, 1.05)
    save(fig, figdir, "figA_dose")


def figure_grouped(res, figdir):
    g = pd.read_csv(os.path.join(res, "exp_grouped_leaderboard.csv"))
    g = g[g.method != "neg_cur_freq"].sort_values("reported")
    y = np.arange(len(g))
    fig, ax = plt.subplots(figsize=(3.35, 2.6))
    for k, (_, r) in enumerate(g.iterrows()):
        ax.plot([r.reported, r.corrected], [k, k], color=AXIS, lw=1.6,
                solid_capstyle="round", zorder=1)
    ax.scatter(g.reported, y, s=24, color=BLUE, edgecolor="white", lw=1,
               label="reported", zorder=2)
    ax.scatter(g.corrected, y, s=24, color=ORANGE, edgecolor="white", lw=1,
               label="corrected", zorder=2)
    ax.set_yticks(y, g.method, fontsize=6.4)
    ax.set_xlabel(r"grouped AUC (influenza, $\rho = 0.683$)")
    ax.grid(axis="y", visible=False)
    ax.legend(loc="lower right", fontsize=6.4)
    save(fig, figdir, "figA_grouped")


def main(res, figdir):
    os.makedirs(figdir, exist_ok=True)
    figure1(res, figdir)
    figure2(res, figdir)
    figure_cert(res, figdir)
    figure_dose(res, figdir)
    figure_grouped(res, figdir)
    print("figures written to", figdir)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
