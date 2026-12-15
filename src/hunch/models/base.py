"""Hunch Model interface and the uniform-random reference model."""

from __future__ import annotations

from typing import Any

from hunch.store.store import POOL_SIZE, Draw

DEFAULT_SELECTION_COUNT = 7


class HunchModel:
    """Interface every Hunch Model candidate implements (research.md R-7).

    A model never touches Play Plans directly — only a Gate pass licenses its
    influence (constitution Principle II).
    """

    model_id: str = "base"

    def fit(self, draws: list[Draw]) -> None:
        """Train on draws that strictly precede the simulated draw (no peeking)."""
        raise NotImplementedError

    def number_probabilities(self, as_of: Any = None) -> list[float]:
        """Probability for each pool number (index 0 = number 1)."""
        raise NotImplementedError

    def propose_selection(
        self, draws: list[Draw], rng: Any, count: int = DEFAULT_SELECTION_COUNT
    ) -> list[int]:
        """Propose a Multi-Play selection of `count` distinct pool numbers.

        Optional hook (002 FR-006): used by `hunch multiplay --model ID` for an
        advisory analysis only — never by Play Plan composition. The default
        proposal is a uniform seeded sample from the pool.
        """
        from hunch.rng import sample_numbers

        return sample_numbers(rng, POOL_SIZE, count)


class RandomModel(HunchModel):
    """Uniform random reference model — also the backtest baseline."""

    model_id = "random"

    def fit(self, draws: list[Draw]) -> None:
        pass

    def number_probabilities(self, as_of: Any = None) -> list[float]:
        return [1.0 / POOL_SIZE] * POOL_SIZE
