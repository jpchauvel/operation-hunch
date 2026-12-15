"""Gate capability: walk-forward Backtest + verdict (user story 4)."""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np

from hunch.errors import HunchError
from hunch.gate.engine import run_walk_forward
from hunch.gate.verdict import evaluate
from hunch.models import registry
from hunch.models.base import HunchModel
from hunch.store.store import Store
from hunch.strategy.bankroll import CHEAPEST_SIMPLE_PLAY


def theoretical_ev_reference(store: Store, stake: float = CHEAPEST_SIMPLE_PLAY) -> dict:
    """Theoretical EV reference line: uniform probabilities times historical mean prizes."""
    from hunch.plan.compose import mean_tier_prizes

    mean_prizes = mean_tier_prizes(store.list_draws())
    from hunch.strategy.ev import match_probability

    ev = sum(match_probability(k) * mean_prizes.get(k, 0.0) for k in (3, 4, 5, 6))
    return {
        "expected_value_per_play": round(ev, 6),
        "stake": stake,
        "net_expected_value": round(ev - stake, 6),
    }


def run_gate(
    store: Store,
    model: HunchModel | None = None,
    model_id: str | None = None,
    from_date: date | None = None,
    seed: int | None = None,
    stake: float = CHEAPEST_SIMPLE_PLAY,
    subject_id: str | None = None,
) -> dict[str, Any]:
    """Run the walk-forward Backtest for a model (or default strategy) and
    write the Gate verdict (FR-008/FR-009)."""
    resolved_id: str
    if model is None:
        if not model_id:
            raise HunchError("run_gate requires a model or model_id")
        model = registry.get(model_id)
        if model is None:
            raise HunchError(f"unknown model: {model_id!r}")
        resolved_id = model_id
    else:
        resolved_id = model.model_id
    if subject_id:
        resolved_id = subject_id

    result = run_walk_forward(
        store,
        model=model,
        from_date=from_date,
        stake=stake,
        seed=seed,
        subject="hunch_model",
        subject_id=resolved_id,
    )
    evaluation = evaluate(
        store, resolved_id, result.model_returns, result.baseline_returns, seed=result.seed
    )

    outcomes = _percentiles(result.model_returns)
    return {
        "subject": result.subject,
        "subject_id": resolved_id,
        "mean_model_return": evaluation["mean_model_return"],
        "mean_baseline_return": evaluation["mean_baseline_return"],
        "margin": evaluation["margin"],
        "significance": evaluation["significance"],
        "verdict": evaluation["verdict"],
        "overall": evaluation["verdict"],
        "outcomes": outcomes,
        "theoretical_ev_reference": theoretical_ev_reference(store, stake),
        "low_confidence": evaluation["low_confidence"],
        "noise_disclaimer": evaluation["noise_disclaimer"],
        "noise_disclaimer_included": evaluation["noise_disclaimer_included"],
        "simulated_draws": len(result.simulated),
        "excluded_draws": result.excluded_draws,
        "duration_seconds": round(result.duration, 3),
        "seed": result.seed,
    }


def _percentiles(returns: list[float]) -> dict[str, float]:
    if not returns:
        return {}
    array = np.asarray(returns, dtype=float)
    return {
        "p5": round(float(np.percentile(array, 5)), 4),
        "p25": round(float(np.percentile(array, 25)), 4),
        "p50": round(float(np.percentile(array, 50)), 4),
        "p75": round(float(np.percentile(array, 75)), 4),
        "p95": round(float(np.percentile(array, 95)), 4),
    }
