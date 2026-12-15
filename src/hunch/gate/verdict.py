"""Gate verdict writer (FR-008/FR-009, data-model.md `GateEvaluation`).

The sole writer of Gate status (constitution Principle II): a model passes only
when it beats the baseline in mean realized return AND the margin is
statistically significant at the 95% level (paired bootstrap over the
walk-forward results, Clarifications 2026-12-15). Every evaluation reports the
mandatory noise disclaimer.
"""

from __future__ import annotations

from datetime import UTC

import numpy as np

from hunch.rng import make_rng
from hunch.store.store import Store

NOISE_DISCLAIMER = (
    "Passing on historical noise guarantees no future edge: lottery draws are "
    "independent, and a Gate pass on past data guarantees nothing about future draws."
)
BOOTSTRAP_ITERATIONS = 2000
LOW_CONFIDENCE_THRESHOLD = 30  # simulated draws below this → low_confidence


def bootstrap_significance(
    model_returns: list[float],
    baseline_returns: list[float],
    level: float = 0.95,
    seed: int | None = None,
    iterations: int = BOOTSTRAP_ITERATIONS,
) -> dict:
    """Paired bootstrap over walk-forward per-draw differences (research.md R-5)."""
    rng, seed_used = make_rng(seed)
    diffs = np.asarray(model_returns, dtype=float) - np.asarray(baseline_returns, dtype=float)
    n = len(diffs)
    if n == 0:
        return {
            "method": "bootstrap",
            "level": level,
            "verdict": "not_significant",
            "ci_lower": 0.0,
            "ci_upper": 0.0,
            "iterations": iterations,
            "seed": seed_used,
        }
    boot_means = np.empty(iterations)
    for i in range(iterations):
        sample = rng.choice(diffs, size=n, replace=True)
        boot_means[i] = sample.mean()
    alpha = (1 - level) / 2
    lower, upper = np.percentile(boot_means, [100 * alpha, 100 * (1 - alpha)])
    return {
        "method": "bootstrap",
        "level": level,
        "verdict": "significant" if float(lower) > 0 else "not_significant",
        "ci_lower": round(float(lower), 6),
        "ci_upper": round(float(upper), 6),
        "iterations": iterations,
        "seed": seed_used,
    }


def evaluate(
    store: Store | None,
    model_id: str,
    model_returns: list[float],
    baseline_returns: list[float],
    seed: int | None = None,
    low_confidence_threshold: int = LOW_CONFIDENCE_THRESHOLD,
) -> dict:
    """Compute the Gate evaluation; persist it when a store is given.

    This module is the only writer of Gate status (Principle II).
    """
    from datetime import datetime

    mean_model = float(np.mean(model_returns)) if model_returns else 0.0
    mean_baseline = float(np.mean(baseline_returns)) if baseline_returns else 0.0
    margin = round(mean_model - mean_baseline, 6)
    significance = bootstrap_significance(model_returns, baseline_returns, seed=seed)
    verdict = "passed" if margin > 0 and significance["verdict"] == "significant" else "failed"
    evaluation = {
        "model_id": model_id,
        "evaluated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "mean_model_return": round(mean_model, 6),
        "mean_baseline_return": round(mean_baseline, 6),
        "margin": margin,
        "significance": significance,
        "verdict": verdict,
        "noise_disclaimer_included": True,  # mandatory on every evaluation (FR-009)
        "noise_disclaimer": NOISE_DISCLAIMER,
        "low_confidence": len(model_returns) < low_confidence_threshold,
    }
    if store is not None:
        store.save_gate_evaluation(evaluation)
    return evaluation
