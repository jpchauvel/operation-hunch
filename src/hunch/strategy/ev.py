"""EV-Timing: per-draw expected value from the Pozo Millonario + rollover state.

The jackpot term uses the current pozo times the 6-of-53 match probability;
lower tiers use historical mean prizes weighted by their combinatorial
probabilities. When the pozo is absent the flag defaults to skip with the
"Pozo Millonario data unavailable" annotation (FR-010).
"""

from __future__ import annotations

from math import comb
from typing import Any

POOL_SIZE = 53
POOL_COMBINATIONS = comb(POOL_SIZE, 6)

POZO_UNAVAILABLE_ANNOTATION = "Pozo Millonario data unavailable"


def match_probability(matches: int, pool_size: int = POOL_SIZE) -> float:
    """P(exactly `matches` of the 6 drawn numbers are on a 6-number play)."""
    return comb(6, matches) * comb(pool_size - 6, 6 - matches) / comb(pool_size, 6)


def lower_tier_expected_return(mean_prizes: dict[int, float]) -> float:
    """Expected prize return of the tiers 3-5 given historical mean prizes."""
    return round(
        sum(match_probability(k) * mean_prizes.get(k, 0.0) for k in (3, 4, 5)),
        10,
    )


def ev_assess(
    current_pozo: float | None,
    rollover_count: int,
    mean_prizes: dict[int, float],
    stake: float,
) -> dict[str, Any]:
    """Compute the EV-Timing assessment for one draw.

    Returns a JSON-able dict with the ev_flag, computed EV components, the
    break-even pozo level (FR-011) and the pozo's distance to it.
    """
    lower = lower_tier_expected_return(mean_prizes)
    jackpot_probability = match_probability(6)
    break_even = max(0.0, (stake - lower) / jackpot_probability) if stake > lower else 0.0
    break_even = round(break_even, 2)

    if current_pozo is None:
        return {
            "ev_flag": "skip",
            "annotation": POZO_UNAVAILABLE_ANNOTATION,
            "current_pozo": None,
            "rollover_count": rollover_count,
            "jackpot_probability": jackpot_probability,
            "lower_tier_expected_return": lower,
            "expected_value": None,
            "stake": stake,
            "break_even_pozo": break_even,
            "pozo_distance_to_break_even": None,
        }

    expected_value = current_pozo * jackpot_probability + lower
    return {
        "ev_flag": "play" if expected_value >= stake else "skip",
        "annotation": None,
        "current_pozo": current_pozo,
        "rollover_count": rollover_count,
        "jackpot_probability": jackpot_probability,
        "lower_tier_expected_return": lower,
        "expected_value": round(expected_value, 4),
        "stake": stake,
        "break_even_pozo": break_even,
        "pozo_distance_to_break_even": round(current_pozo - break_even, 2),
    }
