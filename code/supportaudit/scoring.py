"""Achievable-support scores and the skill-reference decomposition.

Notation for one categorical item: forecast p over K categories, observed one-hot o,
feasible set F (the observed category is always in F), k = |F|, impossible mass
m = sum_{c not in F} p_c, s = 1 - m, q = p_F / s (uniform on F if s = 0).

Brier facts used in the paper:
  * BS(uniform over K) = 1 - 1/K; BS(uniform over F, scored on F) = 1 - 1/k.
  * Item identity (s > 0):  BS_rep - BS_sup = sum_{imp} p_c^2 - m [ (1+s)||q||^2 - 2 q_y ],
    hence |BS_rep - BS_sup| <= m (2 + m). The difference can be negative.
  * Properness: if the outcome law is supported on F, the expected BS_sup is minimised
    exactly when q equals the outcome law on F (Brier on F is strictly proper), for any
    amount of impossible mass. BS_sup therefore measures conditional skill only; the
    support error must be reported separately (it is the impossible mass m).
"""
import numpy as np


def support_scores(P, O, I):
    """Per-item reported Brier, achievable-support Brier, log score, RPS, impossible mass."""
    P = np.asarray(P, float)
    O = np.asarray(O, float)
    I = np.asarray(I).astype(bool)
    feas = ~I
    k = feas.sum(1)
    pf = np.where(feas, P, 0.0)
    s = pf.sum(1)
    q = np.where(s[:, None] > 0, pf / np.where(s > 0, s, 1.0)[:, None], feas / k[:, None])
    bs_rep = ((P - O) ** 2).sum(1)
    bs_sup = np.where(feas, (q - O) ** 2, 0.0).sum(1)
    y = O.argmax(1)
    eps = 1e-12
    log_rep = -np.log(np.clip(P[np.arange(len(P)), y], eps, 1))
    log_sup = -np.log(np.clip(q[np.arange(len(P)), y], eps, 1))
    return dict(bs_rep=bs_rep, bs_sup=bs_sup, log_rep=log_rep, log_sup=log_sup,
                mass_imp=1 - s, k=k, q=q, s=s, y=y)


def brier_identity(P, O, I):
    """Return (lhs, rhs) of the item identity BS_rep - BS_sup = sum_imp p^2 - m[(1+s)|q|^2 - 2 q_y]."""
    r = support_scores(P, O, I)
    P = np.asarray(P, float)
    I = np.asarray(I).astype(bool)
    m, s, q, y = r["mass_imp"], r["s"], r["q"], r["y"]
    rhs = (np.where(I, P, 0) ** 2).sum(1) - m * ((1 + s) * (q ** 2).sum(1) - 2 * q[np.arange(len(q)), y])
    ok = s > 0
    return (r["bs_rep"] - r["bs_sup"])[ok], rhs[ok]


def skill_gap_decomposition(bs_rep, bs_sup, k, K=5):
    """Exact decomposition of the skill gap between a uniform-over-K reference and a
    uniform-over-feasible reference.

    S_hub = 1 - mean(BS_rep) / R_K,  R_K = 1 - 1/K
    S_sup = 1 - mean(BS_sup) / R_F,  R_F = 1 - mean(1/k)
    S_hub - S_sup = mean(BS_sup) (1/R_F - 1/R_K)  -  mean(BS_rep - BS_sup) / R_K
                    \\_____ reference deflation ____/   \\__ support error ____/
    The first term is >= 0 because k <= K, and grows as support shrinks.
    """
    bs_rep, bs_sup, k = map(lambda x: np.asarray(x, float), (bs_rep, bs_sup, k))
    RK = 1 - 1 / K
    RF = 1 - np.mean(1 / k)
    s_hub = 1 - bs_rep.mean() / RK
    s_sup = 1 - bs_sup.mean() / RF
    deflation = bs_sup.mean() * (1 / RF - 1 / RK)
    support_err = -(bs_rep - bs_sup).mean() / RK
    return dict(S_hub=s_hub, S_sup=s_sup, gap=s_hub - s_sup, deflation=deflation,
                support_error=support_err, R_F=RF, R_K=RK,
                residual=(s_hub - s_sup) - (deflation + support_err))


def reference_gap(f_rep, f_sup, r_rep, r_sup, m_r, m_f=None):
    """Theorem T8: skill gap for an ARBITRARY reference forecast r.

    S_rep = 1 - mean f_rep / mean r_rep,  S_sup = 1 - mean f_sup / mean r_sup.
    S_rep - S_sup = mean f_sup (1/R_sup - 1/R_rep)  -  mean(f_rep - f_sup) / R_rep
                    \\____ reference deflation ____/   \\____ support error ___/
    with |R_rep - R_sup| <= mean m_r (2 + m_r) by the Brier item identity, hence
    |deflation| <= mean f_sup * mean m_r(2+m_r) / (R_sup R_rep): a reference that puts
    no mass on impossible outcomes has zero deflation, whatever the forecasts.
    """
    f_rep, f_sup, r_rep, r_sup, m_r = map(lambda x: np.asarray(x, float), (f_rep, f_sup, r_rep, r_sup, m_r))
    Rr, Rs = r_rep.mean(), r_sup.mean()
    s_rep = 1 - f_rep.mean() / Rr
    s_sup = 1 - f_sup.mean() / Rs
    defl = f_sup.mean() * (1 / Rs - 1 / Rr)
    serr = -(f_rep - f_sup).mean() / Rr
    bound = f_sup.mean() * np.mean(m_r * (2 + m_r)) / (Rs * Rr)
    out = dict(S_rep=s_rep, S_sup=s_sup, gap=s_rep - s_sup, deflation=defl, support_error=serr,
               defl_bound=bound, mean_mr=m_r.mean(), R_rep=Rr, R_sup=Rs,
               residual=(s_rep - s_sup) - (defl + serr))
    if m_f is not None:
        m_f = np.asarray(m_f, float)
        out["serr_bound"] = np.mean(m_f * (2 + m_f)) / Rr
    return out
