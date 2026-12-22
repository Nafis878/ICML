"""supportaudit: support-aware evaluation and prediction-free ranking certificates.

Modules
-------
feasibility  rule specification, determined-outcome identification, rule perturbation
decompose    exact block decompositions (pairwise-linear, additive, precision@k, multiclass OvR)
scoring      achievable-support scores and the skill-reference decomposition
certify      certificates from published scores (pairs, top-1, top-k, possible winners,
             uncertainty-aware, misidentified rules)
bootstrap    cluster / block bootstrap

Every function is numpy-only and documented with the result it implements.
"""
from . import bootstrap, certify, decompose, feasibility, scoring  # noqa: F401
