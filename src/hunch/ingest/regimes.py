"""Regime detection (data-model.md `Regime`).

A game-structure discontinuity (pool size or draw cadence change) closes the
current regime and opens a new one; the discontinuity bounds form the effective
date range. Statistics and backtests never mix regimes.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass
from datetime import date

from hunch.store.store import Draw

_WINDOW = 6  # intervals on each side of a candidate boundary
_TOLERANCE = 0.35  # relative change in cadence that opens a new regime


@dataclass(frozen=True)
class RegimeSpec:
    name: str
    pool_size: int
    draws_per_week: int
    effective_from: date
    effective_to: date | None


def _draws_per_week(median_interval_days: float) -> int:
    return max(1, round(7.0 / median_interval_days))


def detect_regimes(draws: list[Draw]) -> list[RegimeSpec]:
    """Detect regime segments from the draw-date cadence.

    Deterministic: boundaries are declared where the median interval of the
    following window differs from the preceding window by more than the
    tolerance. Pool size is the largest number observed in the segment (the
    effective pool; the game pool is 53 today).
    """
    if not draws:
        return []
    ordered = sorted(draws, key=lambda d: d.draw_number)
    dates = [d.draw_date for d in ordered]
    intervals = [(dates[i + 1] - dates[i]).days for i in range(len(dates) - 1)]

    boundaries: list[int] = []  # indices into `ordered` — first draw of a new segment
    if len(intervals) >= 2 * _WINDOW:
        k = _WINDOW
        while k <= len(intervals) - _WINDOW:
            left = statistics.median(intervals[max(0, k - _WINDOW) : k])
            right = statistics.median(intervals[k : k + _WINDOW])
            if left > 0 and abs(right - left) / left > _TOLERANCE:
                boundaries.append(k + 1)  # first draw of the new segment
                k += _WINDOW
            else:
                k += 1

    starts = [0, *boundaries]
    specs: list[RegimeSpec] = []
    for i, start in enumerate(starts):
        end = boundaries[i] if i < len(boundaries) else len(ordered)
        segment = ordered[start:end]
        if not segment:
            continue
        seg_intervals = intervals[start : end - 1] if end - 1 > start else []
        cadence = statistics.median(seg_intervals) if seg_intervals else 7.0
        specs.append(
            RegimeSpec(
                name=f"regime-{segment[0].draw_date.isoformat()}",
                pool_size=max(max(d.numbers) for d in segment),
                draws_per_week=_draws_per_week(cadence),
                effective_from=segment[0].draw_date,
                effective_to=segment[-1].draw_date,
            )
        )
    return specs
