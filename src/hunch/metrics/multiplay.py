"""Multi-Play analysis (US6, T051, FR-017).

Report-only: computes when an n-number Multi-Play (7 ≤ n ≤ 15, priced as
C(n,6) simple plays) would have out-returned simple plays over the history.
Multi-Play results never feed Play Plan composition — the analysis payload
carries no plan fields by construction.
"""

from __future__ import annotations

from datetime import date
from itertools import combinations
from math import comb

from hunch.store.store import POOL_SIZE, PrizeTier, Store
from hunch.strategy.bankroll import CHEAPEST_SIMPLE_PLAY

MIN_MULTI_NUMBERS = 7
MAX_MULTI_NUMBERS = 15


def simple_play_cost(stake: float = CHEAPEST_SIMPLE_PLAY) -> float:
    return stake


def multi_play_cost(size: int, stake: float = CHEAPEST_SIMPLE_PLAY) -> float:
    """A Multi-Play of `size` numbers costs C(size, 6) simple plays."""
    if not MIN_MULTI_NUMBERS <= size <= MAX_MULTI_NUMBERS:
        raise ValueError(
            f"a Multi-Play covers {MIN_MULTI_NUMBERS}-{MAX_MULTI_NUMBERS} numbers, got {size}"
        )
    return float(comb(size, 6) * stake)


def _realized(matches: int, prize_tiers: tuple[PrizeTier, ...] | None) -> float:
    tier_name = {6: "Sena", 5: "Cinco", 4: "Cuatro", 3: "Tres"}.get(matches)
    for tier in prize_tiers or ():
        if tier.tier_name == tier_name:
            return float(tier.prize_amount or 0.0)
    return 0.0


def analyze_multiplay(
    store: Store,
    selection: tuple[int, ...],
    stake: float = CHEAPEST_SIMPLE_PLAY,
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict:
    """Compare a Multi-Play selection against the best simple-play equivalent
    over the stored history (report-only; FR-017). An optional date window
    restricts the analyzed draws (002: FR-004)."""
    size = len(selection)
    if not MIN_MULTI_NUMBERS <= size <= MAX_MULTI_NUMBERS:
        raise ValueError(
            f"a Multi-Play covers {MIN_MULTI_NUMBERS}-{MAX_MULTI_NUMBERS} numbers, got {size}"
        )
    if len(set(selection)) != size:
        raise ValueError("Multi-Play numbers must be distinct")
    if not (min(selection) >= 1 and max(selection) <= POOL_SIZE):
        raise ValueError("Multi-Play numbers must be within the Pool")

    cost = multi_play_cost(size, stake)
    multi_return = 0.0
    simple_return = 0.0
    simple_cost = 0.0
    draws = sorted(
        store.list_draws(from_date=from_date, to_date=to_date), key=lambda d: d.draw_number
    )
    draws_analyzed = 0
    for draw in draws:
        if not draw.prize_tiers:
            continue  # unscoreable draw: skipped in the math and in the count (T021)
        draws_analyzed += 1
        drawn = set(draw.numbers)
        # Multi-Play: every 6-subset is a simple play; sum realized prizes.
        for combo in combinations(sorted(selection), 6):
            multi_return += _realized(len(set(combo) & drawn), draw.prize_tiers)
        # Simple baseline: the 6-number subset with the best realized return.
        best_simple = max(
            _realized(len(set(combo) & drawn), draw.prize_tiers)
            for combo in combinations(selection, 6)
        )
        simple_return += best_simple
        simple_cost += stake

    return {
        "kind": "multi",
        "numbers": sorted(selection),
        "size": size,
        "cost": cost,
        "multi_play_return": round(multi_return, 2),
        "simple_play_return_best": round(simple_return, 2),
        "simple_play_cost": round(simple_cost, 2),
        "comparison_vs_simple": round(multi_return - simple_return - (cost - simple_cost), 2),
        "draws_analyzed": draws_analyzed,
    }
