"""Hunch Model interface + registry (research.md R-7).

A Hunch Model produces per-number probabilities from strictly-preceding
history. The registry maps model ids to factories; models never touch plans
directly — only the Gate decides influence (constitution Principle II).
"""

from __future__ import annotations

from typing import Any

from hunch.store.store import POOL_SIZE


class HunchModel:
    """Interface every Hunch Model candidate implements."""

    model_id: str = "base"

    def fit(self, draws: list) -> None:
        raise NotImplementedError

    def number_probabilities(self, as_of: Any = None) -> list[float]:
        """Probability for each pool number (index 0 = number 1)."""
        raise NotImplementedError


class RandomModel(HunchModel):
    """Uniform random reference model (also the backtest baseline)."""

    model_id = "random"

    def number_probabilities(self, as_of: Any = None) -> list[float]:
        return [1.0 / POOL_SIZE] * POOL_SIZE


_REGISTRY: dict[str, type[HunchModel]] = {
    RandomModel.model_id: RandomModel,
}


def register(model_cls: type[HunchModel]) -> None:
    _REGISTRY[model_cls.model_id] = model_cls


def get(model_id: str) -> HunchModel | None:
    cls = _REGISTRY.get(model_id)
    return cls() if cls else None


def known_model_ids() -> list[str]:
    return sorted(_REGISTRY)
