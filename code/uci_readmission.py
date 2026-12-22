#!/usr/bin/env python3
"""Experiment C: 30-day readmission (UCI Diabetes 130-US hospitals, 1999-2008).

Determined set: encounters discharged as expired (discharge_disposition_id 11, 19,
20): a patient who died cannot be readmitted. Nearly determined: hospice discharge
(13, 14). Label: readmitted == "<30".

  C1  six models under patient-grouped 5-fold CV (no patient in train and test)
  C2  reported vs corrected AUC, A_det, bias with patient-cluster bootstrap CIs
  C3  published-score certificate and corrected-score intervals
  C4  ablation: discharge disposition removed from the features
  C5  epsilon-determined hospice set: bound check
  C6  rule misidentification: (a) code 11 only (misses some determined rows: safe),
      (b) hospice added to the determined set (unsafe: counterexamples detected),
      (c) 1% of attainable negatives falsely flagged: error bound check

Usage: python uci_readmission.py --data diabetic_data.csv --out results [--B 1000]
"""
import argparse
import itertools
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from supportaudit import certify, decompose  # noqa: E402

EXPIRED = [11, 19, 20, 21]
HOSPICE = [13, 14]


def icd_group(code):
    try:
        x = float(str(code).replace("V", "").replace("E", ""))
    except ValueError:
        return "other"
    s = str(code)
    if s.startswith(("V", "E")):
        return "other"
    if 390 <= x <= 459 or int(x) == 785:
        return "circulatory"
    if 460 <= x <= 519 or int(x) == 786:
        return "respiratory"
    if 520 <= x <= 579 or int(x) == 787:
        return "digestive"
    if int(x) == 250:
        return "diabetes"
    if 800 <= x <= 999:
        return "injury"
    if 710 <= x <= 739:
        return "musculoskeletal"
    if 580 <= x <= 629 or int(x) == 788:
        return "genitourinary"
    if 140 <= x <= 239:
        return "neoplasms"
    return "other"


def features(d, with_disposition=True, return_groups=False):
    num = ["time_in_hospital", "num_lab_procedures", "num_procedures", "num_medications",
           "number_outpatient", "number_emergency", "number_inpatient", "number_diagnoses"]
    cat = ["race", "gender", "age", "admission_type_id", "admission_source_id", "A1Cresult",
           "max_glu_serum", "change", "diabetesMed", "insulin", "metformin"]
    X = d[num].copy().astype(float)
    C = d[cat].astype(str)
    for k in ("diag_1", "diag_2", "diag_3"):
        C[k] = d[k].map(icd_group)
    if with_disposition:
        C["discharge_disposition_id"] = d.discharge_disposition_id.astype(str)
    M = pd.concat([X, pd.get_dummies(C, dtype=float)], axis=1).values
    if not return_groups:
        return M
    # feature index of every design column (numeric: its own; one-hot: its categorical feature)
    g = list(range(len(num))) + [len(num) + k for k, c in enumerate(C.columns)
                                 for _ in range(pd.get_dummies(C[c]).shape[1])]
    assert len(g) == M.shape[1]
    return M, np.array(g)


def make_model(name):
    from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
    from sklearn.linear_model import LogisticRegression
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if name == "logistic_regression":
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=3000, C=0.1))
    if name == "random_forest":
        return RandomForestClassifier(300, min_samples_leaf=20, n_jobs=-1, random_state=0)
    if name == "gradient_boosting":
        return HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, random_state=0)
    if name == "mlp":
        return make_pipeline(StandardScaler(), MLPClassifier((64, 32), alpha=1e-3, max_iter=200,
                                                             early_stopping=True, random_state=0))
    if name == "lightgbm":
        import lightgbm as lgb
        return lgb.LGBMClassifier(n_estimators=400, learning_rate=0.03, num_leaves=31,
                                  verbose=-1, random_state=0)
    if name == "xgboost":
        import xgboost as xgb
        return xgb.XGBClassifier(n_estimators=400, learning_rate=0.03, max_depth=5,
                                 eval_metric="logloss", random_state=0, n_jobs=4)
    raise KeyError(name)


MODELS = ["logistic_regression", "random_forest", "gradient_boosting", "mlp", "lightgbm", "xgboost"]


def oof_scores(X, y, groups):
    from sklearn.model_selection import GroupKFold
    S = {m: np.zeros(len(y)) for m in MODELS}
    for tr, te in GroupKFold(5).split(X, y, groups):
        for m in MODELS:
            mdl = make_model(m)
            mdl.fit(X[tr], y[tr])
            S[m][te] = mdl.predict_proba(X[te])[:, 1]
    return S


def patient_bootstrap(groups, B, seed):
    u, inv = np.unique(groups, return_inverse=True)
    order = np.argsort(inv, kind="stable")
    bounds = np.searchsorted(inv[order], np.arange(len(u) + 1))
    rng = np.random.default_rng(seed)
    for _ in range(B):
        pick = rng.integers(0, len(u), len(u))
        yield np.concatenate([order[bounds[p]:bounds[p + 1]] for p in pick])


def analyse(S, y, det, groups, B, tag, seed=1):
    res = {m: decompose.blend(S[m], y, det) for m in MODELS}
    rho = res[MODELS[0]]["rho"]
    bias = {m: [] for m in MODELS}
    pair_rep = {p: [] for p in itertools.combinations(MODELS, 2)}
    pair_att = {p: [] for p in itertools.combinations(MODELS, 2)}
    for idx in patient_bootstrap(groups, B, seed):
        yb, db = y[idx], det[idx]
        rb = {m: decompose.blend(S[m][idx], yb, db) for m in MODELS}
        for m in MODELS:
            bias[m].append(rb[m]["A_rep"] - rb[m]["A_att"])
        for p in pair_rep:
            pair_rep[p].append(rb[p[0]]["A_rep"] > rb[p[1]]["A_rep"])
            pair_att[p].append(rb[p[0]]["A_att"] > rb[p[1]]["A_att"])
    rows = []
    for m in MODELS:
        lo, hi = certify.interval(res[m]["A_rep"], 1 - rho)
        rows.append(dict(variant=tag, model=m, rho=rho, A_rep=res[m]["A_rep"], A_att=res[m]["A_att"],
                         A_det=res[m]["A_det"], bias=res[m]["A_rep"] - res[m]["A_att"],
                         bias_lo=np.percentile(bias[m], 2.5), bias_hi=np.percentile(bias[m], 97.5),
                         interval_lo=lo, interval_hi=hi,
                         in_interval=bool(lo - 1e-12 <= res[m]["A_att"] <= hi + 1e-12)))
    pairs = []
    for (i, j) in pair_rep:
        dr = res[i]["A_rep"] - res[j]["A_rep"]
        da = res[i]["A_att"] - res[j]["A_att"]
        dd = res[i]["A_det"] - res[j]["A_det"]
        pr, pa = np.mean(pair_rep[(i, j)]), np.mean(pair_att[(i, j)])
        pairs.append(dict(variant=tag, i=i, j=j, rho=rho, d_rep=dr, d_att=da, d_det=dd,
                          rho_star=abs(da) / (abs(da) + abs(dd)) if abs(da) + abs(dd) > 0 else np.nan,
                          certified=abs(dr) > rho, reordered=np.sign(dr) != np.sign(da),
                          p_i_better_rep=pr, p_i_better_att=pa,
                          separated_rep=max(pr, 1 - pr) >= 0.975))
    return pd.DataFrame(rows), pd.DataFrame(pairs)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=int, default=1000)
    a = ap.parse_args()
    d = pd.read_csv(a.data)
    y = (d.readmitted == "<30").astype(int).values
    groups = d.patient_nbr.values
    dispo = d.discharge_disposition_id.values
    det = np.isin(dispo, EXPIRED)
    hosp = np.isin(dispo, HOSPICE)
    print(f"n {len(d):,}, patients {len(np.unique(groups)):,}, positives {y.sum():,}, "
          f"expired {det.sum():,} (positive {y[det].sum()}), hospice {hosp.sum():,} "
          f"(positive {y[hosp].sum()})", flush=True)
    if y[det].sum():
        raise AssertionError("expired encounters with a readmission: rule falsified")

    out_rows, out_pairs = [], []
    for with_dispo in (True, False):
        X = features(d, with_dispo)
        S = oof_scores(X, y, groups)
        tag = "with disposition" if with_dispo else "without disposition"
        r, p = analyse(S, y, det, groups, a.B, tag)
        out_rows.append(r)
        out_pairs.append(p)
        print(f"\n=== {tag} ===\n", r.round(4).to_string(index=False), flush=True)
        if not with_dispo:
            continue
        # C5 hospice as epsilon-determined
        eps_rows = []
        for m in MODELS:
            A, w = decompose.four_blocks(S[m], y, hosp)
            P = y.sum()
            pi = (y & hosp).sum() / P
            rho_h = ((~y.astype(bool)) & hosp).sum() / (len(y) - P)
            A_rep = decompose.auc(S[m], y)
            A_att = A["aa"]
            bound = rho_h * abs(A["ad"] - A["aa"]) + pi
            eps_rows.append(dict(model=m, eps=y[hosp].mean(), base_rate=y.mean(), pi=pi, rho=rho_h,
                                 A_rep=A_rep, A_att=A_att, gap=abs(A_rep - A_att), bound=bound,
                                 holds=abs(A_rep - A_att) <= bound + 1e-12))
        pd.DataFrame(eps_rows).to_csv(f"{a.out}/exp_C_hospice_eps.csv", index=False)
        print(pd.DataFrame(eps_rows).round(4).to_string(index=False))
        # C6 misidentification
        mis = []
        det_a = np.isin(dispo, [11])
        det_b = det | hosp
        rng = np.random.default_rng(5)
        att_neg = np.flatnonzero((~det) & (y == 0))
        false_flag = rng.choice(att_neg, int(0.01 * len(att_neg)), replace=False)
        det_c = det.copy()
        det_c[false_flag] = True
        for name, dm in [("code 11 only (misses determined rows)", det_a),
                         ("hospice added (flags attainable rows)", det_b),
                         ("1% attainable negatives falsely flagged", det_c)]:
            cex = int(y[dm].sum())
            for m in MODELS:
                true = decompose.blend(S[m], y, det)
                if cex:
                    A, w = decompose.four_blocks(S[m], y, dm)
                    est = A["aa"]
                else:
                    est = decompose.blend(S[m], y, dm)["A_att"]
                neg = y == 0
                A_true = (~det) & neg
                A_flag = (~dm) & neg
                bnd = certify.att_mean_shift_bound(A_true.sum(), A_flag.sum(),
                                                   (A_true & ~A_flag).sum(), (A_flag & ~A_true).sum())
                mis.append(dict(rule=name, counterexamples=cex, model=m, A_att_true=true["A_att"],
                                A_att_est=est, error=est - true["A_att"], error_bound=bnd,
                                within=abs(est - true["A_att"]) <= bnd + 1e-12))
        M = pd.DataFrame(mis)
        M.to_csv(f"{a.out}/exp_C_misidentification.csv", index=False)
        print(M.round(5).to_string(index=False))
    pd.concat(out_rows).to_csv(f"{a.out}/exp_C_readmission.csv", index=False)
    P = pd.concat(out_pairs)
    P.to_csv(f"{a.out}/exp_C_readmission_pairs.csv", index=False)
    print(P.groupby("variant").agg(pairs=("i", "size"), certified=("certified", "sum"),
                                   reordered=("reordered", "sum")).to_string())
    print(P[P.reordered].round(4).to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
