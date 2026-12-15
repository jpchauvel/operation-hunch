"""Walk-forward Backtest engine (FR-008, data-model.md `BacktestRun`).

Training strictly precedes each simulated draw; regime boundaries are never
crossed within training; the uniform-random baseline plays over the identical
window at the same stake with a recorded seed.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from datetime import date

import numpy as np

from hunch.errors import HunchError
from hunch.models.base import HunchModel
from hunch.rng import make_rng, sample_numbers
from hunch.store.store import Draw, Store
from hunch.strategy.bankroll import CHEAPEST_SIMPLE_PLAY

TIER_MATCHES = {"Sena": 6, "Cinco": 5, "Cuatro": 4, "Tres": 3}
MIN_TRAINING_DRAWS = 10
RETRAIN_EVERY = 10


@dataclass
class BacktestResult:
    subject: str  # "hunch_model" | "strategy"
    subject_id: str
    model_returns: list[float]
    baseline_returns: list[float]
    simulated: list[int]
    training_windows: list[tuple[int, int]] = field(default_factory=list)
    seed: int = 0
    duration: float = 0.0
    excluded_draws: int = 0  # draws skipped for missing prize data


def realized_prize(draw: Draw, numbers: tuple[int, ...]) -> float | None:
    """Prize money a 6-number play would realize on this draw (None = no prize data)."""
    if not draw.prize_tiers:
        return None
    matches = len(set(numbers) & set(draw.numbers))
    tier_name = {v: k for k, v in TIER_MATCHES.items()}.get(matches)
    for tier in draw.prize_tiers:
        if tier.tier_name == tier_name:
            return float(tier.prize_amount or 0.0)
    return 0.0


def _top_numbers(probabilities: list[float]) -> tuple[int, ...]:
    order = np.argsort(probabilities, kind="stable")[::-1][:6]
    return tuple(sorted(int(n) + 1 for n in order))


def _regime_groups(draws: list[Draw], store: Store) -> dict[int, list[Draw]]:
    groups: dict[int, list[Draw]] = {}
    for draw in draws:
        groups.setdefault(draw.regime_id or 0, []).append(draw)
    return groups


def run_walk_forward(
    store: Store,
    model: HunchModel | None = None,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    stake: float = CHEAPEST_SIMPLE_PLAY,
    seed: int | None = None,
    subject: str = "hunch_model",
    subject_id: str | None = None,
) -> BacktestResult:
    rng, seed_used = make_rng(seed)
    draws = store.list_draws(from_date=from_date, to_date=to_date)
    started = time.monotonic()
    model_returns: list[float] = []
    baseline_returns: list[float] = []
    simulated: list[int] = []
    training_windows: list[tuple[int, int]] = []
    excluded = 0

    groups = _regime_groups(draws, store)
    if model is None:
        raise HunchError("run_walk_forward requires a model")
    for regime_id in sorted(groups):
        group = sorted(groups[regime_id], key=lambda d: d.draw_number)
        for i, draw in enumerate(group):
            training = group[:i]
            if len(training) < MIN_TRAINING_DRAWS:
                continue
            if i % RETRAIN_EVERY == 0:
                model.fit(training)
            probabilities = model.number_probabilities()
            play = _top_numbers(probabilities)
            prize = realized_prize(draw, play)
            baseline_play = tuple(sample_numbers(rng))
            baseline_prize = realized_prize(draw, baseline_play)
            if prize is None or baseline_prize is None:
                excluded += 1
                continue  # draws with missing prize data disclosed via excluded count
            model_returns.append(prize - stake)
            baseline_returns.append(baseline_prize - stake)
            simulated.append(draw.draw_number)
            training_windows.append((max(d.draw_number for d in training), draw.draw_number))

    return BacktestResult(
        subject=subject,
        subject_id=subject_id or str(getattr(model, "model_id", "unknown")),
        model_returns=model_returns,
        baseline_returns=baseline_returns,
        simulated=simulated,
        training_windows=training_windows,
        seed=seed_used,
        duration=time.monotonic() - started,
        excluded_draws=excluded,
    )
