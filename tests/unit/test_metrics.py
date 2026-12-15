"""T019: metric unit tests — frequency (full + trailing windows), last-seen gaps,
sum/odd-even/low-high spreads, rollover/pozo growth, implied payout ratio.
"""

from __future__ import annotations

from datetime import date, timedelta

from hunch.metrics.frequencies import number_frequencies
from hunch.metrics.gaps import last_seen_gaps
from hunch.metrics.payout import implied_payout_ratios
from hunch.metrics.rollover import rollover_history
from hunch.metrics.spreads import spread_distributions
from hunch.store.store import Draw, PrizeTier


def _draw(
    n: int, day: int, numbers: tuple[int, ...], pozo: float | None = 1_000_000.0, tiers: tuple = ()
) -> Draw:
    return Draw(
        draw_number=n,
        draw_date=date(2024, 1, 1) + timedelta(days=day),
        numbers=numbers,
        boliyapa=None,
        si_o_si=None,
        pozo_amount=pozo,
        prize_tiers=tiers,
    )


DRAWS = [
    _draw(1, 0, (1, 2, 3, 4, 5, 6)),
    _draw(2, 3, (1, 2, 3, 40, 41, 42)),
    _draw(3, 7, (10, 20, 30, 40, 50, 53)),
    _draw(4, 10, (7, 14, 21, 28, 35, 42), pozo=None),
    _draw(5, 14, (1, 2, 3, 4, 5, 6)),
]


class TestFrequency:
    def test_full_history_counts(self) -> None:
        freq = number_frequencies(DRAWS)
        assert freq["full"]["1"] == 3
        assert freq["full"]["6"] == 2
        assert freq["full"]["10"] == 1
        assert freq["full"]["53"] == 1
        assert freq["full"]["52"] == 0  # every pool number present, zero if unseen

    def test_trailing_windows(self) -> None:
        freq = number_frequencies(DRAWS, windows=(2,))
        assert freq["last_2"]["1"] == 1  # only draw 5 in window
        assert freq["last_2"]["40"] == 0
        assert freq["full"]["40"] == 2

    def test_windows_cover_all_pool_numbers(self) -> None:
        freq = number_frequencies(DRAWS)
        assert len(freq["full"]) == 53
        assert freq["draws_considered"] == 5


class TestGaps:
    def test_last_seen_gaps(self) -> None:
        gaps = last_seen_gaps(DRAWS)["gaps"]
        # draws since last appearance, counting from the most recent draw backwards
        assert gaps["1"] == 0  # seen in the latest draw (draw 5)
        assert gaps["7"] == 1  # last seen in draw 4, one draw since
        assert gaps["10"] == 2  # last seen in draw 3, two draws since
        assert gaps["40"] == 2
        assert gaps["53"] == 2
        assert gaps["52"] == 5  # never appeared: gap = full history length


class TestSpreads:
    def test_sum_spread(self) -> None:
        spreads = spread_distributions(DRAWS)
        sums = [21, 129, 203, 147, 21]
        assert spreads["sums"]["min"] == min(sums)
        assert spreads["sums"]["max"] == max(sums)
        assert spreads["sums"]["mean"] == round(sum(sums) / 5, 4)

    def test_odd_even_and_low_high(self) -> None:
        spreads = spread_distributions(DRAWS)
        # odd counts per draw: 3 (1,3,5), 3 (1,3,41), 1 (53), 3 (7,21,35), 3 (1,3,5)
        assert spreads["odd_even"]["3"] == 4
        assert spreads["odd_even"]["1"] == 1
        # low = 1..26; counts per draw: 6, 3, 2, 3, 6
        assert spreads["low_high"]["6"] == 2
        assert spreads["low_high"]["3"] == 2
        assert spreads["low_high"]["2"] == 1


class TestRollover:
    def test_pozo_growth_history(self) -> None:
        rollover = rollover_history(DRAWS)
        history = rollover["history"]
        assert len(history) == 4  # draw 4 excluded (pozo absent), disclosed
        assert history[0] == {
            "draw_number": 1,
            "draw_date": "2024-01-01",
            "pozo_amount": 1_000_000.0,
            "change": None,
        }
        assert history[2]["draw_number"] == 3
        assert history[2]["change"] == 0.0
        assert rollover["excluded_draws"] == 1


class TestPayout:
    def test_implied_payout_ratio_per_draw(self) -> None:
        tiers = (
            PrizeTier("Sena", 1, 100_000.0),
            PrizeTier("Tres", 900, 20.0),
        )
        draws = [
            _draw(1, 0, (1, 2, 3, 4, 5, 6), pozo=1_000_000.0, tiers=tiers),
            _draw(2, 3, (7, 14, 21, 28, 35, 42), pozo=2_000_000.0, tiers=tiers),
        ]
        payout = implied_payout_ratios(draws)
        # total paid = 100,000 + 18,000 = 118,000 → ratio 0.118 vs pozo 1,000,000
        assert payout["per_draw"][0] == {
            "draw_number": 1,
            "total_prizes": 118_000.0,
            "pozo_amount": 1_000_000.0,
            "payout_ratio": 0.118,
            "house_edge": 0.882,
        }
        assert payout["excluded_draws"] == 0

    def test_draws_with_missing_prize_data_excluded_and_disclosed(self) -> None:
        draws = [
            _draw(1, 0, (1, 2, 3, 4, 5, 6), pozo=None),
            _draw(2, 3, (7, 14, 21, 28, 35, 42), pozo=1_000_000.0, tiers=()),
        ]
        payout = implied_payout_ratios(draws)
        assert payout["per_draw"] == []
        assert payout["excluded_draws"] == 2
