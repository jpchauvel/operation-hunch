"""Spread distributions of winning draws: sum, odd-even, low-high (FR-006)."""

from __future__ import annotations

from collections import Counter
from typing import Any

from hunch.store.store import Draw

LOW_HIGH_CUTOFF = 26  # Pool 1-53: 1-26 low, 27-53 high


def spread_distributions(draws: list[Draw]) -> dict[str, Any]:
    ordered = sorted(draws, key=lambda d: d.draw_number)
    sums = [sum(draw.numbers) for draw in ordered]
    odd_counts: Counter[int] = Counter(
        sum(1 for x in draw.numbers if x % 2 == 1) for draw in ordered
    )
    low_counts: Counter[int] = Counter(
        sum(1 for x in draw.numbers if x <= LOW_HIGH_CUTOFF) for draw in ordered
    )

    mean = sum(sums) / len(sums) if sums else 0.0
    return {
        "sums": {
            "min": min(sums) if sums else 0,
            "max": max(sums) if sums else 0,
            "mean": round(mean, 4),
        },
        "odd_even": {str(k): odd_counts[k] for k in sorted(odd_counts)},
        "low_high": {str(k): low_counts[k] for k in sorted(low_counts)},
        "draws_considered": len(ordered),
    }
