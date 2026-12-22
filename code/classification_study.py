#!/usr/bin/env python3
"""Classification benchmark study (protocol/classification.json, fixed in advance).

Question: does support-aware evaluation change which model a researcher would select?

Datasets (public, UCI): Diabetes-130 readmission, Bank Marketing (additional-full), Adult,
Default of Credit Card Clients, Covertype (class 2 vs rest, 50k stratified subsample).
Determined support:
  * documented rules (Category I): readmission (expired => not readmitted);
    Bank (duration == 0 => no; timing caveat: duration is post-call);
  * a single, pre-specified empirical rule search on the TRAINING split only (Category III),
    validated on the held-out test split (counterexamples, Clopper-Pearson bound).
    If the search finds nothing, the dataset has no determined support and nothing changes.
Models: 6 families x 3 hyperparameter configurations (18 configurations).
Per (dataset, seed): train / val / test split (patient-grouped for readmission).

Outputs (results/):
  exp_J_cls_rules.csv        rule audit per dataset, seed, rule
  exp_J_cls_models.csv       per configuration: val/test reported and honest AUC, AP, P@k, ladder
  exp_J_cls_pairs.csv        configuration pairs: gaps, bootstrap se, p-values, Holm/BH,
                             certificates (L0, ladder), robustness radius, population test
  exp_J_cls_selection.csv    winners, top-k overlap, Kendall/Spearman, reversals, identified
                             rankings, hyperparameter selection under reported vs honest metric
  exp_J_cls_improvement.csv  readmission: gain from the disposition feature, reported vs honest
  exp_J_cls_prevalence.csv   test-set downsampling of determined units (sensitivity)

Usage: python -I classification_study.py --uci <data/uci> --protocol protocol/classification.json
                                          --out results [--datasets ...] [--seeds ...]
"""
import argparse
import itertools
import json
import os
import sys
import time
import warnings

import numpy as np
import pandas as pd
from scipy.stats import beta, kendalltau, norm, spearmanr

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import certify, decompose  # noqa: E402
import uci_readmission as ur  # noqa: E402


# ---------------------------------------------------------------- data
def load(name, uci, proto):
    """Returns raw feature frame (for rule search), numeric design matrix, y, groups,
    documented rule mask (or None)."""
    if name == "readmission":
        d = pd.read_csv(os.path.join(uci, "x", "diabetic_data.csv"))
        y = (d.readmitted == "<30").astype(int).values
        X, g = ur.features(d, True, return_groups=True)
        Xn, gn = ur.features(d, False, return_groups=True)
        doc = np.isin(d.discharge_disposition_id.values, ur.EXPIRED)
        return None, X, y, d.patient_nbr.values, doc, dict(X_nodispo=Xn, groups=g, groups_nodispo=gn)
    if name == "bank":
        d = pd.read_csv(os.path.join(uci, "bank", "x", "bank-additional", "bank-additional",
                                     "bank-additional-full.csv"), sep=";")
        y = (d.pop("y") == "yes").astype(int).values
        doc = (d.duration == 0).values
        return d, design(d), y, None, doc, dict(groups=design_groups(d))
    if name == "adult":
        cols = ["age", "workclass", "fnlwgt", "education", "education_num", "marital_status",
                "occupation", "relationship", "race", "sex", "capital_gain", "capital_loss",
                "hours_per_week", "native_country", "income"]
        a = pd.read_csv(os.path.join(uci, "adult", "x", "adult.data"), header=None, names=cols,
                        skipinitialspace=True, na_values="?")
        b = pd.read_csv(os.path.join(uci, "adult", "x", "adult.test"), header=None, names=cols,
                        skipinitialspace=True, na_values="?", skiprows=1)
        d = pd.concat([a, b], ignore_index=True)
        y = d.pop("income").str.startswith(">50K").astype(int).values
        d = d.drop(columns=["fnlwgt"])
        return d, design(d), y, None, None, dict(groups=design_groups(d))
    if name == "credit":
        d = pd.read_excel(os.path.join(uci, "credit", "x", "default of credit card clients.xls"),
                          header=1)
        y = d.pop("default payment next month").astype(int).values
        d = d.drop(columns=["ID"])
        for c in ["SEX", "EDUCATION", "MARRIAGE"]:
            d[c] = d[c].astype(str)
        return d, design(d), y, None, None, dict(groups=design_groups(d))
    if name == "covertype":
        d = pd.read_csv(os.path.join(uci, "covertype", "x", "covtype.data.gz"), header=None)
        lab = d.pop(54).values
        y_all = (lab == proto["covertype_positive_class"]).astype(int)
        rng = np.random.default_rng(0)
        n = proto["covertype_subsample"]
        idx = np.sort(np.concatenate([
            rng.choice(np.flatnonzero(y_all == k), int(round(n * (y_all == k).mean())), replace=False)
            for k in (0, 1)]))
        d = d.iloc[idx].reset_index(drop=True)
        names = (["elevation", "aspect", "slope", "h_dist_hydro", "v_dist_hydro", "h_dist_road",
                  "hillshade_9", "hillshade_12", "hillshade_15", "h_dist_fire"]
                 + [f"wild_{k}" for k in range(4)] + [f"soil_{k}" for k in range(40)])
        d.columns = names
        return d, design(d), y_all[idx], None, None, dict(groups=design_groups(d, ("wild_", "soil_")))
    raise KeyError(name)


def design(d):
    num = d.select_dtypes(include="number").astype(float)
    cat = d.select_dtypes(exclude="number").astype(str)
    parts = [num.fillna(num.median())]
    if cat.shape[1]:                      # Covertype has no categorical columns
        parts.append(pd.get_dummies(cat, dtype=float))
    return pd.concat(parts, axis=1).values


def design_groups(d, prefixes=()):
    """Original-feature index of every column of design(d) (used only by the FT-Transformer
    tokenizer). Numeric columns: one feature each, except columns sharing one of `prefixes`
    (already one-hot in the raw data, e.g. Covertype's wilderness and soil indicators), which
    form one feature per prefix. One-hot columns of a categorical feature share its index."""
    num = list(d.select_dtypes(include="number").columns)
    cat = d.select_dtypes(exclude="number").astype(str)
    ids, nxt, pref_id = [], 0, {}
    for c in num:
        p = next((p for p in prefixes if c.startswith(p)), None)
        if p is None:
            ids.append(nxt)
            nxt += 1
        else:
            if p not in pref_id:
                pref_id[p] = nxt
                nxt += 1
            ids.append(pref_id[p])
    for c in cat.columns:
        ids += [nxt] * pd.get_dummies(cat[c]).shape[1]
        nxt += 1
    g = np.array(ids)
    assert len(g) == design(d).shape[1]
    return g


# ---------------------------------------------------------------- empirical rule search (Cat III)
def rule_search(D, y, min_units=30, min_share=0.005):
    """Pre-specified single-feature search on TRAINING data. Returns the admissible rule with
    the largest coverage of its class, as (column, op, value, cls, coverage) or None."""
    best = None
    for col in D.columns:
        x = D[col]
        if x.dtype.kind in "biuf":
            v = x.values.astype(float)
            ok = ~np.isnan(v)
            qs = np.unique(np.nanpercentile(v, np.arange(1, 100)))
            qs = np.unique(np.concatenate([qs, [np.nanmin(v), np.nanmax(v)]]))
            for t in qs:
                for op in ("<=", ">="):
                    m = ok & ((v <= t) if op == "<=" else (v >= t))
                    best = _consider(best, m, y, (col, op, float(t)), min_units, min_share)
        else:
            for lev in x.dropna().unique():
                m = (x == lev).values
                best = _consider(best, m, y, (col, "==", lev), min_units, min_share)
    return best


def _consider(best, m, y, spec, min_units, min_share):
    n1 = m.sum()
    if n1 == 0:
        return best
    for cls in (0, 1):
        if (y[m] != cls).any():
            continue
        cov = n1 / max(1, (y == cls).sum())
        if n1 >= max(min_units, min_share * (y == cls).sum()) and (best is None or cov > best[4]):
            best = (*spec, cls, cov)
    return best


def apply_rule(D, rule):
    col, op, val = rule[0], rule[1], rule[2]
    x = D[col]
    if op == "==":
        return (x == val).values
    v = x.values.astype(float)
    return (v <= val) if op == "<=" else (v >= val)


def cp_upper(k, n, alpha=0.05):
    if n == 0:
        return 1.0
    return 1.0 if k >= n else float(beta.ppf(1 - alpha, k + 1, n - k))


# ---------------------------------------------------------------- models
def make(family, cfg, seed, groups=None):
    from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if family == "logistic_regression":
        return make_pipeline(StandardScaler(), LogisticRegression(C=cfg["C"], max_iter=3000))
    if family == "random_forest":
        return RandomForestClassifier(200, min_samples_leaf=cfg["min_samples_leaf"], n_jobs=-1,
                                      random_state=seed)
    if family == "hist_gradient_boosting":
        return HistGradientBoostingClassifier(max_iter=300, learning_rate=cfg["learning_rate"],
                                              random_state=seed)
    if family == "lightgbm":
        import lightgbm as lgb
        return lgb.LGBMClassifier(n_estimators=300, learning_rate=0.05, num_leaves=cfg["num_leaves"],
                                  verbose=-1, random_state=seed, n_jobs=4)
    if family == "xgboost":
        import xgboost as xgb
        return xgb.XGBClassifier(n_estimators=300, learning_rate=0.05, max_depth=cfg["max_depth"],
                                 eval_metric="logloss", random_state=seed, n_jobs=4)
    if family == "mlp":
        return make_pipeline(StandardScaler(), MLPClassifier(tuple(cfg["hidden"]), alpha=1e-3,
                                                             max_iter=200, early_stopping=True,
                                                             random_state=seed))
    if family in ("resnet", "ft_transformer"):        # deep extension (CPU PyTorch)
        import deep_tabular as dt
        if family == "resnet":
            return dt.TabResNet(seed=seed, **cfg)
        return dt.FTTransformer(seed=seed, groups=groups, **cfg)
    raise KeyError(family)


def split(n, y, groups, seed, fr):
    from sklearn.model_selection import GroupShuffleSplit, StratifiedShuffleSplit
    idx = np.arange(n)
    if groups is not None:
        g1 = GroupShuffleSplit(1, test_size=fr["test"], random_state=seed)
        trv, te = next(g1.split(idx, y, groups))
        g2 = GroupShuffleSplit(1, test_size=fr["val"] / (1 - fr["test"]), random_state=seed)
        a, b = next(g2.split(trv, y[trv], groups[trv]))
        return trv[a], trv[b], te
    s1 = StratifiedShuffleSplit(1, test_size=fr["test"], random_state=seed)
    trv, te = next(s1.split(idx, y))
    s2 = StratifiedShuffleSplit(1, test_size=fr["val"] / (1 - fr["test"]), random_state=seed)
    a, b = next(s2.split(trv, y[trv]))
    return trv[a], trv[b], te


# ---------------------------------------------------------------- metrics
def honest(s, y, det):
    A, w = decompose.four_blocks(s, y, det)
    return A["aa"], w["aa"]


def ap(s, y):
    from sklearn.metrics import average_precision_score
    return float(average_precision_score(y, s)) if 0 < y.sum() < len(y) else np.nan


def p_at_k(s, y, k):
    o = np.argsort(-s, kind="stable")[:k]
    return float(y[o].mean())


def ladder(s, y, det, t):
    """Level-L1 bounds on A_det at threshold t (determined block one-sided only)."""
    dn = det & (y == 0)
    dp = det & (y == 1)
    if dn.any() and not dp.any():
        z = (s[dn] < t).mean()
        q = (s[y == 1] < t).mean()
        return certify.ladder_det_interval(z, q)
    if dp.any() and not dn.any():   # determined positives: roles swapped
        z = (s[dp] >= t).mean()
        q = (s[y == 0] >= t).mean()
        return certify.ladder_det_interval(z, q)
    return 0.0, 1.0


def boot_draws(y, groups, B, seed):
    rng = np.random.default_rng(seed)
    if groups is not None:
        yield from ur.patient_bootstrap(groups, B, seed)
        return
    pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    for _ in range(B):
        yield np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))])


def holm(p, alpha):
    p = np.asarray(p)
    o = np.argsort(p)
    rej = np.zeros(len(p), bool)
    for r, k in enumerate(o):
        if p[k] <= alpha / (len(p) - r):
            rej[k] = True
        else:
            break
    return rej


def bh(p, alpha):
    p = np.asarray(p)
    o = np.argsort(p)
    n = len(p)
    ok = p[o] <= alpha * np.arange(1, n + 1) / n
    rej = np.zeros(n, bool)
    if ok.any():
        rej[o[:np.max(np.flatnonzero(ok)) + 1]] = True
    return rej


# ---------------------------------------------------------------- one (dataset, seed)
def run_one(name, seed, data, proto, out):
    D, X, y, groups, doc, extra = data
    fr = proto["split"]
    tr, va, te = split(len(y), y, groups, seed, fr)
    # ---- rules
    rules = []
    if doc is not None:
        rules.append(("documented", "I", doc, None))
    if D is not None:
        r = rule_search(D.iloc[tr].reset_index(drop=True), y[tr])
        if r is not None:
            rules.append(("empirical", "III", apply_rule(D, r), r))
    rule_rows = []
    for tag, cat, mask, spec in rules:
        mt = mask[te]
        cls = 0 if tag == "documented" else spec[3]
        cex = int((y[te][mt] != cls).sum())
        rule_rows.append(dict(dataset=name, seed=seed, rule=tag, category=cat,
                              spec=None if spec is None else f"{spec[0]} {spec[1]} {spec[2]} => y={spec[3]}",
                              train_coverage=None if spec is None else spec[4],
                              test_flagged=int(mt.sum()), test_counterexamples=cex,
                              eps_hat=cex / max(1, mt.sum()), eps_upper95=cp_upper(cex, int(mt.sum()))))
    if not rules:
        rule_rows.append(dict(dataset=name, seed=seed, rule="none found", category="-",
                              spec=None, train_coverage=None, test_flagged=0,
                              test_counterexamples=0, eps_hat=np.nan, eps_upper95=np.nan))
    # ---- fit 18 configurations
    S_val, S_te, cfgs = {}, {}, []
    for fam, grid in proto["models"].items():
        for k, cfg in enumerate(grid):
            cid = f"{fam}#{k}"
            t0 = time.time()
            m = make(fam, cfg, seed, extra.get("groups"))
            m.fit(X[tr], y[tr])
            S_val[cid] = m.predict_proba(X[va])[:, 1]
            S_te[cid] = m.predict_proba(X[te])[:, 1]
            cfgs.append((cid, fam, k))
            print(f"  {name} s{seed} {cid} {time.time() - t0:.0f}s", flush=True)
    model_rows, pair_rows, sel_rows, prev_rows = [], [], [], []
    yv, yt = y[va], y[te]
    gt = groups[te] if groups is not None else None
    t = proto["ladder_threshold"]
    k_at = max(1, int(round(proto["precision_at_k_fraction"] * len(te))))
    for tag, cat, mask, spec in rules:
        dv, dt = mask[va], mask[te]
        res = {}
        for cid, fam, k in cfgs:
            sv, st = S_val[cid], S_te[cid]
            hv, _ = honest(sv, yv, dv)
            ht, wt = honest(st, yt, dt)
            A, _ = decompose.four_blocks(st, yt, dt)
            lo, hi = certify.interval(decompose.auc(st, yt), wt)
            dlo, dhi = ladder(st, yt, dt, t)
            rho_eff = 1 - wt
            res[cid] = dict(dataset=name, seed=seed, rule=tag, category=cat, config=cid, family=fam,
                            val_rep=decompose.auc(sv, yv), val_att=hv,
                            test_rep=decompose.auc(st, yt), test_att=ht, w=wt,
                            A_ad=A["ad"], AP_rep=ap(st, yt), AP_att=ap(st[~dt], yt[~dt]),
                            Pk_rep=p_at_k(st, yt, k_at), Pk_att=p_at_k(st[~dt], yt[~dt], k_at),
                            l0_lo=lo, l0_hi=hi, ladder_det_lo=dlo, ladder_det_hi=dhi,
                            ladder_lo=max(0.0, (decompose.auc(st, yt) - rho_eff * dhi) / wt) if wt > 0 else 0.0,
                            ladder_hi=min(1.0, (decompose.auc(st, yt) - rho_eff * dlo) / wt) if wt > 0 else 1.0)
        model_rows += list(res.values())
        # ---- bootstrap (paired)
        ids = [c[0] for c in cfgs]
        BR, BA = [], []
        for d in boot_draws(yt, gt, proto["bootstrap"]["B"], 1000 + seed):
            yb, db = yt[d], dt[d]
            if yb.sum() == 0 or (yb == 0).sum() == 0:
                continue
            BR.append([decompose.auc(S_te[c][d], yb) for c in ids])
            BA.append([honest(S_te[c][d], yb, db)[0] for c in ids])
        BR, BA = np.array(BR), np.array(BA)
        pr = []
        for a_, b_ in itertools.combinations(range(len(ids)), 2):
            i, j = ids[a_], ids[b_]
            ri, rj = res[i], res[j]
            dr, da = ri["test_rep"] - rj["test_rep"], ri["test_att"] - rj["test_att"]
            se_r = np.nanstd(BR[:, a_] - BR[:, b_], ddof=1)
            se_a = np.nanstd(BA[:, a_] - BA[:, b_], ddof=1)
            w = ri["w"]
            pr.append(dict(dataset=name, seed=seed, rule=tag, category=cat, i=i, j=j,
                           same_family=i.split("#")[0] == j.split("#")[0],
                           rho_eff=1 - w, d_rep=dr, d_att=da, se_rep=se_r, se_att=se_a,
                           ci_att_lo=np.nanpercentile(BA[:, a_] - BA[:, b_], 2.5),
                           ci_att_hi=np.nanpercentile(BA[:, a_] - BA[:, b_], 97.5),
                           p_rep=float(2 * norm.sf(abs(dr) / se_r)) if se_r > 0 else 1.0,
                           p_att=float(2 * norm.sf(abs(da) / se_a)) if se_a > 0 else 1.0,
                           p_pop=certify.population_test(dr, se_r, 1 - w),
                           certified_l0=bool(ri["l0_lo"] > rj["l0_hi"] or rj["l0_lo"] > ri["l0_hi"]),
                           certified_l1=bool(ri["ladder_lo"] > rj["ladder_hi"] or rj["ladder_lo"] > ri["ladder_hi"]),
                           reversal_identified_l1=bool((dr > 0 and ri["ladder_hi"] < rj["ladder_lo"]) or
                                                       (dr < 0 and rj["ladder_hi"] < ri["ladder_lo"])),
                           breakdown_share=certify.breakdown_share(dr),
                           reordered=bool(np.sign(dr) != np.sign(da))))
        P = pd.DataFrame(pr)
        a = proto["alpha"]
        for col in ("rep", "att", "pop"):
            P[f"holm_{col}"] = holm(P[f"p_{col}"].values, a)
        P["bh_rep"] = bh(P.p_rep.values, a)
        P["bh_att"] = bh(P.p_att.values, a)
        pair_rows.append(P)
        # ---- selection and ranking stability
        T = pd.DataFrame(res.values()).set_index("config")
        rep, att = T.test_rep, T.test_att
        sc = {c: rep[c] for c in ids}
        rr = certify.rank_ranges(sc, T.w.iloc[0])
        top3_r, top3_a = set(rep.nlargest(3).index), set(att.nlargest(3).index)
        fam_best_rep = T.groupby("family").val_rep.idxmax()
        fam_best_att = T.groupby("family").val_att.idxmax()
        hp_changed = int((fam_best_rep != fam_best_att).sum())
        hp_cost = float(np.mean([T.test_att[fam_best_att[f]] - T.test_att[fam_best_rep[f]]
                                 for f in fam_best_rep.index]))
        fam_rep = T.loc[fam_best_rep.values]
        fam_att = T.loc[fam_best_att.values]
        sel_rows.append(dict(
            dataset=name, seed=seed, rule=tag, category=cat, rho_eff=1 - T.w.iloc[0],
            winner_test_rep=rep.idxmax(), winner_test_att=att.idxmax(),
            winner_changed=rep.idxmax() != att.idxmax(),
            winner_val_rep=T.val_rep.idxmax(), winner_val_att=T.val_att.idxmax(),
            val_selection_changed=T.val_rep.idxmax() != T.val_att.idxmax(),
            honest_cost_of_rep_selection=float(att[T.val_att.idxmax()] - att[T.val_rep.idxmax()]),
            family_winner_rep=fam_rep.val_rep.idxmax().split("#")[0],
            family_winner_att=fam_att.val_att.idxmax().split("#")[0],
            top3_overlap=len(top3_r & top3_a), kendall=kendalltau(rep, att).statistic,
            spearman=spearmanr(rep, att).statistic,
            pairs=len(P), reordered=int(P.reordered.sum()),
            reordered_cross_family=int((P.reordered & ~P.same_family).sum()),
            reordered_sig_rep_holm=int((P.reordered & P.holm_rep).sum()),
            reordered_sig_att_holm=int((P.reordered & P.holm_att).sum()),
            reordered_sig_rep_bh=int((P.reordered & P.bh_rep).sum()),
            certified_l0=int(P.certified_l0.sum()), certified_l1=int(P.certified_l1.sum()),
            cert_l0_and_reordered=int((P.certified_l0 & P.reordered).sum()),
            cert_l1_and_reordered=int((P.certified_l1 & P.reordered).sum()),
            reversals_identified_l1=int(P.reversal_identified_l1.sum()),
            pop_certified_holm=int(P.holm_pop.sum()),
            identified_rankings=certify.count_identified_rankings(sc, T.w.iloc[0]),
            possible_winners=len(certify.possible_winners(sc, T.w.iloc[0])),
            median_rank_range=float(np.median([b - a_ for a_, b in rr.values()])),
            hp_selection_changed_families=hp_changed, hp_honest_cost_mean=hp_cost,
            bias_mean=float((rep - att).mean()), bias_max=float((rep - att).abs().max())))
        # ---- prevalence sensitivity: downsample determined TEST units
        rng = np.random.default_rng(77 + seed)
        dpos = np.flatnonzero(dt)
        for f in proto["prevalence_fractions"]:
            keep_det = rng.choice(dpos, int(round(f * len(dpos))), replace=False) if len(dpos) else dpos
            keep = np.sort(np.concatenate([np.flatnonzero(~dt), keep_det]))
            yk, dk = yt[keep], dt[keep]
            rp = {c: decompose.auc(S_te[c][keep], yk) for c in ids}
            at = {c: honest(S_te[c][keep], yk, dk) for c in ids}
            wk = at[ids[0]][1]
            nre = sum(np.sign(rp[i] - rp[j]) != np.sign(at[i][0] - at[j][0]) for i, j in itertools.combinations(ids, 2))
            nce = sum(abs(rp[i] - rp[j]) > (1 - wk) for i, j in itertools.combinations(ids, 2))
            prev_rows.append(dict(dataset=name, seed=seed, rule=tag, fraction=f, rho_eff=1 - wk,
                                  bias_mean=float(np.mean([rp[c] - at[c][0] for c in ids])),
                                  reordered=int(nre), certified_l0=int(nce),
                                  winner_changed=max(rp, key=rp.get) != max(at, key=lambda c: at[c][0])))
    return rule_rows, model_rows, pair_rows, sel_rows, prev_rows, (tr, te, S_te)


def improvement(data, proto, seeds, out):
    """Readmission: models with vs without the disposition feature (middle configuration)."""
    D, X, y, groups, doc, extra = data
    Xn = extra["X_nodispo"]
    rows = []
    for seed in seeds:
        tr, va, te = split(len(y), y, groups, seed, proto["split"])
        yt, dt, gt = y[te], doc[te], groups[te]
        for fam, grid in proto["models"].items():
            s = {}
            for tagX, XX in (("with", X), ("without", Xn)):
                m = make(fam, grid[1], seed, extra.get("groups" if tagX == "with" else "groups_nodispo"))
                m.fit(XX[tr], y[tr])
                s[tagX] = m.predict_proba(XX[te])[:, 1]
            dr = decompose.auc(s["with"], yt) - decompose.auc(s["without"], yt)
            da = honest(s["with"], yt, dt)[0] - honest(s["without"], yt, dt)[0]
            br, ba = [], []
            for d in boot_draws(yt, gt, proto["bootstrap"]["B"], 2000 + seed):
                yb, db = yt[d], dt[d]
                br.append(decompose.auc(s["with"][d], yb) - decompose.auc(s["without"][d], yb))
                ba.append(honest(s["with"][d], yb, db)[0] - honest(s["without"][d], yb, db)[0])
            se_r, se_a = np.std(br, ddof=1), np.std(ba, ddof=1)
            rows.append(dict(seed=seed, family=fam, gain_rep=dr, gain_att=da,
                             share_from_determined=1 - da / dr if dr != 0 else np.nan,
                             p_rep=float(2 * norm.sf(abs(dr) / se_r)), p_att=float(2 * norm.sf(abs(da) / se_a)),
                             ci_rep=(np.percentile(br, 2.5), np.percentile(br, 97.5)),
                             ci_att=(np.percentile(ba, 2.5), np.percentile(ba, 97.5))))
            print(f"  improvement s{seed} {fam}: rep {dr:+.4f} att {da:+.4f}", flush=True)
    return pd.DataFrame(rows)


def main():
    ap_ = argparse.ArgumentParser()
    ap_.add_argument("--uci", required=True)
    ap_.add_argument("--protocol", required=True)
    ap_.add_argument("--out", required=True)
    ap_.add_argument("--datasets", nargs="*", default=["readmission", "bank", "adult", "credit", "covertype"])
    ap_.add_argument("--seeds", nargs="*", type=int, default=None)
    ap_.add_argument("--skip_improvement", action="store_true")
    ap_.add_argument("--B", type=int, default=None, help="override bootstrap size (smoke tests only)")
    ap_.add_argument("--resume", action="store_true",
                     help="keep the result tables already in --out and skip every (dataset, seed) "
                          "they contain (for interrupted runs, e.g. a Colab disconnect)")
    a = ap_.parse_args()
    proto = json.load(open(a.protocol))
    seeds = a.seeds if a.seeds is not None else proto["seeds"]
    if a.B:
        proto["bootstrap"]["B"] = a.B
    os.makedirs(a.out, exist_ok=True)
    acc = {k: [] for k in ("rules", "models", "pairs", "sel", "prev")}
    done = set()
    files = dict(rules="exp_J_cls_rules.csv", models="exp_J_cls_models.csv",
                 pairs="exp_J_cls_pairs.csv", sel="exp_J_cls_selection.csv",
                 prev="exp_J_cls_prevalence.csv")
    done_path = os.path.join(a.out, "_resume_done.csv")   # (dataset, seed) runs fully flushed

    def read(f):
        try:
            return pd.read_csv(os.path.join(a.out, f))
        except (FileNotFoundError, pd.errors.EmptyDataError):
            return pd.DataFrame()

    if a.resume and os.path.exists(done_path):
        dd = pd.read_csv(done_path)
        done = set(zip(dd.dataset, dd.seed.astype(int)))
        old = {k: read(f) for k, f in files.items()}
        keep = lambda D: D[[(d, int(s)) in done for d, s in zip(D.dataset, D.seed)]] if len(D) else D
        for k in ("rules", "models", "sel", "prev"):
            acc[k] = keep(old[k]).to_dict("records")
        if len(old["pairs"]):
            acc["pairs"] = [keep(old["pairs"])]
        print(f"resume: {len(done)} (dataset, seed) runs already done: {sorted(done)}", flush=True)
    else:
        pd.DataFrame(columns=["dataset", "seed"]).to_csv(done_path, index=False)

    def flush():
        pd.DataFrame(acc["rules"]).to_csv(os.path.join(a.out, "exp_J_cls_rules.csv"), index=False)
        pd.DataFrame(acc["models"]).to_csv(os.path.join(a.out, "exp_J_cls_models.csv"), index=False)
        if acc["pairs"]:
            pd.concat(acc["pairs"]).to_csv(os.path.join(a.out, "exp_J_cls_pairs.csv"), index=False)
        pd.DataFrame(acc["sel"]).to_csv(os.path.join(a.out, "exp_J_cls_selection.csv"), index=False)
        pd.DataFrame(acc["prev"]).to_csv(os.path.join(a.out, "exp_J_cls_prevalence.csv"), index=False)

    imp_path = os.path.join(a.out, "exp_J_cls_improvement.csv")
    for name in a.datasets:
        todo = [s for s in seeds if (name, int(s)) not in done]
        need_imp = name == "readmission" and not a.skip_improvement \
            and not (a.resume and os.path.exists(imp_path))
        if not todo and not need_imp:
            print(f"== {name}: all seeds done, skipped", flush=True)
            continue
        data = load(name, a.uci, proto)
        print(f"== {name}: n {len(data[2]):,}, positives {int(data[2].sum()):,}", flush=True)
        for seed in todo:
            rr, mr, pr, sr, vr, _ = run_one(name, seed, data, proto, a.out)
            acc["rules"] += rr
            acc["models"] += mr
            acc["pairs"] += pr
            acc["sel"] += sr
            acc["prev"] += vr
            flush()
            pd.DataFrame([{"dataset": name, "seed": int(seed)}]).to_csv(
                done_path, mode="a", header=False, index=False)
            for r in sr:
                print({k: r[k] for k in ("dataset", "seed", "rule", "rho_eff", "winner_changed",
                                         "kendall", "reordered", "reordered_sig_rep_holm",
                                         "certified_l0", "certified_l1", "cert_l0_and_reordered")}, flush=True)
        if need_imp:
            I = improvement(data, proto, seeds, a.out)
            I.to_csv(imp_path, index=False)
    flush()
    print("done")


if __name__ == "__main__":
    main()
