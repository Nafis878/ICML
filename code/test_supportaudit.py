"""Numerical checks of every identity, bound and certificate in the paper.

Run:  python -m pytest -q code/test_supportaudit.py
"""
import itertools
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import certify, decompose, scoring  # noqa: E402

R = np.random.default_rng(20261222)


def _config(n=200):
    y = R.random(n) < R.uniform(0.1, 0.5)
    det = (~y) & (R.random(n) < R.uniform(0.05, 0.6))
    return y, det


# ---------------------------------------------------------------- decompositions
def test_four_blocks_exact_with_determined_positives():
    for _ in range(300):
        n = 150
        y = R.random(n) < 0.3
        det = R.random(n) < 0.3
        s = R.normal(size=n) + y
        A, w = decompose.four_blocks(s, y, det)
        rec = sum(w[k] * A[k] for k in A if not np.isnan(A[k]))
        assert abs(rec - decompose.auc(s, y)) < 1e-12


def test_blend_exact_and_general_kernel():
    for _ in range(200):
        y, det = _config()
        s = R.normal(size=len(y)) + y
        b = decompose.blend(s, y, det)
        assert abs((1 - b["rho"]) * b["A_att"] + b["rho"] * b["A_det"] - b["A_rep"]) < 1e-12
        psi = lambda a, c: 1 / (1 + np.exp(-(a - c)))  # noqa: E731
        A, w = decompose.four_blocks(s, y, det, psi=psi)
        full = decompose.pair_mean(s[y], s[~y], psi)
        rec = sum(w[k] * A[k] for k in A if not np.isnan(A[k]))
        assert abs(rec - full) < 1e-12


def test_precision_at_k_one_sided_bound():
    for _ in range(500):
        y, det = _config(120)
        s = R.normal(size=len(y)) + y + det * R.uniform(-1, 2)
        k = int(R.integers(1, 40))
        r = decompose.precision_at_k(s, y, det, k)
        diff = r["P_att"] - r["P_rep"]
        assert -1e-12 <= diff <= r["d_k"] / k + 1e-12


def test_auprc_not_a_function_of_att_and_det_auc():
    """Counterexample: equal counts, equal A_att, equal A_det, different AUPRC.
    Hence AUPRC admits no decomposition through (A_att, A_det, counts)."""
    from sklearn.metrics import average_precision_score as ap
    y = np.array([1, 1, 0, 0, 0, 0])
    det = np.array([0, 0, 0, 0, 1, 1], bool)
    d = np.array([10, 5, 1, 0, 11, 2])   # one determined negative above both positives, one below
    e = np.array([10, 5, 1, 0, 7, 6])    # both determined negatives between the positives
    bd, be = decompose.blend(d, y, det), decompose.blend(e, y, det)
    assert abs(bd["A_det"] - be["A_det"]) < 1e-12 and abs(bd["A_att"] - be["A_att"]) < 1e-12
    assert abs(ap(y, d) - ap(y, e)) > 1e-6

# ---------------------------------------------------------------- certificates
def test_published_score_certificate_sound_random_models():
    """No certified pair is ever reversed (pairs share positives and determined set)."""
    viol = 0
    for _ in range(400):
        y, det = _config(160)
        K = 5
        S = [R.normal(size=len(y)) * R.uniform(0.3, 2) + y * R.uniform(0, 2)
             + det * R.uniform(-2, 2) for _ in range(K)]
        bl = [decompose.blend(s, y, det) for s in S]
        rho = bl[0]["rho"]
        for i, j in itertools.combinations(range(K), 2):
            ok = certify.pair_certified(bl[i]["A_rep"], bl[j]["A_rep"], 1 - rho, 1 - rho)
            if ok and np.sign(bl[i]["A_att"] - bl[j]["A_att"]) != np.sign(bl[i]["A_rep"] - bl[j]["A_rep"]):
                viol += 1
            li, ui = certify.interval(bl[i]["A_rep"], 1 - rho)
            assert li - 1e-12 <= bl[i]["A_att"] <= ui + 1e-12
    assert viol == 0


def test_certificate_sharp_witness():
    """For every uncertified pair, block means in [0,1] exist that reverse it."""
    for _ in range(5000):
        rho = R.uniform(0.01, 0.9)
        mi, mj = R.uniform(0, 1, 2)
        if certify.pair_certified(mi, mj, 1 - rho, 1 - rho):
            continue
        li, ui = certify.interval(mi, 1 - rho)
        lj, uj = certify.interval(mj, 1 - rho)
        # choose honest values in reverse order, inside the intervals
        if mi >= mj:
            xi, xj = li, uj
        else:
            xi, xj = ui, lj
        di = (mi - (1 - rho) * xi) / rho
        dj = (mj - (1 - rho) * xj) / rho
        assert -1e-9 <= di <= 1 + 1e-9 and -1e-9 <= dj <= 1 + 1e-9
        assert (xi - xj) * (mi - mj) <= 1e-12


def test_interval_nonempty_at_the_boundary():
    """Regression (found on the FSN real-time board 2018/19, tau = 6): at a reported score of
    exactly 1 the lower end must not exceed the upper end through rounding, and the pair is
    certified iff |d_rep| > rho (common share, B = 1)."""
    viol = 0
    for _ in range(20000):
        w = R.uniform(0.01, 0.99)
        mi = 1.0 if R.uniform() < 0.5 else R.uniform(0, 1)
        mj = R.uniform(1 - w, 1)            # upper end clipped at 1
        lo, hi = certify.interval(mi, w)
        viol += int(lo > hi)
        viol += int(certify.pair_certified(mi, mj, w, w) != (abs(mi - mj) - (1 - w) > 1e-12))
    lo, hi = certify.interval(1.0, 0.338882)
    assert lo <= hi and not certify.pair_certified(0.995125, 1.0, 0.338882, 0.338882)
    assert viol == 0


def test_possible_winners_contains_honest_leader():
    for _ in range(300):
        y, det = _config(160)
        S = [R.normal(size=len(y)) + y * R.uniform(0, 2) + det * R.uniform(-2, 2)
             for _ in range(6)]
        bl = {f"m{k}": decompose.blend(s, y, det) for k, s in enumerate(S)}
        rho = bl["m0"]["rho"]
        pw = certify.possible_winners({k: v["A_rep"] for k, v in bl.items()}, 1 - rho)
        leader = max(bl, key=lambda k: bl[k]["A_att"])
        assert leader in pw


def test_topk_certificate_sound():
    for _ in range(300):
        y, det = _config(160)
        S = [R.normal(size=len(y)) + y * R.uniform(0, 3) + det * R.uniform(-2, 2)
             for _ in range(7)]
        bl = {f"m{k}": decompose.blend(s, y, det) for k, s in enumerate(S)}
        rho = bl["m0"]["rho"]
        rep = {k: v["A_rep"] for k, v in bl.items()}
        for k in (1, 2, 3):
            if certify.topk_certified(rep, 1 - rho, k):
                top_rep = set(sorted(rep, key=lambda n: -rep[n])[:k])
                top_att = set(sorted(bl, key=lambda n: -bl[n]["A_att"])[:k])
                assert top_rep == top_att


def test_heterogeneous_rho_interval_sound():
    for _ in range(2000):
        wi, wj = R.uniform(0.2, 1, 2)
        ai, aj, di, dj = R.uniform(0, 1, 4)
        mi = wi * ai + (1 - wi) * di
        mj = wj * aj + (1 - wj) * dj
        if certify.pair_certified(mi, mj, wi, wj):
            assert np.sign(ai - aj) == np.sign(mi - mj)


# ---------------------------------------------------------------- scoring
def _random_items(n=2000, K=5):
    P = R.dirichlet(np.ones(K) * R.uniform(0.2, 3), size=n)
    I = np.zeros((n, K), bool)
    nimp = R.integers(0, 3, n)
    for i in range(n):
        I[i, :nimp[i]] = True
    y = np.array([R.integers(nimp[i], K) for i in range(n)])
    O = np.eye(K)[y]
    return P, O, I


def test_item_brier_identity_and_bound():
    P, O, I = _random_items()
    lhs, rhs = scoring.brier_identity(P, O, I)
    assert np.max(np.abs(lhs - rhs)) < 1e-12
    r = scoring.support_scores(P, O, I)
    m = r["mass_imp"]
    d = r["bs_rep"] - r["bs_sup"]
    assert np.all(np.abs(d) <= m * (2 + m) + 1e-12)
    assert (d < 0).any()  # the difference can be negative


def test_support_brier_proper_on_support():
    """Expected BS_sup under an outcome law on F is minimised at q = law, any impossible mass."""
    K = 5
    for _ in range(200):
        nimp = int(R.integers(1, 3))
        F = np.arange(nimp, K)
        law = R.dirichlet(np.ones(len(F)))

        def exp_bs(qF):
            return sum(law[a] * np.sum((qF - np.eye(len(F))[a]) ** 2) for a in range(len(F)))
        best = exp_bs(law)
        for _ in range(50):
            alt = R.dirichlet(np.ones(len(F)))
            assert exp_bs(alt) >= best - 1e-12


def test_skill_gap_decomposition_exact():
    P, O, I = _random_items()
    r = scoring.support_scores(P, O, I)
    d = scoring.skill_gap_decomposition(r["bs_rep"], r["bs_sup"], r["k"])
    assert abs(d["residual"]) < 1e-12
    assert d["deflation"] >= 0
    # uniform references have the closed forms used in the paper
    k = r["k"]
    U = (~I) / k[:, None]
    bs_uf = np.where(~I, (U - O) ** 2, 0).sum(1)
    assert np.allclose(bs_uf, 1 - 1 / k)
    assert np.allclose(((np.full_like(P, 0.2) - O) ** 2).sum(1), 0.8)


# ---------------------------------------------------------------- third revision: T6-T9
def test_T6_minimax_midpoint_and_endpoints_realised():
    for _ in range(300):
        m_rep, w = R.uniform(0.3, 0.95), R.uniform(0.2, 0.99)
        lo, hi = certify.interval(m_rep, w)
        mid, half = certify.minimax_estimate(m_rep, w)
        assert abs(mid - (lo + hi) / 2) < 1e-12 and abs(half - (hi - lo) / 2) < 1e-12
        # both endpoints are realised by a determined-block value in [0, 1]
        for att in (lo, hi):
            other = (m_rep - w * att) / (1 - w)
            assert -1e-9 <= other <= 1 + 1e-9


def test_T7_ladder_sound_and_sharp():
    for _ in range(400):
        y, det = _config(300)
        if y.sum() == 0 or (det & ~y).sum() == 0 or ((~y) & ~det).sum() == 0:
            continue
        s = R.beta(R.uniform(0.3, 3), R.uniform(0.3, 3), size=len(y))
        t = R.uniform(0.01, 0.5)
        b = decompose.blend(s, y, det)
        z = np.mean(s[det & ~y] < t)
        q = np.mean(s[y] < t)
        lo_d, hi_d = certify.ladder_det_interval(z, q)
        assert lo_d - 1e-12 <= b["A_det"] <= hi_d + 1e-12
        lo, hi = certify.ladder_att_interval(b["A_rep"], b["rho"], lo_d, hi_d)
        assert lo - 1e-12 <= b["A_att"] <= hi + 1e-12
        # sharpness witness: rearrange determined negatives within their side of t
        sp = s[y]
        sd = s[det & ~y]
        below, above = sd < t, sd >= t
        w_lo = sd.copy()   # minimise A_det: below-t det just under t, above-t det above all positives
        w_lo[below] = t - 1e-9
        w_lo[above] = 2.0
        w_hi = sd.copy()   # maximise A_det: below-t det at -1, above-t det just at t
        w_hi[below] = -1.0
        w_hi[above] = t
        # both witnesses keep z and q unchanged and attain the endpoints exactly
        assert np.mean(w_lo < t) == z and np.mean(w_hi < t) == z
        assert abs(decompose.pair_mean(sp, w_lo) - lo_d) < 1e-12
        assert abs(decompose.pair_mean(sp, w_hi) - hi_d) < 1e-12


def test_T8_reference_gap_identity_bound_and_uniform_case():
    for _ in range(200):
        n, K = 300, 5
        P = R.dirichlet(np.ones(K) * 0.7, size=n)
        Cr = R.dirichlet(np.ones(K) * 2, size=n)
        y = R.integers(0, K, n)
        I = R.random((n, K)) < 0.35
        I[np.arange(n), y] = False
        O = np.eye(K)[y]
        f = scoring.support_scores(P, O, I)
        r = scoring.support_scores(Cr, O, I)
        g = scoring.reference_gap(f["bs_rep"], f["bs_sup"], r["bs_rep"], r["bs_sup"], r["mass_imp"])
        assert abs(g["residual"]) < 1e-12
        assert abs(g["deflation"]) <= g["defl_bound"] + 1e-12
        # a reference with no impossible mass has zero deflation
        Z = np.where(I, 0, Cr)
        Z = Z / Z.sum(1, keepdims=True)
        rz = scoring.support_scores(Z, O, I)
        gz = scoring.reference_gap(f["bs_rep"], f["bs_sup"], rz["bs_rep"], rz["bs_sup"], rz["mass_imp"])
        assert abs(gz["deflation"]) < 1e-12
        # uniform reference reproduces the uniform-K / uniform-F decomposition
        U = np.full((n, K), 1 / K)
        ru = scoring.support_scores(U, O, I)
        gu = scoring.reference_gap(f["bs_rep"], f["bs_sup"], ru["bs_rep"], ru["bs_sup"], ru["mass_imp"])
        d = scoring.skill_gap_decomposition(f["bs_rep"], f["bs_sup"], f["k"], K)
        assert abs(gu["gap"] - d["gap"]) < 1e-12 and abs(gu["deflation"] - d["deflation"]) < 1e-12


def test_T9_reversal_characterisation():
    hits = 0
    for _ in range(2000):
        y, det = _config(120)
        if y.sum() == 0 or (det & ~y).sum() == 0 or ((~y) & ~det).sum() == 0:
            continue
        si = R.normal(size=len(y)) + R.uniform(0, 1) * y + R.uniform(-1, 1) * det
        sj = R.normal(size=len(y)) + R.uniform(0, 1) * y + R.uniform(-1, 1) * det
        bi, bj = decompose.blend(si, y, det), decompose.blend(sj, y, det)
        dr, da, dd = bi["A_rep"] - bj["A_rep"], bi["A_att"] - bj["A_att"], bi["A_det"] - bj["A_det"]
        if dr == 0 or da == 0:
            continue
        rev = np.sign(dr) != np.sign(da)
        assert rev == certify.reverses(dr, dd, bi["rho"])
        if rev:
            hits += 1
            assert abs(dr) < bi["rho"] * abs(dd) + 1e-12
    assert hits > 20


def test_holm_and_bh_against_hand_cases():
    from fsn_multiplicity import bh, holm
    p = np.array([0.001, 0.04, 0.03, 0.2, 0.012])
    # Holm, m=5: 0.001<=0.01 yes; 0.012<=0.0125 yes; 0.03<=0.0167 no -> stop
    assert holm(p).tolist() == [True, False, False, False, True]
    # BH: sorted .001 .012 .03 .04 .2 vs .01 .02 .03 .04 .05 -> largest k with p<=thr is 4
    assert bh(p).tolist() == [True, True, True, False, True]
    for _ in range(200):
        q = R.random(30) ** 3
        h, b = holm(q), bh(q)
        assert (h <= b).all()          # Holm is never more liberal than BH
        assert (q[h] <= 0.05).all()


# ================================================================ L2, T1-T4, P5
def _all_auc_configs(P, n_att, n_det):
    """Every (half-win count over attainable pairs, over determined pairs) realisable by
    some score vector with ties: enumerate integer scores 0..L for every unit."""
    L = 2 * (P + n_att + n_det)
    seen = set()
    pos_scores = list(itertools.product(range(0, L, 2), repeat=P))
    # negatives may also take odd values (strictly between positives) or even (tie)
    neg_vals = range(-1, L + 1)
    for ps in pos_scores:
        ps = sorted(ps)
        per_neg = {v: sum(2 if p > v else (1 if p == v else 0) for p in ps) for v in neg_vals}
        wins = sorted(set(per_neg.values()))
        att = {sum(c) for c in itertools.combinations_with_replacement(wins, n_att)}
        det = {sum(c) for c in itertools.combinations_with_replacement(wins, n_det)}
        seen |= {(x, y) for x in att for y in det}
    return seen


def test_L2_lattice_segment_exact_with_ties():
    for P, n_att, n_det in [(1, 1, 1), (2, 1, 1), (2, 2, 1), (1, 2, 2), (2, 2, 2), (3, 1, 2)]:
        S = _all_auc_configs(P, n_att, n_det)
        for k in {x + y for x, y in S}:
            got = sorted(x for x, y in S if x + y == k)
            lo, hi = certify.auc_lattice_segment(k, P, n_att, n_det)
            assert got == list(range(lo, hi + 1)), (P, n_att, n_det, k)
            # and the real-valued interval has exactly these endpoints
            rho = n_det / (n_att + n_det)
            ilo, ihi = certify.interval(k / (2 * P * (n_att + n_det)), 1 - rho)
            assert abs(ilo - lo / (2 * P * n_att)) < 1e-12
            assert abs(ihi - hi / (2 * P * n_att)) < 1e-12


def _brute_weak_orders(L, U, grid):
    names = list(L)
    pts = {n: [g for g in grid if L[n] - 1e-12 <= g <= U[n] + 1e-12] for n in names}
    orders = set()
    for combo in itertools.product(*[pts[n] for n in names]):
        h = dict(zip(names, combo))
        for perm in itertools.permutations(names):
            if all(h[perm[t]] >= h[perm[t + 1]] for t in range(len(perm) - 1)):
                orders.add(perm)
    return orders


def test_T1_linear_extensions_rank_ranges_and_count_vs_brute_force():
    grid = [g / 8 for g in range(9)]
    for _ in range(60):
        K = int(R.integers(2, 5))
        L, U, scores = {}, {}, {}
        for k in range(K):
            lo = int(R.integers(0, 9))
            hi = int(R.integers(lo, 9))
            L[f"m{k}"], U[f"m{k}"] = lo / 8, hi / 8
        brute = _brute_weak_orders(L, U, grid)
        names = list(L)
        greedy = {p for p in itertools.permutations(names) if certify.order_realisable(L, U, p)}
        assert brute == greedy
        # rank ranges: best/worst positions over realisable orders
        for n in names:
            pos = [p.index(n) + 1 for p in brute]
            best = 1 + sum(L[j] > U[n] for j in names if j != n)
            worst = K - sum(U[j] < L[n] for j in names if j != n)
            assert (min(pos), max(pos)) == (best, worst)
            assert set(pos) == set(range(best, worst + 1))


def test_T1_count_and_uniqueness_on_published_scores():
    for _ in range(200):
        K = int(R.integers(2, 7))
        rho = R.uniform(0.01, 0.5)
        sc = {f"m{k}": R.uniform(0.5, 1.0) for k in range(K)}
        names, L, U = certify._bounds(sc, 1 - rho)
        n = sum(certify.order_realisable(L, U, p) for p in itertools.permutations(names))
        assert n == certify.count_identified_rankings(sc, 1 - rho)
        all_cert = all(p["certified"] for p in certify.certified_pairs(sc, 1 - rho))
        assert (n == 1) == all_cert


def test_T2_common_share_never_identifies_a_reversal():
    for _ in range(5000):
        rho = R.uniform(0, 0.95)
        mi, mj = sorted(R.uniform(0, 1, 2))[::-1]
        li, ui = certify.interval(mi, 1 - rho)
        lj, uj = certify.interval(mj, 1 - rho)
        assert not (lj > ui)                       # j never certified above i
        # a reversal is possible (some consistent h_j > h_i) iff |Delta| <= rho
        possible = uj > li
        assert possible == (mi - mj < rho) or abs(mi - mj - rho) < 1e-9


def test_T2_no_shares_ever_identify_a_reversal_but_disclosure_can():
    # Every L0 interval contains its own reported score, so
    # M_i > M_j implies U_i >= M_i > M_j >= L_j for ANY shares w_i, w_j.
    for _ in range(20000):
        mi, mj = sorted(R.uniform(0, 1, 2))[::-1]
        wi, wj = R.uniform(0.01, 1, 2)
        li, ui = certify.interval(mi, wi)
        lj, uj = certify.interval(mj, wj)
        assert li <= mi <= ui and lj <= mj <= uj
        assert not (ui < lj)
    # with disclosure of A_det (level L1/L2) a reversal can be identified
    rho = 0.6
    Ii = certify.ladder_att_interval(0.80, rho, 0.95, 1.0)    # i flattered by its determined block
    Ij = certify.ladder_att_interval(0.75, rho, 0.60, 0.65)
    assert Ii[0] <= Ii[1] and Ij[0] <= Ij[1]                  # both non-empty (consistent)
    assert Ii[1] < Ij[0]                                       # reversal identified


def test_T3_quantisation_is_minimax_among_K_valued_disclosures():
    step = 0.1
    vals = np.round(np.arange(0, 1 + 1e-9, step), 10)
    n = len(vals)
    for K in range(1, 8):
        target = certify.quantised_disclosure_width(n, K, step)
        # quantiser into K consecutive blocks attains the bound
        blocks = np.array_split(vals, K)
        assert abs(max(b[-1] - b[0] for b in blocks if len(b)) - target) < 1e-9
        # no random K-labelling does better (pigeonhole)
        for _ in range(300):
            lab = R.integers(0, K, n)
            w = max((vals[lab == c].max() - vals[lab == c].min()) for c in range(K) if (lab == c).any())
            assert w >= target - 1e-9


def test_T3_levels_needed_is_sufficient():
    for _ in range(2000):
        rho = R.uniform(0.05, 0.8)
        hi_, hj = R.uniform(0, 1, 2)
        gap = abs(hi_ - hj)
        if gap < 1e-3:
            continue
        K = certify.levels_needed(rho, gap)
        di, dj = R.uniform(0, 1, 2)
        mi = (1 - rho) * hi_ + rho * di
        mj = (1 - rho) * hj + rho * dj
        # quantised disclosure: A_det known to within a block of width 1/K containing it
        def block(d):
            k = min(int(d * K), K - 1)
            return k / K, (k + 1) / K
        Ii = certify.ladder_att_interval(mi, rho, *block(di))
        Ij = certify.ladder_att_interval(mj, rho, *block(dj))
        assert Ii[0] > Ij[1] or Ij[0] > Ii[1]
        assert (Ii[0] > Ij[1]) == (hi_ > hj)


def test_T4_robust_interval_sound_and_sharp():
    viol = 0
    for _ in range(400):
        n = 300
        y = R.random(n) < 0.3
        det_true = (~y) & (R.random(n) < 0.35)
        # flagged set: miss some determined negatives, add some false flags among negatives
        miss = det_true & (R.random(n) < R.uniform(0, 0.4))
        false_flag = (~y) & (~det_true) & (R.random(n) < R.uniform(0, 0.2))
        flagged = (det_true & ~miss) | false_flag
        s = R.normal(size=n) + y
        b = decompose.blend(s, y, det_true)
        N = int((~y).sum())
        r = int(miss.sum())
        w_low = 1 - (flagged.sum() - 0 + r) / N        # false flags may be absent in the worst case
        lo, hi = certify.robust_interval(b["A_rep"], w_low)
        viol += not (lo - 1e-12 <= b["A_att"] <= hi + 1e-12)
    assert viol == 0
    # sharpness: the true share can equal the worst case (no false flags, r misses), and the
    # L2 endpoints are attained at that share
    lo, hi = certify.auc_lattice_segment(30, 2, 5, 5)
    assert lo == 10 and hi == 20


def test_P5_population_test_size_at_the_boundary():
    # Delta_pop exactly rho*B (not identified): false certification rate <= alpha (+ MC error)
    rho, B, alpha, n, reps = 0.2, 1.0, 0.05, 400, 4000
    d_pop = rho * B
    rej = 0
    for _ in range(reps):
        x = R.normal(d_pop, 1.0, n)
        p = certify.population_test(x.mean(), x.std(ddof=1) / np.sqrt(n), rho, B)
        rej += p <= alpha
    assert rej / reps <= alpha / 2 + 3 * np.sqrt(alpha / 2 * (1 - alpha / 2) / reps)


# ------------------------------------------- Theorem 4.4: dependent determined blocks
def _lp_max_diff(lo, hi, C, i, j):
    """max (R_i - R_j) over the difference-constraint polytope, by linear programming."""
    from scipy.optimize import linprog
    n = len(lo)
    A, b = [], []
    for a in range(n):
        for c in range(n):
            if a != c and np.isfinite(C[a, c]):
                row = np.zeros(n)
                row[a], row[c] = 1, -1
                A.append(row)
                b.append(C[a, c])
    obj = np.zeros(n)
    obj[i], obj[j] = -1, 1
    res = linprog(obj, A_ub=np.array(A) if A else None, b_ub=np.array(b) if b else None,
                  bounds=list(zip(lo, hi)), method="highs")
    return None if res.status == 2 else -res.fun


def _lp_feasible(lo, hi, C):
    from scipy.optimize import linprog
    n = len(lo)
    A, b = [], []
    for a in range(n):
        for c in range(n):
            if a != c and np.isfinite(C[a, c]):
                row = np.zeros(n)
                row[a], row[c] = 1, -1
                A.append(row)
                b.append(C[a, c])
    res = linprog(np.zeros(n), A_ub=np.array(A) if A else None, b_ub=np.array(b) if b else None,
                  bounds=list(zip(lo, hi)), method="highs")
    return res.status == 0


def _random_side_info(n, density=0.5):
    lo = R.uniform(0, 0.3, n)
    hi = lo + R.uniform(0.2, 0.7, n)
    C = np.full((n, n), np.inf)
    for a in range(n):
        for c in range(n):
            if a != c and R.random() < density:
                C[a, c] = R.uniform(0.0, 0.4)
    return lo, hi, C


def test_T44_shortest_paths_equal_lp():
    checked = 0
    for _ in range(150):
        n = int(R.integers(2, 6))
        lo, hi, C = _random_side_info(n)
        if not _lp_feasible(lo, hi, C):
            try:
                certify.diff_constraint_max(lo, hi, C)
                raise AssertionError("negative cycle missed")
            except ValueError:
                continue
        D = certify.diff_constraint_max(lo, hi, C)
        for i in range(n):
            for j in range(n):
                if i != j:
                    assert abs(D[i, j] - _lp_max_diff(lo, hi, C, i, j)) < 1e-7
                    checked += 1
    assert checked > 200


def test_T44_box_reduces_to_theorem_4_1():
    # with A3 (box only) the dependent machinery returns the interval-order results
    for _ in range(100):
        n = int(R.integers(2, 6))
        M = R.uniform(0.4, 0.9, n)
        w = R.uniform(0.5, 0.95)
        lo, hi = np.zeros(n), np.ones(n)
        D = certify.diff_constraint_max(lo, hi, None)
        names = {k: M[k] for k in range(n)}
        _, L, U = certify._bounds(names, w)
        for i in range(n):
            for j in range(n):
                if i != j:
                    dep = certify.dependent_pair_certified(M[i], M[j], w, D[i, j], D[j, i]) == 1
                    assert dep == (L[i] > U[j])
        for order in itertools.permutations(range(n)):
            assert certify.dependent_order_identified(M, w, lo, hi, None, list(order)) == \
                certify.order_realisable(L, U, list(order))
        assert sorted(certify.dependent_possible_winners(M, w, lo, hi)) == \
            sorted(certify.possible_winners(names, w))


def test_T44_orders_and_winners_match_brute_force_lp():
    for _ in range(60):
        n = 4
        lo, hi, C = _random_side_info(n, density=0.4)
        if not _lp_feasible(lo, hi, C):
            continue
        M = R.uniform(0.4, 0.9, n)
        w = R.uniform(0.4, 0.9)
        for order in itertools.permutations(range(n)):
            C2 = C.copy()
            for a, b in zip(order[:-1], order[1:]):
                C2[a, b] = min(C2[a, b], (M[a] - M[b]) / (1 - w))
            assert certify.dependent_order_identified(M, w, lo, hi, C, list(order)) == \
                _lp_feasible(lo, hi, C2)
        winners = certify.dependent_possible_winners(M, w, lo, hi, C)
        for i in range(n):
            C2 = C.copy()
            for j in range(n):
                if j != i:
                    C2[i, j] = min(C2[i, j], (M[i] - M[j]) / (1 - w))
            assert (i in winners) == _lp_feasible(lo, hi, C2)


def test_T44_pairwise_certificates_are_not_sufficient():
    # four models, rho = 1 - w = 0.5, box [0, 1], |R1 - R4| <= 0.1 and |R2 - R3| <= 0.1
    w = 0.5
    M = np.array([0.60, 0.54, 0.66, 0.60])
    lo, hi = np.zeros(4), np.ones(4)
    C = np.full((4, 4), np.inf)
    for a, b in ((0, 3), (1, 2)):
        C[a, b] = C[b, a] = 0.1
    D = certify.diff_constraint_max(lo, hi, C)
    cert = {(i, j): certify.dependent_pair_certified(M[i], M[j], w, D[i, j], D[j, i])
            for i, j in itertools.combinations(range(4), 2)}
    # the only identified pair: model 3 (index 2) above model 2 (index 1)
    assert [k for k, v in cert.items() if v != 0] == [(1, 2)] and cert[(1, 2)] == -1
    order = [3, 2, 1, 0]  # 4 > 3 > 2 > 1: a linear extension of the identified pairwise order
    for a, b in itertools.combinations(order, 2):  # every pair in it is individually possible
        assert certify.dependent_order_identified(M, w, lo, hi, C, [a, b])
    assert not certify.dependent_order_identified(M, w, lo, hi, C, order)
    C2 = C.copy()
    for a, b in zip(order[:-1], order[1:]):
        C2[a, b] = min(C2[a, b], (M[a] - M[b]) / (1 - w))
    assert not _lp_feasible(lo, hi, C2)


def test_T44_product_certificates_stay_valid_under_dependence():
    # any honest vector generated by dependent block scores lies in the A3 intervals
    for _ in range(300):
        n = int(R.integers(2, 7))
        w = R.uniform(0.3, 0.95)
        base = R.uniform(0, 1)
        Rdet = np.clip(base + R.normal(0, 0.05, n), 0, 1)  # strongly dependent block scores
        H = R.uniform(0, 1, n)
        M = w * H + (1 - w) * Rdet
        lo, hi = certify.interval(M, w)
        assert np.all(lo - 1e-12 <= H) and np.all(H <= hi + 1e-12)


# ------------------------------------------------ rank metrics in link prediction (E37)
def _rank_configs(n_f, n_i):
    """All (reported rank, honest rank) pairs per query, ignoring ties."""
    out = []
    for f, i in zip(n_f, n_i):
        opts = []
        for r in range(1, 2 + f + i):
            for j in range(max(0, r - 1 - f), min(i, r - 1) + 1):  # impossible ones above truth
                opts.append((r, r - j))
        out.append(sorted(set(opts)))
    return out


def test_hits_interval_matches_brute_force():
    for _ in range(150):
        Q = int(R.integers(1, 4))
        n_f = R.integers(0, 4, Q)
        n_i = R.integers(0, 3, Q)
        k = int(R.integers(1, 4))
        best = {}
        for combo in itertools.product(*_rank_configs(n_f, n_i)):
            rep = sum(r <= k for r, _ in combo)
            hon = sum(h <= k for _, h in combo)
            lo, hi = best.get(rep, (Q + 1, -1))
            best[rep] = (min(lo, hon), max(hi, hon))
        for hits in range(Q + 1):
            got = certify.hits_interval(n_f, n_i, hits, k)
            if hits not in best:
                assert got is None
            else:
                assert got == best[hits], (n_f, n_i, k, hits, got, best[hits])


def test_mrr_witness_is_a_valid_configuration():
    for _ in range(200):
        Q = int(R.integers(1, 40))
        n_f = R.integers(0, 3000, Q)
        n_i = np.where(R.uniform(size=Q) < 0.8, R.integers(1, 3000, Q), 0)
        target = R.uniform(0, 1)
        wit = certify.mrr_witness(n_f, n_i, target)
        floor = (np.where(n_i >= 1, 1.0 / (1 + n_i), 1.0 / (1 + n_f))).mean()
        if target < floor - 1e-12:
            assert wit is None
            continue
        r, h, rep, hon = wit
        assert np.all(r >= 1) and np.all(r <= 1 + n_f + n_i)
        assert np.all(h >= np.maximum(1, r - n_i)) and np.all(h <= np.minimum(r, 1 + n_f))
        # reported MRR never overshoots, and the shortfall is smaller than any query's next step
        assert rep <= target + 1e-12
        left = Q * (target - rep)
        steps = [1.0 / (x - 1) - 1.0 / x for x in r if x > 1]
        assert left < min(steps) + 1e-9 if steps else left < 1e-9
        assert hon >= (n_i >= 1).mean() - 1e-12  # every query with an impossible candidate is first
        assert hon >= rep - 1e-12
