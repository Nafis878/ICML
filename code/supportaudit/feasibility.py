"""Feasibility rules.

A rule maps features to the set of outcomes that can occur. It must use only
information available before the outcome (baseline values, published constants).
For a threshold label Y = 1[f_{t+h} > g f_t] on a quantity bounded by U, the rule
is: Y = 0 is forced when f_t >= U / g.
"""
import numpy as np


def growth_label_determined(baseline, g, U=1.0):
    """Determined-at-0 mask for Y = 1[f_{t+h} > g f_t] with f in [0, U]."""
    return np.asarray(baseline, float) >= U / g


def verify(det, y, label_value=0):
    """Return the number of determined examples whose label differs from label_value.
    A correct rule returns 0; anything else falsifies it."""
    det = np.asarray(det).astype(bool)
    y = np.asarray(y)
    return int((y[det] != label_value).sum())


def perturb_upper_bound(baseline, g, U, factors=(0.9, 0.95, 1.0, 1.05, 1.1)):
    """Sensitivity of the determined set to a mis-specified bound U' = factor * U.
    U' < U flags attainable rows (unsafe); U' > U misses determined rows (safe)."""
    return {f: growth_label_determined(baseline, g, f * U) for f in factors}
