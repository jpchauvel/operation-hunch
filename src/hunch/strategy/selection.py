"""Multi-Play selection value objects and strategies (002-cli-multi-play).

`MultiPlaySelection` carries the 7-15 number selection with provenance
(data-model.md `MultiPlaySelection`); validation happens at construction so
every consumer can trust the invariants. The strategy registry mirrors
`models/registry.py`: built-in selection rules are registered here, models
propose selections via their `propose_selection` hook (US2).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from hunch.rng import make_rng
from hunch.store.store import POOL_SIZE

MIN_MULTI_NUMBERS = 7
MAX_MULTI_NUMBERS = 15


@dataclass(frozen=True)
class MultiPlaySelection:
    """A 7-15 number selection with provenance (data-model.md).

    Validation (FR-003): duplicates, out-of-pool numbers, or a size outside
    7-15 raise ValueError - the CLI layer maps these to UsageError (exit 2).
    """

    numbers: tuple[int, ...]
    source: str  # "user" | "strategy" | "model"
    strategy_id: str | None = None
    model_id: str | None = None
    seed: int | None = None

    def __post_init__(self) -> None:
        numbers = tuple(self.numbers)
        size = len(numbers)
        if not MIN_MULTI_NUMBERS <= size <= MAX_MULTI_NUMBERS:
            raise ValueError(
                f"a Multi-Play covers {MIN_MULTI_NUMBERS}-{MAX_MULTI_NUMBERS} numbers, got {size}"
            )
        if len(set(numbers)) != size:
            raise ValueError("duplicate numbers in selection")
        bad = [n for n in numbers if not 1 <= n <= POOL_SIZE]
        if bad:
            raise ValueError(f"number {bad[0]} outside the pool 1-{POOL_SIZE}")
        if self.source not in ("user", "strategy", "model"):
            raise ValueError(f"unknown selection source {self.source!r}")
        if self.source == "strategy" and not self.strategy_id:
            raise ValueError("strategy selections must record strategy_id")
        if self.source == "model" and not self.model_id:
            raise ValueError("model selections must record model_id")
        # frozen dataclass: normalise to sorted via object.__setattr__
        object.__setattr__(self, "numbers", tuple(sorted(numbers)))


_REGISTRY: dict[str, SelectionStrategy] = {}


@dataclass(frozen=True)
class SelectionStrategy:
    """A named built-in rule proposing a selection over a draw window.

    `stochastic=False` strategies take no randomness: `--seed` is rejected at
    the CLI layer. Stochastic ones honour a supplied seed verbatim, or
    generate and record a fresh one (FR-007, constitution VI).
    """

    id: str
    stochastic: bool
    propose: Callable[[list, int, Any], list[int]]  # (draws, count, rng|None) → numbers

    def make_selection(
        self, draws: list, count: int = MIN_MULTI_NUMBERS, seed: int | None = None
    ) -> MultiPlaySelection:
        """Run the strategy and wrap its output in a provenance-carrying selection."""
        if self.stochastic:
            rng, seed_used = make_rng(seed)
            numbers = self.propose(draws, count, rng)
            return MultiPlaySelection(
                numbers=tuple(numbers), source="strategy", strategy_id=self.id, seed=seed_used
            )
        return MultiPlaySelection(
            numbers=tuple(self.propose(draws, count, None)),
            source="strategy",
            strategy_id=self.id,
        )


def register(strategy: SelectionStrategy) -> None:
    _REGISTRY[strategy.id] = strategy


def get(strategy_id: str) -> SelectionStrategy | None:
    return _REGISTRY.get(strategy_id)


def known_strategy_ids() -> list[str]:
    return sorted(_REGISTRY)


def _frequency_numbers(draws: list, count: int, rng: object = None) -> list[int]:
    """Top-`count` numbers by window frequency, ties → smaller number."""
    counts: dict[int, int] = dict.fromkeys(range(1, POOL_SIZE + 1), 0)
    for draw in draws:
        for n in draw.numbers:
            counts[n] += 1
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [n for n, _ in ranked[:count]]


def _random_numbers(draws: list, count: int, rng: Any) -> list[int]:
    """Uniform draw of `count` distinct numbers from the pool (rng required)."""
    return sorted(int(n) for n in rng.choice(POOL_SIZE, size=count, replace=False) + 1)


def _register_builtin() -> None:
    register(SelectionStrategy(id="frequency", stochastic=False, propose=_frequency_numbers))
    register(SelectionStrategy(id="random", stochastic=True, propose=_random_numbers))


_register_builtin()
