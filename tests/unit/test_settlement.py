"""T046: settlement arithmetic and performance math (pure logic)."""

from __future__ import annotations

import pytest

from hunch.playlog.performance import (
    cumulative_totals,
    matches_to_tier,
    prize_for_matches,
    variance_vs_theoretical_ev,
)
from hunch.store.store import PrizeTier

TIERS = (
    PrizeTier("Sena", 1, 1_000_000.0),
    PrizeTier("Cinco", 1, 20_000.0),
    PrizeTier("Cuatro", 1, 800.0),
    PrizeTier("Tres", 1, 40.0),
)


class TestPrizeMatching:
    @pytest.mark.parametrize(
        ("matches", "tier", "prize"),
        [(6, "Sena", 1_000_000.0), (5, "Cinco", 20_000.0), (4, "Cuatro", 800.0), (3, "Tres", 40.0)],
    )
    def test_matches_map_to_tiers(self, matches: int, tier: str, prize: float) -> None:
        assert matches_to_tier(matches) == tier
        assert prize_for_matches(TIERS, matches) == prize

    def test_below_three_matches_wins_nothing(self) -> None:
        assert matches_to_tier(2) is None
        assert matches_to_tier(0) is None
        assert prize_for_matches(TIERS, 2) == 0.0
        assert prize_for_matches(TIERS, 0) == 0.0

    def test_unknown_tier_name_wins_nothing(self) -> None:
        tiers = (PrizeTier("Boliyapa", 1, 10.0),)
        assert prize_for_matches(tiers, 3) == 0.0


class TestCumulativeTotals:
    def test_staked_returned_and_net(self) -> None:
        entries = [
            {"stake": 3.0, "realized": {"matches": 3, "tier": "Tres", "prize": 40.0}},
            {"stake": 3.0, "realized": None},
            {"stake": 3.0, "realized": {"matches": 0, "tier": None, "prize": 0.0}},
        ]
        totals = cumulative_totals(entries)
        assert totals["cumulative_staked"] == 9.0
        assert totals["realized_return"] == 40.0
        assert totals["net"] == 31.0
        assert totals["settled_entries"] == 2
        assert totals["pending_entries"] == 1

    def test_variance_vs_theoretical_ev(self) -> None:
        entries = [
            {"stake": 3.0, "realized": {"matches": 3, "tier": "Tres", "prize": 40.0}},
            {"stake": 3.0, "realized": {"matches": 0, "tier": None, "prize": 0.0}},
        ]
        # realized net: 40.0 - 6.0 staked = 34.0 over 2 plays
        result = variance_vs_theoretical_ev(entries, theoretical_ev_per_play=-2.4)
        assert result["actual_net_per_play"] == pytest.approx((40.0 - 6.0) / 2)
        assert result["variance_vs_theoretical_ev"] == pytest.approx((40.0 - 6.0) / 2 - (-2.4))
