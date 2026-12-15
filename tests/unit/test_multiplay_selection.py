"""US2 unit tests: selection strategies — frequency (deterministic) and random
(seed-reproducible) per T009 and data-model.md SelectionStrategy semantics."""

from __future__ import annotations

import pytest

from hunch.strategy.selection import (
    get,
    known_strategy_ids,
)


@pytest.fixture()
def draws():
    """A small deterministic draw list (raw Draw objects)."""

    class _D:
        def __init__(self, numbers):
            self.numbers = numbers

    return [_D(n) for n in ([1, 2, 3, 4, 5, 6], [1, 2, 3, 40, 41, 42], [1, 2, 7, 8, 9, 10])]


def test_registry_lists_builtin_strategies() -> None:
    assert known_strategy_ids() == ["frequency", "random"]


def test_frequency_is_deterministic_top_count_with_tiebreak(draws) -> None:
    strategy = get("frequency")
    assert strategy.stochastic is False
    first = strategy.make_selection(draws, count=7)
    second = strategy.make_selection(draws, count=7)
    assert first == second
    assert first.source == "strategy"
    assert first.strategy_id == "frequency"
    assert first.seed is None  # deterministic strategy records no seed
    # number 1 appears in all three draws; 2 and 3 in two; tie between 2 and 3 → 2 first
    assert first.numbers[0] == 1
    assert len(first.numbers) == 7


def test_random_honours_and_records_the_seed(draws) -> None:
    strategy = get("random")
    assert strategy.stochastic is True
    a = strategy.make_selection(draws, count=7, seed=42)
    b = strategy.make_selection(draws, count=7, seed=42)
    assert a.numbers == b.numbers  # identical seed → identical selection
    assert a.seed == 42  # honoured verbatim
    assert len(set(a.numbers)) == 7
    assert all(1 <= n <= 53 for n in a.numbers)


def test_random_without_seed_generates_and_records_one(draws) -> None:
    selection = get("random").make_selection(draws, count=7, seed=None)
    assert isinstance(selection.seed, int)  # generated AND recorded (FR-007)


def test_unknown_strategy_is_none() -> None:
    assert get("median") is None
