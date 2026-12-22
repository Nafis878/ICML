#!/usr/bin/env python3
"""Methodology diagram (Figure 1): the four stages of a support-aware leaderboard audit.

Schematic, not data: every glyph value below is illustrative and the figure says so in its
footer. Visual grammar follows the Science (AAAS) editorial style of the aesthetic-science design
system (github.com/wapsyed/aesthetic-science, styles/science/SKILL.md): pure white canvas, thick
black top bar, solid black numbered badges, dotted grey stage dividers, no boxes or shadows,
condensed sans labels, burnt orange (focal) and steel blue (structural) accents, thin leader lines
ending in a black dot with a white halo, and a hairline glossary footer.

Usage: python fig_method.py FIG_DIR
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Rectangle  # noqa: E402

INK, CHAR, SLATE, COOL = "#111111", "#1F2937", "#4B5563", "#8A99A8"
DOT, HAIR, WHITE = "#9CA3AF", "#D1D5DB", "#FFFFFF"
ORANGE, AMBER, OCHRE = "#C84B11", "#E67822", "#FCEBD2"
STEEL, STEEL2, ICE = "#2B5C8F", "#4E89AE", "#DCEBF4"
COND, SANS = "Arial Narrow", "Arial"

plt.rcParams.update({
    "font.family": SANS, "pdf.fonttype": 42, "savefig.dpi": 300,
    "mathtext.fontset": "custom", "mathtext.rm": SANS, "mathtext.it": f"{SANS}:italic",
    "mathtext.bf": f"{SANS}:bold",
})

W, H = 6.75, 2.32
TOP = H - 0.055
N = 4
MARGIN = 0.04
CW = (W - 2 * MARGIN) / N
GLYPH_LO, GLYPH_HI = 0.98, 1.84


def leader(ax, x0, y0, x1, y1):
    """Thin leader line from a label (x0, y0) to a target (x1, y1): black dot with white halo."""
    ax.plot([x0, x1], [y0, y1], color=INK, lw=0.6, zorder=6, solid_capstyle="butt")
    ax.add_patch(Circle((x1, y1), 0.028, color=WHITE, zorder=7))
    ax.add_patch(Circle((x1, y1), 0.017, color=INK, zorder=8))


def header(ax, k, eyebrow, title):
    x0 = MARGIN + k * CW + 0.07
    yb = H - 0.30
    ax.add_patch(Circle((x0 + 0.10, yb), 0.092, color=INK, zorder=5))
    ax.text(x0 + 0.10, yb - 0.004, str(k + 1), color=WHITE, ha="center", va="center",
            fontsize=8.2, fontweight="bold", zorder=6)
    ax.text(x0 + 0.245, yb + 0.062, eyebrow, color=ORANGE, fontsize=5.8, fontfamily=COND,
            fontweight="bold", va="center")
    ax.text(x0 + 0.245, yb - 0.048, title, color=INK, fontsize=8.2, fontfamily=COND,
            fontweight="bold", va="center")
    return x0


def caption(ax, x0, lead, tail):
    ax.text(x0, 0.84, lead, color=INK, fontsize=6.4, fontweight="bold", va="top")
    ax.text(x0, 0.70, tail, color=SLATE, fontsize=6.0, va="top", linespacing=1.28)


def stage_flag(ax):
    x0 = header(ax, 0, "SECTION 2  \u00b7  THE PROBLEM", "FLAG THE IMPOSSIBLE")
    rows, cols, step, r = 5, 9, 0.122, 0.042
    det = {(0, 6), (0, 7), (0, 8), (1, 7), (1, 8), (2, 8), (1, 3), (3, 1), (4, 5), (2, 0), (4, 8)}
    gx, gy = x0 + 0.10, GLYPH_HI - 0.08
    for i in range(rows):
        for j in range(cols):
            cx, cy = gx + j * step, gy - i * step
            if (i, j) in det:
                ax.add_patch(Circle((cx, cy), r, facecolor=AMBER, edgecolor=ORANGE, lw=0.7, zorder=3))
            else:
                ax.add_patch(Circle((cx, cy), r, facecolor=ICE, edgecolor=STEEL2, lw=0.6, zorder=3))
    ly = gy - rows * step - 0.03
    ax.add_patch(Circle((gx, ly), 0.03, facecolor=ICE, edgecolor=STEEL2, lw=0.6))
    ax.text(gx + 0.06, ly, "attainable", fontsize=5.9, color=CHAR, va="center")
    ax.add_patch(Circle((gx + 0.58, ly), 0.03, facecolor=AMBER, edgecolor=ORANGE, lw=0.7))
    ax.text(gx + 0.64, ly, "determined", fontsize=5.9, color=CHAR, va="center")
    caption(ax, x0, "Flag units whose outcome is fixed",
            "e.g. a fall below zero admissions, a\nreadmission after death, a link that\n"
            "WordNet never makes. Each rule is\naudited as Category I, II or III.")


def stage_split(ax):
    x0 = header(ax, 1, "SECTION 2  \u00b7  THE PROBLEM", "SPLIT THE SCORE")
    scale, w = 1.05, 0.7
    bx = x0 + 0.15
    bars = {"A": (0.60, 0.95, GLYPH_HI - 0.30), "B": (0.70, 0.40, GLYPH_HI - 0.60)}
    for name, (h, rr, y) in bars.items():
        hw, rw = w * h * scale, (1 - w) * rr * scale
        ax.add_patch(Rectangle((bx, y), hw, 0.15, facecolor=STEEL, edgecolor="none", zorder=3))
        ax.add_patch(Rectangle((bx + hw, y), rw, 0.15, facecolor=AMBER, edgecolor="none",
                               hatch="//////", zorder=3))
        ax.add_patch(Rectangle((bx + hw, y), rw, 0.15, facecolor="none", edgecolor=ORANGE, lw=0.6, zorder=4))
        ax.text(bx - 0.07, y + 0.075, name, fontsize=8, fontfamily=COND, fontweight="bold",
                color=INK, ha="right", va="center")
        ax.plot([bx + hw + rw] * 2, [y - 0.03, y + 0.18], color=INK, lw=0.8, zorder=5)
    yA = bars["A"][2]
    hwA, rwA = w * 0.60 * scale, (1 - w) * 0.95 * scale
    ax.text(bx + hwA / 2, yA + 0.20, r"$wH$ honest", fontsize=6.0, color=STEEL, ha="center", va="bottom")
    ax.text(bx + hwA + rwA + 0.06, yA + 0.075, r"$(1-w)R$" + "\nhidden", fontsize=6.0, color=ORANGE,
            ha="left", va="center", linespacing=1.15)
    ty = bars["B"][2] - 0.11
    ax.text(bx, ty, "published", fontsize=5.9, color=SLATE, va="center")
    ax.text(bx + 0.40, ty, "A > B", fontsize=6.4, color=INK, fontweight="bold", va="center")
    ax.text(bx + 0.76, ty, "honest", fontsize=5.9, color=SLATE, va="center")
    ax.text(bx + 1.03, ty, "B > A", fontsize=6.4, color=STEEL, fontweight="bold", va="center")
    caption(ax, x0, "Every score hides a remainder",
            r"$M = wH + (1-w)R$. Counts fix $w$;" + "\n"
            r"$R$ is never published, so the" + "\n"
            "leaderboard can hide a reversal.")


def stage_identify(ax):
    x0 = header(ax, 2, "SECTION 3  \u00b7  IDENTIFICATION", "IDENTIFY THE RANKING")
    xs = [x0 + 0.14 + 0.17 * i for i in range(5)]
    ivs = [(1.50, 1.83), (1.27, 1.60), (1.19, 1.52), (1.04, 1.37), (1.00, 1.33)]
    mm = [1.70, 1.47, 1.40, 1.25, 1.21]
    ax.add_patch(Rectangle((xs[1] - 0.05, 1.27), xs[2] - xs[1] + 0.10, 0.25, facecolor=OCHRE,
                           edgecolor="none", zorder=1))
    for i, (x, (lo, hi), m) in enumerate(zip(xs, ivs, mm)):
        ax.plot([x, x], [lo, hi], color="#C9D3DD", lw=5.5, solid_capstyle="butt", zorder=3)
        ax.plot(x, m, "o", ms=3.4, color=INK, mec=WHITE, mew=0.6, zorder=4)
        ax.text(x, GLYPH_LO - 0.035, str(i + 1), fontsize=6.0, color=SLATE, ha="center", va="top")
    ax.plot([xs[0] - 0.08, xs[4] + 0.08], [1.415, 1.415], color=STEEL, lw=0.8, ls=(0, (3, 2)), zorder=2)
    ax.text((xs[1] + xs[2]) / 2 + 0.02, 1.73, "open", fontsize=6.2, color=ORANGE, fontweight="bold",
            ha="center", va="center")
    ax.text((xs[1] + xs[2]) / 2 + 0.02, 1.645, "2 vs 3", fontsize=5.9, color=CHAR, ha="center", va="center")
    lx = xs[4] + 0.15
    ax.text(lx, 1.62, "certified", fontsize=6.2, color=STEEL, fontweight="bold", va="center")
    ax.text(lx, 1.52, "1 above 4, 5", fontsize=5.9, color=CHAR, va="center")
    leader(ax, lx + 0.10, 1.47, xs[4] + 0.08, 1.415)
    caption(ax, x0, "Certify only disjoint intervals",
            "Consistent rankings are the linear\nextensions of an interval order.\n"
            "Scores never identify a reversal.")


def stage_disclose(ax):
    x0 = header(ax, 3, "SECTION 4  \u00b7  DISCLOSURE", "DISCLOSE A FEW BITS")
    mid = 1.45
    widths = [0.74, 0.37, 0.09]
    xs = [x0 + 0.14 + 0.19 * i for i in range(3)]
    for x, wd, lab in zip(xs, widths, ["0", "1", "3"]):
        col = "#C9D3DD" if lab == "0" else STEEL
        ax.plot([x, x], [mid - wd / 2 + 0.03, mid + wd / 2 + 0.03], color=col, lw=5.5,
                solid_capstyle="butt", zorder=3)
        ax.plot(x, mid + 0.02, "o", ms=3.4, color=INK, mec=WHITE, mew=0.6, zorder=4)
        ax.text(x, GLYPH_LO - 0.035, lab, fontsize=6.0, color=SLATE, ha="center", va="top")
    ax.text(xs[2] + 0.09, GLYPH_LO - 0.035, "bits", fontsize=5.9, color=SLATE, ha="left", va="top")
    gx, gy = x0 + 0.90, mid + 0.02
    nodes = {"i": (gx, gy + 0.24), "j": (gx + 0.40, gy + 0.24), "k": (gx + 0.20, gy - 0.10)}
    for a, b in [("i", "j"), ("j", "k"), ("i", "k")]:
        (xa, ya), (xb, yb) = nodes[a], nodes[b]
        ax.plot([xa, xb], [ya, yb], color=ORANGE if (a, b) == ("i", "j") else COOL, lw=0.9, zorder=2)
    for n, (x, y) in nodes.items():
        ax.add_patch(Circle((x, y), 0.062, facecolor=WHITE, edgecolor=INK, lw=0.8, zorder=3))
        ax.text(x, y - 0.005, n, fontsize=6.6, ha="center", va="center", style="italic", zorder=4)
    ax.text(gx + 0.20, gy + 0.31, r"$D_{ij}$", fontsize=6.4, color=ORANGE, ha="center", va="bottom")
    ax.text(gx + 0.20, GLYPH_LO - 0.035, "pairwise rates", fontsize=5.9, color=SLATE,
            ha="center", va="top")
    caption(ax, x0, "A few bits certify far more",
            "Quantising one block score is\nminimax; pairwise disagreement makes\n"
            "the check a shortest path; missed\nflags cost a known amount.")


def main(figdir):
    fig = plt.figure(figsize=(W, H))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis("off")
    ax.add_patch(Rectangle((0, TOP), W, H - TOP, color=INK, zorder=1))
    for k in range(1, N):
        x = MARGIN + k * CW
        ax.plot([x, x], [0.42, H - 0.17], color=DOT, lw=0.9, ls=(0, (1, 2.2)), zorder=1)
        ax.annotate("", xy=(x + 0.06, (GLYPH_LO + GLYPH_HI) / 2), xytext=(x - 0.06, (GLYPH_LO + GLYPH_HI) / 2),
                    arrowprops=dict(arrowstyle="-|>,head_length=0.22,head_width=0.11", color=INK, lw=0.8),
                    zorder=9)
    stage_flag(ax)
    stage_split(ax)
    stage_identify(ax)
    stage_disclose(ax)
    ax.plot([MARGIN, W - MARGIN], [0.27, 0.27], color=HAIR, lw=0.6)
    sep = "  \u00b7  "
    ax.text(MARGIN, 0.14,
            r"$M$ published score" + sep + r"$H$ honest score on attainable units" + sep
            + r"$R$ score on determined units" + sep + r"$w=1-\rho$ honest share, from counts" + sep
            + "values in the glyphs are schematic",
            fontsize=5.7, color=SLATE, va="center")
    os.makedirs(figdir, exist_ok=True)
    fig.savefig(os.path.join(figdir, "fig_method.pdf"))
    fig.savefig(os.path.join(figdir, "fig_method.png"), dpi=220)
    plt.close(fig)
    print("wrote", os.path.join(figdir, "fig_method.pdf"))


if __name__ == "__main__":
    main(sys.argv[1])
