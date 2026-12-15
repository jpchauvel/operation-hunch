"""Rollover and Pozo Millonario growth history (FR-006).

Draws with an absent pozo are excluded from the sequence and the exclusion
count is disclosed (spec edge case).
"""

from __future__ import annotations

from typing import Any

from hunch.store.store import Draw


def rollover_history(draws: list[Draw]) -> dict[str, Any]:
    ordered = sorted(draws, key=lambda d: d.draw_number)
    history: list[dict[str, Any]] = []
    previous: float | None = None
    excluded = 0
    for draw in ordered:
        if draw.pozo_amount is None:
            excluded += 1
            continue
        change = None if previous is None else round(draw.pozo_amount - previous, 2)
        history.append(
            {
                "draw_number": draw.draw_number,
                "draw_date": draw.draw_date.isoformat(),
                "pozo_amount": draw.pozo_amount,
                "change": change,
            }
        )
        previous = draw.pozo_amount
    return {
        "history": history,
        "excluded_draws": excluded,
        "draws_considered": len(ordered),
    }
