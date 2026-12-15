"""Implied payout ratio per draw — the measured House Edge (FR-006).

payout_ratio = total prize money paid / Pozo Millonario for that draw.
Draws with missing prize data or pozo are excluded; the exclusion count is
exposed for disclosure (spec edge case).
"""

from __future__ import annotations

from typing import Any

from hunch.store.store import Draw


def implied_payout_ratios(draws: list[Draw]) -> dict[str, Any]:
    ordered = sorted(draws, key=lambda d: d.draw_number)
    per_draw: list[dict[str, Any]] = []
    excluded = 0
    for draw in ordered:
        if draw.pozo_amount is None or draw.pozo_amount <= 0 or not draw.prize_tiers:
            excluded += 1
            continue
        total_prizes = round(
            sum((tier.winners or 0) * (tier.prize_amount or 0.0) for tier in draw.prize_tiers), 2
        )
        ratio = total_prizes / draw.pozo_amount
        per_draw.append(
            {
                "draw_number": draw.draw_number,
                "total_prizes": total_prizes,
                "pozo_amount": draw.pozo_amount,
                "payout_ratio": round(ratio, 6),
                "house_edge": round(1 - ratio, 6),
            }
        )
    return {
        "per_draw": per_draw,
        "excluded_draws": excluded,
        "draws_considered": len(ordered),
    }
