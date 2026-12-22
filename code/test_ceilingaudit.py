"""Tests for ceilingaudit. Run: python -m pytest test_ceilingaudit.py -q"""
import numpy as np
import pytest

from ceilingaudit import auc, forced_mask, audit


def _auc_bruteforce(y, s):
    y, s = np.asarray(y), np.asarray(s, dtype=float)
    p, n = s[y == 1], s[y == 0]
    d = p[:, None] - n[None, :]
    return ((d > 0).sum() + 0.5 * (d == 0).sum()) / (p.size * n.size)


def test_auc_matches_bruteforce_including_ties():
    rng = np.random.default_rng(0)
    for _ in range(200):
        P, N = rng.integers(2, 30), rng.integers(2, 30)
        s = np.round(rng.normal(size=P + N), 1)       # forces ties
        y = np.r_[np.ones(P), np.zeros(N)].astype(int)
        assert abs(auc(y, s) - _auc_bruteforce(y, s)) < 1e-12


def test_auc_empty_class_is_nan():
    assert np.isnan(auc(np.ones(5, int), np.arange(5.0)))
    assert np.isnan(auc(np.zeros(5, int), np.arange(5.0)))


def test_forced_mask_boundary_is_inclusive():
    g = 1.25
    assert forced_mask([0.8], g)[0]            # exactly at 1/g is unreachable
    assert not forced_mask([0.79999], g)[0]


def test_identity_eq1_exact_random():
    """A_rep == (1-rho) A_att + rho A_forced, exactly."""
    rng = np.random.default_rng(1)
    worst = 0.0
    for _ in range(300):
        P, q, m = rng.integers(2, 40), rng.integers(2, 50), rng.integers(1, 60)
        cur = np.r_[rng.uniform(0.1, 0.7, P + q), rng.uniform(0.85, 1.0, m)]
        y = np.r_[np.ones(P), np.zeros(q + m)].astype(int)
        s = rng.normal(size=cur.size)
        r = audit(cur, y, score=s, growth=1.25)
        worst = max(worst, abs(r.A_reported - ((1 - r.rho) * r.A_att
                                               + r.rho * r.A_forced)))
    assert worst < 1e-12, worst


def test_identity_eq2_bias_matches_prediction():
    rng = np.random.default_rng(2)
    for _ in range(200):
        P, q, m = rng.integers(2, 30), rng.integers(2, 40), rng.integers(1, 40)
        cur = np.r_[rng.uniform(0.1, 0.7, P + q), rng.uniform(0.85, 1.0, m)]
        y = np.r_[np.ones(P), np.zeros(q + m)].astype(int)
        r = audit(cur, y, score=rng.normal(size=cur.size), growth=1.25)
        assert abs(r.bias - r.bias_predicted) < 1e-12


def test_identity_eq3_perfect_separation():
    """With A_forced == 1, (1 - A_rep) == (1 - rho)(1 - A_att)."""
    rng = np.random.default_rng(3)
    P, q, m = 25, 40, 55
    cur = np.r_[rng.uniform(0.1, 0.7, P + q), rng.uniform(0.85, 1.0, m)]
    y = np.r_[np.ones(P), np.zeros(q + m)].astype(int)
    s = -cur                                   # ranks every forced row last
    r = audit(cur, y, score=s, growth=1.25)
    assert abs(r.A_forced - 1.0) < 1e-12
    assert abs((1 - r.A_reported) - (1 - r.rho) * (1 - r.A_att)) < 1e-12


def test_identity_eq4_stratified_exact():
    rng = np.random.default_rng(4)
    worst = 0.0
    for _ in range(100):
        cur, y, s, g = [], [], [], []
        for t in range(rng.integers(3, 9)):
            P, q, m = rng.integers(2, 15), rng.integers(2, 25), rng.integers(0, 30)
            cur.append(np.r_[rng.uniform(0.1, 0.7, P + q), rng.uniform(0.85, 1.0, m)])
            y.append(np.r_[np.ones(P), np.zeros(q + m)])
            s.append(rng.normal(size=P + q + m))
            g.append(np.full(P + q + m, t))
        r = audit(np.concatenate(cur), np.concatenate(y).astype(int),
                  score=np.concatenate(s), group=np.concatenate(g), growth=1.25)
        worst = max(worst, abs(r.strat_reported - r.strat_predicted))
    assert worst < 1e-12, worst


def test_rho_is_share_of_negatives_not_rows():
    cur = np.r_[np.full(10, 0.3), np.full(10, 0.3), np.full(30, 0.9)]
    y = np.r_[np.ones(10), np.zeros(40)].astype(int)
    r = audit(cur, y, growth=1.25)
    assert r.m == 30 and r.q == 10
    assert abs(r.rho - 30 / 40) < 1e-12          # not 30/50
    assert abs(r.m / r.n - 0.6) < 1e-12


def test_bias_is_signed():
    """A scorer and its reverse take equal and opposite bias."""
    rng = np.random.default_rng(5)
    cur = np.r_[rng.uniform(0.1, 0.7, 60), rng.uniform(0.85, 1.0, 40)]
    y = np.r_[np.ones(20), np.zeros(80)].astype(int)
    up = audit(cur, y, score=cur, growth=1.25)
    dn = audit(cur, y, score=-cur, growth=1.25)
    assert up.bias < 0 < dn.bias
    assert abs(up.bias + dn.bias) < 1e-12


def test_no_forced_rows_means_no_bias():
    rng = np.random.default_rng(6)
    cur = rng.uniform(0.05, 0.5, 100)            # all below 1/1.25
    y = (rng.random(100) < 0.3).astype(int)
    r = audit(cur, y, score=rng.normal(size=100), growth=1.25)
    assert r.m == 0 and r.rho == 0.0
    assert abs(r.bias) < 1e-12
    assert abs(r.corrected - r.A_reported) < 1e-12


def test_warns_on_positive_above_ceiling():
    cur = np.array([0.9, 0.2, 0.2])
    y = np.array([1, 1, 0])
    with pytest.warns(RuntimeWarning, match="above the ceiling"):
        audit(cur, y, growth=1.25)


def test_rejects_bad_input():
    with pytest.raises(ValueError):
        audit([0.1, 0.2], [0, 1, 0], growth=1.25)
    with pytest.raises(ValueError):
        audit([0.1, 0.2], [0, 2], growth=1.25)
    with pytest.raises(ValueError):
        audit([0.1, 0.2], [0, 1], growth=1.0)


def test_upper_bound_other_than_one():
    """A quantity capped at 100 rather than 1."""
    cur = np.array([80.0, 30.0, 30.0, 90.0])
    y = np.array([0, 1, 0, 0])
    r = audit(cur, y, growth=1.25, upper=100.0)
    assert abs(r.ceiling - 80.0) < 1e-12
    assert r.m == 2
