"""Certificates that need only published scores.

Setting. K models are scored on a common evaluation set with a pairwise-linear
(or additive) metric whose kernel takes values in [a, b]. A share w of the
weight in each model's reported score falls on "honest" units (attainable pairs
or attainable rows); the rest (share 1 - w = rho in the determined-negatives
case) falls on units whose contribution is unconstrained in [a, b]. Then

    M_rep = w * M_att + (1 - w) * M_other,   M_other in [a, b],

so M_att lies in the interval

    I(M_rep, w) = [ (M_rep - (1-w) b) / w ,  (M_rep - (1-w) a) / w ]  intersected with [a, b].

Theorem (sharp certificate). Using only (M_rep_i, w_i, [a, b]):
  (i)  the honest order of i and j is certified iff I_i and I_j are disjoint;
  (ii) no procedure using only these quantities can certify more, because every
       pair of points of I_i x I_j is realised by some block scores (each model's
       determined block can be chosen independently; up to the lattice of attainable
       values for discrete kernels such as AUC).
  With common w = 1 - rho, disjointness is |Delta_rep| > rho (b - a).
"""
import itertools

import numpy as np


def interval(m_rep, w, a=0.0, b=1.0):
    m_rep = np.asarray(m_rep, float)
    w = np.asarray(w, float)
    lo = (m_rep - (1 - w) * b) / w
    hi = (m_rep - (1 - w) * a) / w
    lo, hi = np.maximum(lo, a), np.minimum(hi, b)
    # the identified set is never empty (it contains the honest score); at m_rep = b the lower
    # end can exceed the upper end by one rounding step, which would certify spuriously
    return np.minimum(lo, hi), hi


def pair_certified(mi, mj, wi, wj, a=0.0, b=1.0):
    li, ui = interval(mi, wi, a, b)
    lj, uj = interval(mj, wj, a, b)
    return bool(li > uj or lj > ui)


def certified_pairs(scores, w, a=0.0, b=1.0):
    """scores: dict name -> M_rep; w: scalar or dict name -> honest share."""
    names = list(scores)
    W = {n: (w[n] if isinstance(w, dict) else w) for n in names}
    out = []
    for i, j in itertools.combinations(names, 2):
        out.append(dict(i=i, j=j, d_rep=scores[i] - scores[j],
                        certified=pair_certified(scores[i], scores[j], W[i], W[j], a, b)))
    return out


def possible_winners(scores, w, a=0.0, b=1.0, higher_is_better=True):
    """Models that can be the honest leader given only published scores (exact set).

    i is a possible winner iff its upper end is at least every other model's lower end
    (higher is better). The leader is certified iff this set has one element.
    """
    names = list(scores)
    W = {n: (w[n] if isinstance(w, dict) else w) for n in names}
    L, U = {}, {}
    for n in names:
        lo, hi = interval(scores[n], W[n], a, b)
        L[n], U[n] = float(lo), float(hi)
    if not higher_is_better:
        L, U = {n: -U[n] for n in names}, {n: -L[n] for n in names}
    res = []
    for n in names:
        if all(U[n] >= L[m] for m in names if m != n):
            res.append(n)
    return res


def topk_certified(scores, w, k, a=0.0, b=1.0, higher_is_better=True):
    """The reported top-k SET is certified iff every (inside, outside) pair is certified."""
    names = sorted(scores, key=lambda n: -scores[n] if higher_is_better else scores[n])
    W = {n: (w[n] if isinstance(w, dict) else w) for n in names}
    inside, outside = names[:k], names[k:]
    return all(pair_certified(scores[i], scores[j], W[i], W[j], a, b)
               for i in inside for j in outside)


def max_rank_changes_bound(scores, w, a=0.0, b=1.0):
    """Upper bound on the Kendall distance between reported and honest rankings:
    the number of uncertified pairs. Each single uncertified pair can be reversed
    (sharpness for pairs); not all simultaneously in general."""
    return sum(not p["certified"] for p in certified_pairs(scores, w, a, b))


def ci_certificate(delta_lo, delta_hi, rho_upper, B=1.0):
    """Uncertainty-aware certificate for the POPULATION ordering.

    If [delta_lo, delta_hi] is a (1-alpha1) interval for the population Delta_rep and
    rho_upper a (1-alpha2) upper bound for the population rho, the population honest
    sign is certified at level 1 - alpha1 - alpha2 when the interval excludes
    [-rho_upper B, rho_upper B]."""
    return bool(delta_lo > rho_upper * B or delta_hi < -rho_upper * B)


def minimax_estimate(m_rep, w, a=0.0, b=1.0):
    """Theorem T6: the identified set of M_att given (M_rep, w, [a, b]) is interval();
    every estimator has worst-case absolute error >= half its width, and the midpoint
    attains it. Returns (midpoint, half_width)."""
    lo, hi = interval(m_rep, w, a, b)
    return (lo + hi) / 2, (hi - lo) / 2


def ladder_det_interval(z, q):
    """Theorem T7 (level L1). For a pairwise AUC-type kernel, if a share z of the
    determined negatives and a share q of the positives score below a common threshold t,
    the determined block satisfies z(1-q) <= A_det <= 1 - (1-z) q, and both ends are
    attained (sharp). With z or q unknown (nan) it returns the trivial [0, 1]."""
    if z is None or q is None or np.isnan(z) or np.isnan(q):
        return 0.0, 1.0
    return z * (1 - q), 1 - (1 - z) * q


def ladder_att_interval(a_rep, rho, det_lo, det_hi, a=0.0, b=1.0):
    """A_att interval when A_det is known to lie in [det_lo, det_hi] (T7; L0 is [a, b],
    L2 is a single point and recovers A_att exactly)."""
    lo = (a_rep - rho * det_hi) / (1 - rho)
    hi = (a_rep - rho * det_lo) / (1 - rho)
    return max(lo, a), min(hi, b)


def reverses(d_rep, d_det, rho):
    """Theorem T9: with common rho, Delta_att = (Delta_rep - rho Delta_det)/(1 - rho), so the
    pair reverses iff rho * Delta_det has the sign of Delta_rep and exceeds it in size."""
    return bool(np.sign(d_rep) * rho * d_det > abs(d_rep))


def separated_reversal_possible(rho, se, d_det_max=1.0, z=1.96):
    """Necessary condition (T9) for a reversal of a pair separated at level z: the
    determined share times the largest possible determined-block gap must exceed z*se."""
    return bool(rho * d_det_max > z * se)


def rho_upper_misidentified(m_flagged, false_flags_max, missed_max, n_neg):
    """Upper bound on the true determined share of negatives when the feasibility rule
    may flag up to false_flags_max attainable negatives and miss up to missed_max
    determined ones. The certificate is monotone in rho, so it stays valid with this."""
    # true m lies in [m_flagged - false_flags_max, m_flagged + missed_max]
    return (m_flagged + missed_max) / n_neg


def robust_interval(m_rep, w_lower, a=0.0, b=1.0):
    """T4 (robust identification). Intervals are nested in the honest share w: interval(m, w)
    grows as w falls. If an audit shows the honest share of the TARGET partition is at least
    w_lower (e.g. 1 - (m_flagged + missed_max)/N for determined negatives; false flags only
    raise w), interval(m_rep, w_lower) contains the honest score and is sharp when w_lower is
    attained."""
    return interval(m_rep, w_lower, a, b)


def breakdown_share(d_rep, B=1.0):
    """T4 corollary (robustness radius). With a common share, a pair is certified iff
    |Delta_rep| > rho B, so it stays certified for every true determined share below
    |Delta_rep| / B. Returns that breakdown share."""
    return abs(d_rep) / B


# ---------------------------------------------------------------- exact AUC lattice (L2)
def auc_lattice_segment(k_rep, P, n_att, n_det):
    """L2 for AUC with ties counted 1/2. Counts are in half-wins: the reported AUC is
    k_rep / (2 P (n_att + n_det)). Returns the exact identified set of the attainable AUC as
    the integer range [a_lo, a_hi] of half-win counts over attainable pairs (A_att = a/(2 P
    n_att)). Every integer in the range is realisable, so the endpoints are attained."""
    a_lo = max(0, k_rep - 2 * P * n_det)
    a_hi = min(2 * P * n_att, k_rep)
    return a_lo, a_hi


# ---------------------------------------------------------------- T1 ranking identification
def _bounds(scores, w, a=0.0, b=1.0):
    names = list(scores)
    W = {n: (w[n] if isinstance(w, dict) else w) for n in names}
    L, U = {}, {}
    for n in names:
        lo, hi = interval(scores[n], W[n], a, b)
        L[n], U[n] = float(lo), float(hi)
    return names, L, U


def order_realisable(L, U, order):
    """T1(i). A ranking `order` (best first) is realisable as a weak ordering
    h_order[0] >= h_order[1] >= ... with h_i in [L_i, U_i] iff it is a linear extension of
    the interval order (i above j whenever L_i > U_j). Greedy witness from the bottom."""
    x = -np.inf
    for n in reversed(order):
        x = max(L[n], x)
        if x > U[n] + 1e-12:
            return False
    return True


def rank_ranges(scores, w, a=0.0, b=1.0):
    """T1(iii). Exact identified rank set of each model (1 = best; weak ranks, ties broken
    in the model's favour for 'best' and against it for 'worst'):
    best_i = 1 + #{j : L_j > U_i},  worst_i = K - #{j : U_j < L_i}.
    Every rank in between is realisable."""
    names, L, U = _bounds(scores, w, a, b)
    K = len(names)
    out = {}
    for i in names:
        best = 1 + sum(L[j] > U[i] for j in names if j != i)
        worst = K - sum(U[j] < L[i] for j in names if j != i)
        out[i] = (best, worst)
    return out


def count_identified_rankings(scores, w, a=0.0, b=1.0, max_models=22):
    """T1(ii). Number of linear extensions of the interval order (rankings consistent with
    the published scores), by dynamic programming over subsets. The ranking is identified
    iff the count is 1, i.e. iff all intervals are pairwise disjoint."""
    names, L, U = _bounds(scores, w, a, b)
    K = len(names)
    if K > max_models:
        return None
    above = [0] * K   # bitmask of models that must be ranked above model k
    for k, i in enumerate(names):
        for l, j in enumerate(names):
            if l != k and L[j] > U[i]:
                above[k] |= 1 << l
    f = np.zeros(1 << K, dtype=object)
    f[0] = 1
    for S in range(1 << K):
        if f[S] == 0:
            continue
        for k in range(K):
            if not (S >> k) & 1 and (above[k] & ~S) == 0:
                f[S | (1 << k)] += f[S]
    return int(f[(1 << K) - 1])


# ------------------------------------------- dependent determined blocks (A3 relaxed)
# Side information confines the vector of determined-block scores R to
#   P = { R : lo_i <= R_i <= hi_i,  R_i - R_j <= C[i, j] }     (difference constraints).
# A3 is the box (C = +inf). With a common honest share w, H_i = (M_i - (1 - w) R_i) / w.
def diff_constraint_max(lo, hi, C=None):
    """Dmax[i, j] = max over P of (R_i - R_j), by shortest paths (Floyd-Warshall) in the
    constraint graph with a reference node R_0 = 0; x_v - x_u <= c is an edge u -> v of weight
    c, and max (x_v - x_u) = dist(u -> v) (LP duality for difference constraints).
    Raises ValueError if P is empty (negative cycle)."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    n = len(lo)
    G = np.full((n + 1, n + 1), np.inf)
    np.fill_diagonal(G, 0.0)
    G[0, 1:] = hi            # R_i - R_0 <= hi_i
    G[1:, 0] = -lo           # R_0 - R_i <= -lo_i
    if C is not None:
        C = np.asarray(C, float)
        for i in range(n):
            for j in range(n):
                if i != j and np.isfinite(C[i, j]):
                    G[j + 1, i + 1] = min(G[j + 1, i + 1], C[i, j])  # R_i - R_j <= C[i, j]
    for k in range(n + 1):
        G = np.minimum(G, G[:, [k]] + G[[k], :])
    if (np.diag(G) < -1e-12).any():
        raise ValueError("side information is inconsistent (empty polytope)")
    return G[1:, 1:].T


def dependent_pair_certified(Mi, Mj, w, dmax_ij, dmax_ji):
    """i above j identified iff M_i - M_j > (1 - w) max_P (R_i - R_j); symmetric for j above i.
    Returns +1 (i above j), -1 (j above i) or 0 (not identified)."""
    if Mi - Mj > (1 - w) * dmax_ij + 1e-15:
        return 1
    if Mj - Mi > (1 - w) * dmax_ji + 1e-15:
        return -1
    return 0


def dependent_order_identified(M, w, lo, hi, C, order):
    """A weak ranking `order` (indices, best first) is in the identified set iff the constraint
    graph of P plus the order edges (1 - w)(R_a - R_b) <= M_a - M_b for consecutive a above b has
    no negative cycle."""
    M = np.asarray(M, float)
    n = len(M)
    C2 = np.full((n, n), np.inf) if C is None else np.array(C, float, copy=True)
    for a, b in zip(order[:-1], order[1:]):
        C2[a, b] = min(C2[a, b], (M[a] - M[b]) / (1 - w))
    try:
        diff_constraint_max(lo, hi, C2)
        return True
    except ValueError:
        return False


def dependent_possible_winners(M, w, lo, hi, C=None):
    """i is a possible honest leader iff M_j - M_i <= (1 - w) max_P (R_j - R_i) for every j:
    a negative cycle through the star of order edges into i uses one of them, so the joint
    condition reduces to pairs."""
    D = diff_constraint_max(lo, hi, C)
    M = np.asarray(M, float)
    return [i for i in range(len(M))
            if all(M[j] - M[i] <= (1 - w) * D[j, i] + 1e-15 for j in range(len(M)) if j != i)]


# ------------------------------------------------ rank metrics (MRR, Hits@k) in link prediction
# Query q has n_f[q] feasible wrong candidates and n_i[q] determined (impossible) ones after
# filtering. A reported rank r (1..1+n_f+n_i) allows every honest rank h with
# max(1, r - n_i) <= h <= min(r, 1 + n_f): removing candidates only lowers a rank. Ties are
# ignored. The reader knows the counts, not the ranks.
def hits_interval(n_f, n_i, hits, k):
    """Exact identified set of the honest number of Hits@k given the reported number `hits`.

    Returns (lo, hi) or None if no rank vector has that many reported hits. Queries with
    n_i >= 1 can be honest hits whatever their reported status; queries with n_i = 0 have
    honest = reported; queries whose candidate list is shorter than k always hit."""
    n_f, n_i = np.asarray(n_f, int), np.asarray(n_i, int)
    size = 1 + n_f + n_i
    forced = size <= k                       # always a reported hit
    a, z = n_i >= 1, n_i == 0
    if not (forced.sum() <= hits <= len(n_i)):
        return None
    # lower end: honest hits >= reported hits, and a reported miss can stay an honest miss only
    # if 1 + n_f > k (some feasible candidates can sit above the truth)
    can_miss_honest = 1 + n_f > k
    lo = hits + max(0, (len(n_i) - hits) - int((can_miss_honest & ~forced).sum()))
    # upper end: honest hits on every query with n_i >= 1, reported hits spent on n_i = 0 first
    fz = int((forced & z).sum())
    fa = int((forced & a).sum())
    z_hits = fz + min(int(z.sum()) - fz, hits - fz - fa)
    hi = int(a.sum()) + z_hits
    return lo, hi


def mrr_witness(n_f, n_i, target):
    """An explicit rank vector whose reported MRR is close to `target` and whose honest MRR is
    as large as the construction allows: every query with n_i >= 1 is honestly ranked first.

    Returns (r, h, reported, honest) with integer arrays r (reported) and h (honest), or None
    if the target is below the smallest reported MRR of such a vector."""
    n_f, n_i = np.asarray(n_f, int), np.asarray(n_i, int)
    Q = len(n_i)
    a = n_i >= 1
    r = np.where(a, 1 + n_i, 1 + n_f).astype(np.int64)  # least reported mass
    deficit = Q * target - (1.0 / r).sum()
    if deficit < -1e-12:
        return None
    # spend the deficit on n_i = 0 queries first (honest = reported), then on the others
    for q in list(np.flatnonzero(~a)) + list(np.flatnonzero(a)):
        if deficit <= 0:
            break
        cur = 1.0 / r[q]
        want = min(1.0, cur + deficit)
        new_r = max(1, int(round(1.0 / want)))
        if 1.0 / new_r > cur + deficit + 1e-15:      # never overshoot by rounding up
            new_r += 1
        deficit -= 1.0 / new_r - cur
        r[q] = new_r
    h = np.where(a, 1, r)
    assert np.all(r >= 1) and np.all(r <= 1 + n_f + n_i)
    assert np.all(h >= np.maximum(1, r - n_i)) and np.all(h <= np.minimum(r, 1 + n_f))
    return r, h, float((1.0 / r).mean()), float((1.0 / h).mean())


# ---------------------------------------------------------------- T3 minimal disclosure
def quantised_disclosure_width(n_points, K, step):
    """T3. A_det ranges over n_points consecutive lattice values of spacing `step`. Any
    K-valued disclosure leaves some message whose cell holds >= ceil(n_points / K) of them,
    i.e. width >= (ceil(n/K) - 1) * step; quantising A_det into K blocks of consecutive
    values attains this. Returns the minimax width."""
    return (int(np.ceil(n_points / K)) - 1) * step


def levels_needed(rho, gap, width0=1.0):
    """T3 consequence: K-level quantised disclosure certifies every pair whose honest gap
    exceeds 2 rho width0 / ((1 - rho) K) (sufficient). Returns the smallest such K for `gap`."""
    if gap <= 0:
        return np.inf
    return int(np.floor(2 * rho * width0 / ((1 - rho) * gap))) + 1


# ---------------------------------------------------------------- P5 population test
def population_test(d_hat, se, rho_bar, B=1.0):
    """P5. Two-sided p-value for certifying the POPULATION honest sign: H0 is that the
    population ordering is not identified, |Delta_pop| <= rho B. Reject when
    (|d_hat| - rho_bar B)/se is large. Valid (asymptotically) whenever d_hat is
    asymptotically normal with consistent se and rho_bar >= rho (or is a 1 - alpha2 upper
    bound, adding alpha2 by a union bound). Holm over pairs controls the FWER of false
    certifications under arbitrary dependence."""
    from scipy.stats import norm
    if not np.isfinite(se) or se <= 0:
        return 0.0 if abs(d_hat) > rho_bar * B else 1.0
    t = (abs(d_hat) - rho_bar * B) / se
    return float(min(1.0, 2 * norm.sf(t)))


def att_mean_shift_bound(n_att_true, n_att_flag, sym_diff_true_only, sym_diff_flag_only,
                         a=0.0, b=1.0):
    """|mean over A - mean over A_hat| <= (b-a)(|A minus A_hat|/|A| + |A_hat minus A|/|A_hat|)
    for averages of per-unit values in [a, b] (used for corrected-score error when the
    rule misidentifies units)."""
    return (b - a) * (sym_diff_true_only / n_att_true + sym_diff_flag_only / n_att_flag)
