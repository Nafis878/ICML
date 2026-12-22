#!/usr/bin/env python3
"""Experiment D: controlled synthetic study of the certificates.

D1  Binary AUC, K = 6 models. Factors: determined share rho, positive rate pi,
    honest separation delta between consecutive models, and whether models read
    the determining feature (aligned determined block) or not.
    Outputs: share of pairs certified from published scores, share reordered,
    certified-and-reordered (must be 0), top-1 certified, size of possible-winner set.
D2  Five-class one-vs-rest macro AUC with item-specific impossible classes.
D3  Misidentified rules: the rule misses a share of determined rows and/or flags a
    share of attainable negatives. The naive certificate uses the flagged share;
    the safe certificate uses an upper bound on the true share.
D4  Sample vs population: the certificate is exact for the evaluated sample. For a
    claim about the population ordering we compare (a) the sample certificate and
    (b) the uncertainty-aware certificate (bootstrap interval of Delta_rep).

Usage: python synthetic_study.py --out results [--reps 200]
"""
import argparse
import itertools
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import certify, decompose  # noqa: E402


def gen_binary(rng, n, pi, rho, delta, aligned, K=6):
    """Attainable rows: score = mu_k * y + N(0,1); honest AUC increases with k.
    Determined negatives: aligned models push them down by an amount that grows
    in reverse order of honest quality (weak models read the rule best), the
    adversarial case for rankings; non-aligned models score them like attainable
    negatives plus noise."""
    P = max(2, int(round(n * pi)))
    neg = n - P
    m = int(round(neg * rho))
    q = neg - m
    y = np.r_[np.ones(P, bool), np.zeros(q, bool), np.zeros(m, bool)]
    det = np.r_[np.zeros(P + q, bool), np.ones(m, bool)]
    base_mu = 0.8
    S = []
    for k in range(K):
        mu = base_mu + delta * 3.0 * k
        s = rng.normal(size=n) + mu * y
        if aligned:
            s[det] -= rng.uniform(0, 3) * (K - k) / K * 2.0
        S.append(s)
    return y, det, S


def binary_block(rng, reps):
    rows = []
    for rho, pi, delta, aligned in itertools.product([0.05, 0.2, 0.5], [0.05, 0.3],
                                                     [0.005, 0.02, 0.05], [True, False]):
        cert = reord = bad = top1 = pw = npairs = 0
        for _ in range(reps):
            y, det, S = gen_binary(rng, 2000, pi, rho, delta, aligned)
            bl = [decompose.blend(s, y, det) for s in S]
            r = bl[0]["rho"]
            rep = {k: b["A_rep"] for k, b in enumerate(bl)}
            for i, j in itertools.combinations(range(len(S)), 2):
                c = abs(rep[i] - rep[j]) > r
                ro = np.sign(rep[i] - rep[j]) != np.sign(bl[i]["A_att"] - bl[j]["A_att"])
                cert += c
                reord += ro
                bad += c and ro
                npairs += 1
            top1 += certify.topk_certified(rep, 1 - r, 1)
            pw += len(certify.possible_winners(rep, 1 - r))
        rows.append(dict(block="D1 binary", rho=rho, pi=pi, delta=delta, aligned=aligned, reps=reps,
                         share_certified=cert / npairs, share_reordered=reord / npairs,
                         certified_and_reordered=bad, top1_certified=top1 / reps,
                         mean_possible_winners=pw / reps))
    return rows


def gen_multiclass(rng, n, C, p_imp, sharp, reads_rule):
    """Item i has impossible classes 0..r_i-1 (r_i ~ Binomial capped at C-2, prob p_imp)."""
    r = np.minimum(rng.binomial(C - 1, p_imp, n), C - 2)
    imp = np.arange(C)[None, :] < r[:, None]
    y = np.array([rng.integers(ri, C) for ri in r])
    logits = rng.normal(size=(n, C)) + sharp * np.eye(C)[y]
    if reads_rule:
        logits = np.where(imp, logits - 4.0, logits)
    P = np.exp(logits)
    P /= P.sum(1, keepdims=True)
    return P, y, imp


def multiclass_block(rng, reps):
    rows = []
    for p_imp, reads in itertools.product([0.2, 0.5], ["all", "none", "mixed"]):
        cert = reord = bad = npairs = 0
        for _ in range(reps):
            n, C = 3000, 5
            r = np.minimum(rng.binomial(C - 1, p_imp, n), C - 2)
            imp = np.arange(C)[None, :] < r[:, None]
            y = np.array([rng.integers(ri, C) for ri in r])
            models = []
            for k in range(6):
                rr = {"all": True, "none": False, "mixed": k % 2 == 0}[reads]
                logits = rng.normal(size=(n, C)) + (0.4 + 0.25 * k) * np.eye(C)[y]
                if rr:
                    logits = np.where(imp, logits - 4.0, logits)
                Pk = np.exp(logits)
                Pk /= Pk.sum(1, keepdims=True)
                models.append(Pk)
            mac = []
            for Pk in models:
                res = decompose.ovr_blocks(Pk, y, imp)
                lo = np.mean([certify.interval(x["A_rep"], 1 - x["rho"])[0] for x in res])
                hi = np.mean([certify.interval(x["A_rep"], 1 - x["rho"])[1] for x in res])
                mac.append(dict(rep=np.mean([x["A_rep"] for x in res]),
                                att=np.mean([x["A_att"] for x in res]), lo=lo, hi=hi))
            for i, j in itertools.combinations(range(6), 2):
                a, b = mac[i], mac[j]
                c = a["lo"] > b["hi"] or b["lo"] > a["hi"]
                ro = np.sign(a["rep"] - b["rep"]) != np.sign(a["att"] - b["att"])
                cert += c
                reord += ro
                bad += c and ro
                npairs += 1
        rows.append(dict(block="D2 multiclass", p_imp=p_imp, reads_rule=reads, reps=reps,
                         share_certified=cert / npairs, share_reordered=reord / npairs,
                         certified_and_reordered=bad))
    return rows


def misid_block(rng, reps):
    rows = []
    for miss, flag in itertools.product([0.0, 0.2, 0.5], [0.0, 0.02, 0.1]):
        naive_bad = safe_bad = naive_cert = safe_cert = npairs = 0
        for _ in range(reps):
            y, det, S = gen_binary(rng, 2000, 0.3, 0.05, 0.01, True)
            neg = ~y
            det_idx = np.flatnonzero(det)
            att_neg = np.flatnonzero(neg & ~det)
            missed = rng.choice(det_idx, int(miss * len(det_idx)), replace=False)
            flagged = rng.choice(att_neg, int(flag * len(att_neg)), replace=False)
            dhat = det.copy()
            dhat[missed] = False
            dhat[flagged] = True
            rho_true = det[neg].mean()
            rho_hat = dhat[neg].mean()
            rho_up = (dhat.sum() + int(miss * len(det_idx))) / neg.sum()  # bound on misses assumed known
            bl = [decompose.blend(s, y, det) for s in S]
            rep = [b["A_rep"] for b in bl]
            for i, j in itertools.combinations(range(len(S)), 2):
                ro = np.sign(rep[i] - rep[j]) != np.sign(bl[i]["A_att"] - bl[j]["A_att"])
                cn = abs(rep[i] - rep[j]) > rho_hat
                cs = abs(rep[i] - rep[j]) > rho_up
                naive_cert += cn
                safe_cert += cs
                naive_bad += cn and ro
                safe_bad += cs and ro
                npairs += 1
            _ = rho_true
        rows.append(dict(block="D3 misidentified rule", miss=miss, false_flag=flag, reps=reps,
                         naive_share_certified=naive_cert / npairs, naive_false_certificates=naive_bad,
                         safe_share_certified=safe_cert / npairs, safe_false_certificates=safe_bad))
    return rows


def population_block(rng, reps, B=200):
    rows = []
    Npop = 200_000
    for n, delta in itertools.product([1000, 5000], [0.002, 0.01, 0.05]):
        y, det, S = gen_binary(rng, Npop, 0.3, 0.02, delta, True, K=2)
        popA = [decompose.blend(s, y, det) for s in S]
        pop_sign = np.sign(popA[0]["A_att"] - popA[1]["A_att"])
        rho_pop = popA[0]["rho"]
        sample_cert = sample_wrong = ci_cert = ci_wrong = 0
        for _ in range(reps):
            idx = rng.choice(Npop, n, replace=False)
            ys, ds = y[idx], det[idx]
            if ys.sum() < 2 or ds.sum() == 0:
                continue
            b = [decompose.blend(s[idx], ys, ds) for s in S]
            d = b[0]["A_rep"] - b[1]["A_rep"]
            r = b[0]["rho"]
            if abs(d) > r:
                sample_cert += 1
                sample_wrong += np.sign(d) != pop_sign
            draws, rhos = [], []
            for _b in range(B):
                j = rng.integers(0, n, n)
                yj, dj = ys[j], ds[j]
                if yj.sum() == 0 or dj.sum() == 0:
                    continue
                draws.append(decompose.auc(S[0][idx][j], yj) - decompose.auc(S[1][idx][j], yj))
                rhos.append(dj[~yj].mean())
            lo, hi = np.percentile(draws, [1.25, 98.75])
            rho_up = np.percentile(rhos, 97.5)
            if certify.ci_certificate(lo, hi, rho_up):
                ci_cert += 1
                ci_wrong += np.sign(lo + hi) != pop_sign
        rows.append(dict(block="D4 sample vs population", n=n, delta=delta, rho_pop=rho_pop, reps=reps,
                         pop_d_att=popA[0]["A_att"] - popA[1]["A_att"],
                         sample_cert_rate=sample_cert / reps, sample_cert_wrong_for_population=sample_wrong,
                         ci_cert_rate=ci_cert / reps, ci_cert_wrong=ci_wrong))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--reps", type=int, default=200)
    a = ap.parse_args()
    rng = np.random.default_rng(20261222)
    for name, fn, reps in [("binary", binary_block, a.reps), ("multiclass", multiclass_block, max(20, a.reps // 4)),
                           ("misid", misid_block, a.reps), ("population", population_block, max(50, a.reps // 2))]:
        R = pd.DataFrame(fn(rng, reps))
        R.to_csv(f"{a.out}/exp_D_{name}.csv", index=False)
        print(f"=== {name} ===\n{R.round(4).to_string(index=False)}\n", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
