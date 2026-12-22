"""Exact block decompositions.

Pairwise-linear metric M = mean over (positive, negative) pairs of psi(s_p, s_n).
Partition the pairs into blocks; M is the pair-count-weighted mean of block means
(Theorem: generalised blend). Nothing depends on psi.
"""
import numpy as np


def auc_kernel(a, b):
    return (a > b) + 0.5 * (a == b)


def pair_mean(sp, sn, psi=auc_kernel):
    sp = np.asarray(sp, float)
    sn = np.asarray(sn, float)
    if len(sp) == 0 or len(sn) == 0:
        return np.nan
    return float(psi(sp[:, None], sn[None, :]).mean())


def auc(scores, y):
    """Rank-based AUC, O(n log n), ties counted 1/2."""
    from scipy.stats import rankdata
    s = np.asarray(scores, float)
    y = np.asarray(y).astype(bool)
    P, N = y.sum(), (~y).sum()
    if P == 0 or N == 0:
        return np.nan
    r = rankdata(s)
    return float((r[y].sum() - P * (P + 1) / 2) / (P * N))


def four_blocks(scores, y, det, psi=None):
    """Blocks over (positive, negative) pairs split by determined membership of each.

    Returns dict with block means A[aa], A[ad], A[da], A[dd] (first letter = positive,
    second = negative; a = attainable, d = determined) and the pair weights w[..].
    sum_w w * A equals the reported metric exactly.
    """
    s = np.asarray(scores, float)
    y = np.asarray(y).astype(bool)
    d = np.asarray(det).astype(bool)
    groups = {"a": ~d, "d": d}
    out_A, out_w = {}, {}
    P, N = y.sum(), (~y).sum()
    for gp, mp in groups.items():
        for gn, mn in groups.items():
            sp, sn = s[y & mp], s[~y & mn]
            out_w[gp + gn] = len(sp) * len(sn) / (P * N) if P * N else np.nan
            if psi is None:
                out_A[gp + gn] = _fast_cross_auc(sp, sn)
            else:
                out_A[gp + gn] = pair_mean(sp, sn, psi)
    return out_A, out_w


def _fast_cross_auc(sp, sn):
    if len(sp) == 0 or len(sn) == 0:
        return np.nan
    sn_sorted = np.sort(sn)
    lt = np.searchsorted(sn_sorted, sp, side="left")
    le = np.searchsorted(sn_sorted, sp, side="right")
    return float((lt + 0.5 * (le - lt)).sum() / (len(sp) * len(sn)))


def blend(scores, y, det):
    """Binary AUC blend with determined negatives only.

    Returns rho, A_rep, A_att, A_det with A_rep = (1-rho) A_att + rho A_det exactly.
    Raises if a determined example is positive (then use four_blocks).
    """
    y = np.asarray(y).astype(bool)
    det = np.asarray(det).astype(bool)
    if (y & det).any():
        raise ValueError("determined set contains positives; use four_blocks")
    A, w = four_blocks(scores, y, det)
    rho = w["ad"]
    return dict(rho=rho, A_rep=auc(scores, y), A_att=A["aa"], A_det=A["ad"])


def additive(loss, det):
    """Additive metric (mean per-example loss): weight phi = m / n, exact."""
    loss = np.asarray(loss, float)
    det = np.asarray(det).astype(bool)
    phi = det.mean()
    return dict(phi=phi, M_rep=loss.mean(), M_att=loss[~det].mean(),
                M_det=loss[det].mean() if det.any() else np.nan)


def precision_at_k(scores, y, det, k):
    """Precision@k reported vs on attainable examples only.

    Proposition (one-sided bound): with only determined NEGATIVES,
    0 <= P@k_att - P@k_rep <= d_k / k, where d_k is the number of determined
    examples among the reported top-k. Returns both and d_k.
    """
    s = np.asarray(scores, float)
    y = np.asarray(y).astype(bool)
    det = np.asarray(det).astype(bool)
    order = np.argsort(-s, kind="stable")
    top = order[:k]
    p_rep = y[top].mean()
    att_order = order[~det[order]]
    p_att = y[att_order[:k]].mean()
    return dict(P_rep=float(p_rep), P_att=float(p_att), d_k=int(det[top].sum()), k=k)


def ovr_blocks(P, outcome, impossible):
    """Multiclass one-vs-rest AUC per class with class-specific determined negatives.

    P: (n, C) probabilities; outcome: (n,) observed class index;
    impossible: (n, C) bool, class c impossible for item i (never observed).
    Returns per class: rho_c, A_rep_c, A_att_c, A_det_c.
    """
    P = np.asarray(P, float)
    outcome = np.asarray(outcome)
    imp = np.asarray(impossible).astype(bool)
    rows = []
    for c in range(P.shape[1]):
        y = outcome == c
        if y.sum() == 0 or (~y).sum() == 0:
            rows.append(dict(c=c, rho=np.nan, A_rep=np.nan, A_att=np.nan, A_det=np.nan))
            continue
        b = blend(P[:, c], y, imp[:, c])
        rows.append(dict(c=c, **b))
    return rows
