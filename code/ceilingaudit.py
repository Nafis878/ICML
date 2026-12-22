"""
ceilingaudit - detect and correct evaluation bias from feasibility-constrained targets.

A binary target of the form

    Y = 1[ f_{t+h} > g * f_t ]        with f in [0, 1] and g > 1

makes every example with f_t >= 1/g negative with probability one, because Y = 1
would require f_{t+h} > 1. Those *forced negatives* are identifiable from f_t
alone, so any scorer that reacts to f_t is credited (or penalised) for ordering
them, and the reported discrimination metric is biased by a predictable amount.

This module measures that bias and reports the corrected metric.

Definitions
-----------
q          attainable negatives
m          forced negatives (f_t >= 1/g)
rho        m / (q + m), the share of NEGATIVES that are forced
kappa_t    m_t / q_t, per group t
A_att      AUC against attainable negatives only  (the honest quantity)
A_forced   AUC against forced negatives only
A_rep      AUC as ordinarily reported

Identities (exact, for Mann-Whitney AUC with ties at one half)
--------------------------------------------------------------
    (1)  A_rep  = (1 - rho) * A_att + rho * A_forced
    (2)  bias   = A_rep - A_att = rho * (A_forced - A_att)
    (3)  1 - A_rep = (1 - rho) * (1 - A_att)          when A_forced = 1
    (4)  Strat_rep = sum_t w_t (A_t^att + kappa_t A_t^forced)
                     / sum_t w_t (1 + kappa_t)        with w_t = P_t q_t

Equations (1), (2) and (4) are algebraic identities, not approximations: they
hold exactly for any scorer and any score distribution. Sampling uncertainty
enters only through the estimates of rho, kappa and the AUCs themselves.

No dependencies beyond numpy. Pandas is optional and used only for table output.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass, field

import numpy as np

__all__ = ["auc", "forced_mask", "audit", "AuditResult"]


# --------------------------------------------------------------------------- #
# AUC
# --------------------------------------------------------------------------- #

def auc(y, s):
    """Mann-Whitney AUC with ties counted at one half. O(n log n).

    Returns nan when either class is empty, rather than raising, so that a
    group with no positives does not abort a whole audit.
    """
    y = np.asarray(y)
    s = np.asarray(s, dtype=float)
    pos = y == 1
    n_pos = int(pos.sum())
    n_neg = int(y.size - n_pos)
    if n_pos == 0 or n_neg == 0:
        return np.nan
    order = np.argsort(s, kind="mergesort")
    ranks = np.empty(s.size, dtype=float)
    ranks[order] = np.arange(1, s.size + 1, dtype=float)
    # average ranks within ties, which is what gives ties their half credit
    su = s[order]
    i = 0
    while i < su.size:
        j = i + 1
        while j < su.size and su[j] == su[i]:
            j += 1
        if j - i > 1:
            ranks[order[i:j]] = ranks[order[i:j]].mean()
        i = j
    return (ranks[pos].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def forced_mask(cur_freq, growth, upper=1.0):
    """Rows whose growth target is arithmetically unreachable.

    `upper` is the support's upper bound (1.0 for a proportion). A row is
    forced when cur_freq >= upper / growth.
    """
    return np.asarray(cur_freq, dtype=float) >= (upper / float(growth))


# --------------------------------------------------------------------------- #
# Result
# --------------------------------------------------------------------------- #

@dataclass
class AuditResult:
    n: int
    n_pos: int
    growth: float
    ceiling: float
    q: int
    m: int
    rho: float
    positives_among_forced: int
    A_att: float = np.nan
    A_forced: float = np.nan
    A_reported: float = np.nan
    bias: float = np.nan
    bias_predicted: float = np.nan
    strat_reported: float = np.nan
    strat_predicted: float = np.nan
    strat_att: float = np.nan
    groups: object = None          # DataFrame-like per-group table, or None
    _residual: float = field(default=np.nan, repr=False)

    @property
    def corrected(self):
        """The honest pooled metric: AUC against attainable negatives only."""
        return self.A_att

    @property
    def corrected_stratified(self):
        return self.strat_att

    def summary(self) -> str:
        L = [
            f"ceilingaudit: n={self.n:,}  positives={self.n_pos:,}  "
            f"growth={self.growth:g}  ceiling={self.ceiling:.4f}",
            f"  forced negatives m={self.m:,}   attainable negatives q={self.q:,}",
            f"  rho = m/(q+m) = {self.rho:.4f}   "
            f"({self.rho:.1%} of all negatives are arithmetically forced)",
            f"  positives among forced rows: {self.positives_among_forced}"
            f"{'  <-- EXPECTED 0' if self.positives_among_forced else '  (as required)'}",
        ]
        if np.isfinite(self.A_reported):
            L += [
                f"  A_reported = {self.A_reported:.4f}   "
                f"A_att = {self.A_att:.4f}   A_forced = {self.A_forced:.4f}",
                f"  bias (eq 2) = {self.bias:+.4f}   "
                f"predicted = {self.bias_predicted:+.4f}   "
                f"residual = {self._residual:.2e}",
            ]
        if np.isfinite(self.strat_reported):
            L += [
                f"  stratified reported = {self.strat_reported:.4f}   "
                f"predicted (eq 4) = {self.strat_predicted:.4f}",
                f"  stratified corrected = {self.strat_att:.4f}",
            ]
        return "\n".join(L)


# --------------------------------------------------------------------------- #
# Audit
# --------------------------------------------------------------------------- #

def audit(cur_freq, label, score=None, group=None, growth=1.25, upper=1.0,
          check=True):
    """Audit a feasibility-constrained target for ceiling-induced bias.

    Parameters
    ----------
    cur_freq : array
        The baseline quantity f_t that the growth target multiplies.
    label : array of {0, 1}
        The realised binary target.
    score : array, optional
        Model scores. Without it only the structural quantities (rho, kappa)
        are computed.
    group : array, optional
        Group/query identifier (forecast origin, user, patient, region). Needed
        for the stratified quantities of equation (4).
    growth : float
        The multiplicative growth factor g.
    upper : float
        Upper bound of the target's support. 1.0 for a proportion.
    check : bool
        Warn when a positive is found above the ceiling, which means the data
        contradict the stated target definition.
    """
    cur = np.asarray(cur_freq, dtype=float)
    y = np.asarray(label).astype(int)
    if cur.shape != y.shape:
        raise ValueError("cur_freq and label must have the same shape")
    if not np.isin(y, (0, 1)).all():
        raise ValueError("label must contain only 0 and 1")
    if growth <= 1:
        raise ValueError("growth must exceed 1 for a ceiling to exist")

    fo = forced_mask(cur, growth, upper)
    pos_forced = int(y[fo].sum())
    q = int(((y == 0) & ~fo).sum())
    m = int(fo.sum())
    rho = m / (q + m) if (q + m) else np.nan

    if check and pos_forced:
        warnings.warn(
            f"ceilingaudit: {pos_forced} positive(s) lie above the ceiling "
            f"{upper/growth:.4f}. The target as stated is unreachable there, so "
            "either `growth`/`upper` is wrong or the labels were not built from "
            "this definition.", RuntimeWarning, stacklevel=2)

    res = AuditResult(n=int(y.size), n_pos=int(y.sum()), growth=float(growth),
                      ceiling=float(upper) / float(growth), q=q, m=m, rho=rho,
                      positives_among_forced=pos_forced)

    if score is None:
        return res

    s = np.asarray(score, dtype=float)
    if s.shape != y.shape:
        raise ValueError("score must have the same shape as label")

    keep_att = ~fo                      # positives + attainable negatives
    keep_for = fo | (y == 1)            # positives + forced negatives
    res.A_att = auc(y[keep_att], s[keep_att])
    res.A_forced = auc(y[keep_for], s[keep_for]) if m else np.nan
    res.A_reported = auc(y, s)
    res.bias = res.A_reported - res.A_att
    if m and np.isfinite(res.A_forced):
        res.bias_predicted = rho * (res.A_forced - res.A_att)
        res._residual = abs(res.bias - res.bias_predicted)
    else:
        res.bias_predicted = 0.0
        res._residual = abs(res.bias)

    if group is None:
        return res

    g = np.asarray(group)
    rows, num_r, den_r, num_a, den_a = [], 0.0, 0.0, 0.0, 0.0
    for t in np.unique(g):
        sel = g == t
        yt, st, ft = y[sel], s[sel], fo[sel]
        Pt = int(yt.sum())
        qt = int(((yt == 0) & ~ft).sum())
        mt = int(ft.sum())
        if Pt == 0 or qt == 0:
            continue
        aA = auc(yt[~ft], st[~ft])
        aF = auc(yt[ft | (yt == 1)], st[ft | (yt == 1)]) if mt else 0.0
        aR = auc(yt, st)
        w = Pt * qt
        num_r += Pt * (qt + mt) * aR
        den_r += Pt * (qt + mt)
        num_a += w * aA
        den_a += w
        rows.append(dict(group=t, P=Pt, q=qt, m=mt, kappa=mt / qt, w=w,
                         A_att=aA, A_forced=aF, A_reported=aR))

    if rows:
        W = np.array([r["w"] for r in rows], dtype=float)
        K = np.array([r["kappa"] for r in rows], dtype=float)
        AA = np.array([r["A_att"] for r in rows], dtype=float)
        AF = np.array([r["A_forced"] for r in rows], dtype=float)
        res.strat_reported = num_r / den_r
        res.strat_predicted = np.sum(W * (AA + K * AF)) / np.sum(W * (1 + K))
        res.strat_att = num_a / den_a
        try:
            import pandas as pd
            res.groups = pd.DataFrame(rows)
        except ImportError:
            res.groups = rows
    return res
