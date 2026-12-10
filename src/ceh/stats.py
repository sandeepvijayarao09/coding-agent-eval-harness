"""Uncertainty: bootstrap CIs over tasks, paired comparisons and an exact McNemar test."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence


def bootstrap_ci(xs: Sequence[float], n_boot: int = 10_000, alpha: float = 0.05, seed: int = 0) -> tuple[float, float]:
    """Percentile bootstrap CI of the mean, resampling tasks with replacement."""
    n = len(xs)
    if n == 0:
        return (float("nan"), float("nan"))
    rng = random.Random(seed)
    means = sorted(sum(xs[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_boot))
    lo = means[int(math.floor(alpha / 2 * n_boot))]
    hi = means[min(n_boot - 1, int(math.ceil((1 - alpha / 2) * n_boot)) - 1)]
    return (lo, hi)


def paired_diff(a: Sequence[float], b: Sequence[float], n_boot: int = 10_000, seed: int = 0) -> dict:
    """Mean(a - b) over the same tasks, with a paired bootstrap CI and exact McNemar p (for 0/1 outcomes)."""
    if len(a) != len(b):
        raise ValueError("paired samples must have equal length")
    d = [x - y for x, y in zip(a, b)]
    lo, hi = bootstrap_ci(d, n_boot=n_boot, seed=seed)
    a_only = sum(1 for x, y in zip(a, b) if x > y)
    b_only = sum(1 for x, y in zip(a, b) if y > x)
    return {"diff": sum(d) / len(d) if d else float("nan"), "ci": [lo, hi], "a_only": a_only, "b_only": b_only,
            "p_value": mcnemar_exact(a_only, b_only), "n_tasks": len(d)}


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar test on discordant counts (binomial, p=0.5)."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def summarize(passed: Sequence[bool], seed: int = 0) -> dict:
    xs = [1.0 if p else 0.0 for p in passed]
    lo, hi = bootstrap_ci(xs, seed=seed)
    return {"n": len(xs), "pass_rate": sum(xs) / len(xs) if xs else float("nan"), "ci": [lo, hi]}
