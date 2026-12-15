"""T028: EV-Timing unit tests — EV components from pozo/rollover state
(data-model.md `PlayPlan.ev_assessment`); skip-default on absent pozo (FR-010)."""

from __future__ import annotations

from hunch.strategy.ev import (
    POZO_UNAVAILABLE_ANNOTATION,
    ev_assess,
    lower_tier_expected_return,
    match_probability,
)

MEAN_PRIZES = {6: 1_000_000.0, 5: 20_000.0, 4: 800.0, 3: 40.0}
STAKE = 3.0


class TestEVComponents:
    def test_play_when_pozo_justifies(self) -> None:
        result = ev_assess(60_000_000.0, rollover_count=4, mean_prizes=MEAN_PRIZES, stake=STAKE)
        assert result["ev_flag"] == "play"
        expected = 60_000_000.0 * match_probability(6) + lower_tier_expected_return(MEAN_PRIZES)
        assert result["expected_value"] == round(expected, 4)
        assert result["current_pozo"] == 60_000_000.0
        assert result["rollover_count"] == 4
        assert result["jackpot_probability"] == match_probability(6)

    def test_skip_when_pozo_too_small(self) -> None:
        result = ev_assess(500_000.0, rollover_count=0, mean_prizes=MEAN_PRIZES, stake=STAKE)
        assert result["ev_flag"] == "skip"
        assert result["expected_value"] < STAKE

    def test_break_even_pozo_stated_with_distance(self) -> None:
        """FR-011: plan states break-even pozo and current pozo's distance to it."""
        result = ev_assess(60_000_000.0, rollover_count=0, mean_prizes=MEAN_PRIZES, stake=STAKE)
        lower = lower_tier_expected_return(MEAN_PRIZES)
        break_even = (STAKE - lower) / match_probability(6)
        assert result["break_even_pozo"] == round(max(0.0, break_even), 2)
        assert result["pozo_distance_to_break_even"] == round(
            60_000_000.0 - result["break_even_pozo"], 2
        )

    def test_lower_tier_return_excludes_jackpot_mean(self) -> None:
        # Only tiers 3-5 contribute to the lower-tier return; the jackpot rides on the pozo.
        expected = (
            match_probability(3) * 40.0
            + match_probability(4) * 800.0
            + match_probability(5) * 20_000.0
        )
        assert lower_tier_expected_return(MEAN_PRIZES) == round(expected, 10)


class TestAbsentPozo:
    def test_skip_default_with_annotation(self) -> None:
        """FR-010: absent pozo → skip, annotated, rest of assessment still computed."""
        result = ev_assess(None, rollover_count=0, mean_prizes=MEAN_PRIZES, stake=STAKE)
        assert result["ev_flag"] == "skip"
        assert (
            result["annotation"]
            == POZO_UNAVAILABLE_ANNOTATION
            == "Pozo Millonario data unavailable"
        )
        assert result["expected_value"] is None
        assert result["break_even_pozo"] > 0  # break-even still computable

    def test_annotation_constant(self) -> None:
        assert POZO_UNAVAILABLE_ANNOTATION == "Pozo Millonario data unavailable"
