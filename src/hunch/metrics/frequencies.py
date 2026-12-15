"""Per-number frequency metrics: full history + trailing windows (FR-006)."""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from typing import Any

from hunch.store.store import POOL_SIZE, Draw

DEFAULT_WINDOWS: tuple[int, ...] = (30, 90)


def number_frequencies(
    draws: list[Draw], windows: Sequence[int] = DEFAULT_WINDOWS
) -> dict[str, Any]:
    ordered = sorted(draws, key=lambda d: d.draw_number)
    full: Counter[int] = Counter()
    for draw in ordered:
        full.update(draw.numbers)

    result: dict[str, Any] = {
        "full": {str(n): full.get(n, 0) for n in range(1, POOL_SIZE + 1)},
        "draws_considered": len(ordered),
    }
    for window in windows:
        trailing: Counter[int] = Counter()
        for draw in ordered[-window:]:
            trailing.update(draw.numbers)
        result[f"last_{window}"] = {str(n): trailing.get(n, 0) for n in range(1, POOL_SIZE + 1)}
    return result
