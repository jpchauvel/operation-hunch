"""Uniformity tests of number frequencies (FR-007, research.md R-5).

scipy chi-square goodness-of-fit against the uniform multinomial expectation.
The verdict is first-class: `no_significant_deviation` is a normal result,
never an error.
"""

from __future__ import annotations

import numpy as np
from scipy import stats

from hunch.store.store import POOL_SIZE

ALPHA = 0.05


def uniformity_test(observed_frequencies: list[int], alpha: float = ALPHA) -> dict:
    observed = np.asarray(observed_frequencies, dtype=float)
    if observed.size != POOL_SIZE:
        raise ValueError(
            f"expected one frequency per pool number (1-{POOL_SIZE}), got {observed.size}"
        )
    total = observed.sum()
    expected = total / POOL_SIZE
    if expected <= 0:
        raise ValueError("no draws to test — frequencies are all zero")

    statistic, p_value = stats.chisquare(observed, f_exp=np.full(POOL_SIZE, expected))
    return {
        "test": "chi_square",
        "verdict": "deviation_found" if float(p_value) < alpha else "no_significant_deviation",
        "statistic": round(float(statistic), 6),
        "p_value": round(float(p_value), 6),
        "degrees_of_freedom": POOL_SIZE - 1,
        "alpha": alpha,
        "critical_value_0.05": round(float(stats.chi2.ppf(1 - alpha, POOL_SIZE - 1)), 6),
        "expected_frequency": round(float(expected), 6),
    }
