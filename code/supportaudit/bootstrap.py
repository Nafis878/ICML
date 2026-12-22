"""Cluster (block) bootstrap: resample whole clusters (weeks, locations, patients,
origins, domains) with replacement and recompute a statistic."""
import numpy as np


def cluster_bootstrap(cluster_ids, stat_fn, B=1000, seed=0, alpha=0.05):
    """stat_fn(index_array) -> float or 1-d array. Returns point, lo, hi, draws."""
    cluster_ids = np.asarray(cluster_ids)
    uniq, inv = np.unique(cluster_ids, return_inverse=True)
    members = [np.flatnonzero(inv == c) for c in range(len(uniq))]
    rng = np.random.default_rng(seed)
    point = np.asarray(stat_fn(np.arange(len(cluster_ids))), float)
    draws = []
    for _ in range(B):
        pick = rng.integers(0, len(uniq), len(uniq))
        idx = np.concatenate([members[c] for c in pick])
        draws.append(np.asarray(stat_fn(idx), float))
    draws = np.array(draws)
    lo = np.nanpercentile(draws, 100 * alpha / 2, axis=0)
    hi = np.nanpercentile(draws, 100 * (1 - alpha / 2), axis=0)
    return point, lo, hi, draws
