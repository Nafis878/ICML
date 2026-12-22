"""E35: the deep extension of the classification study against the pre-registered six-family run.

1. Reproduction: the six original families in the 8-family run must equal the main study's rows
   (same seeds, splits and configurations).
2. Per board (dataset, seed, rule): which family wins under reported and honest test AUC and under
   validation selection; whether a deep family (TabResNet, FT-Transformer) ever wins; the honest
   rank of the best deep configuration.
3. Pairs that involve a deep configuration: reorderings, Holm-significant reorderings, certificates.

    python -I deep_compare.py --main results --deep results/cls_deep
"""
import argparse
import os

import numpy as np
import pandas as pd

DEEP = {"resnet", "ft_transformer"}
KEY = ["dataset", "seed", "rule", "config"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", required=True)
    ap.add_argument("--deep", required=True)
    a = ap.parse_args()
    M0 = pd.read_csv(os.path.join(a.main, "exp_J_cls_models.csv"))
    M1 = pd.read_csv(os.path.join(a.deep, "exp_J_cls_models.csv"))
    J = M0.merge(M1, on=KEY, suffixes=("_main", "_deep"))
    cols = ["val_rep", "val_att", "test_rep", "test_att", "w"]
    diff = {c: float(np.nanmax(np.abs(J[c + "_main"] - J[c + "_deep"]))) for c in cols}
    print(f"reproduction: {len(J)} of {len(M0)} main rows matched; max |diff| {diff}")

    M1["deep"] = M1.family.isin(DEEP)
    rows = []
    for (d, s, r), g in M1.groupby(["dataset", "seed", "rule"]):
        wr = g.loc[g.test_rep.idxmax()]
        wa = g.loc[g.test_att.idxmax()]
        vr = g.loc[g.val_rep.idxmax()]
        va = g.loc[g.val_att.idxmax()]
        best_deep = g[g.deep].test_att.max()
        rank_deep = int((g.test_att > best_deep).sum()) + 1
        rows.append(dict(dataset=d, seed=s, rule=r, n_configs=len(g),
                         winner_rep=wr.config, winner_att=wa.config,
                         winner_changed=wr.config != wa.config,
                         deep_wins_rep=bool(wr.deep), deep_wins_att=bool(wa.deep),
                         val_winner_rep=vr.config, val_winner_att=va.config,
                         val_selection_changed=vr.config != va.config,
                         deep_selected_rep=bool(vr.deep), deep_selected_att=bool(va.deep),
                         best_deep_honest_rank=rank_deep,
                         best_deep_gap_att=float(wa.test_att - best_deep),
                         best_overall_att=float(wa.test_att)))
    B = pd.DataFrame(rows)
    B.to_csv(os.path.join(a.deep, "exp_J_deep_boards.csv"), index=False)

    P = pd.read_csv(os.path.join(a.deep, "exp_J_cls_pairs.csv"))
    fam = lambda c: c.split("#")[0]
    P["deep_pair"] = P.i.map(fam).isin(DEEP) | P.j.map(fam).isin(DEEP)
    agg = lambda D: dict(pairs=len(D), reordered=int(D.reordered.sum()),
                         reordered_holm=int((D.reordered.astype(bool) & D.holm_rep.astype(bool)).sum()),
                         certified_l0=int(D.certified_l0.sum()),
                         certified_and_reordered=int((D.certified_l0.astype(bool) & D.reordered.astype(bool)).sum()))
    S = pd.DataFrame([dict(scope="all pairs", **agg(P)), dict(scope="pairs with a deep model", **agg(P[P.deep_pair])),
                      dict(scope="original-family pairs", **agg(P[~P.deep_pair]))])
    S.to_csv(os.path.join(a.deep, "exp_J_deep_pairs_summary.csv"), index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 30):
        print(B.groupby("dataset")[["winner_changed", "deep_wins_rep", "deep_wins_att", "val_selection_changed",
                                     "deep_selected_rep", "deep_selected_att"]].sum())
        print(B.groupby("dataset")[["best_deep_honest_rank", "best_deep_gap_att"]].median())
        print(S.to_string(index=False))
        fw = M1.groupby(["dataset", "family"]).test_att.mean().unstack().round(4)
        print(fw.to_string())


if __name__ == "__main__":
    main()
