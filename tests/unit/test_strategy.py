"""T029: split-risk rules and bankroll knobs (FR-011, FR-012, FR-018)."""

from __future__ import annotations

import pytest

from hunch.strategy.bankroll import (
    CHEAPEST_SIMPLE_PLAY,
    StrategyConfiguration,
    recommendation_count,
    resolve_stake,
    stake_above_default_allowed,
    stop_loss_reached,
)
from hunch.strategy.patterns import (
    FAMOUS_PATTERNS,
    PATTERN_LIST_VERSION,
    has_arithmetic_progression,
    has_consecutive_run,
    matches_famous_pattern,
)
from hunch.strategy.split_risk import evaluate_play, is_compliant, split_risk_note


class TestSplitRiskRules:
    @pytest.mark.parametrize(
        "numbers",
        [
            (1, 2, 3, 20, 40, 50),  # 3 consecutive
            (10, 11, 12, 30, 44, 52),  # 3 consecutive
        ],
    )
    def test_consecutive_run_detected(self, numbers: tuple[int, ...]) -> None:
        assert has_consecutive_run(numbers)
        assert "consecutive" in " ".join(evaluate_play(numbers))

    @pytest.mark.parametrize(
        "numbers",
        [
            (2, 4, 6, 8, 20, 50),  # arithmetic step 2
            (5, 15, 25, 35, 40, 52),  # arithmetic step 10
            (1, 4, 7, 10, 30, 50),  # arithmetic step 3
        ],
    )
    def test_arithmetic_progression_detected(self, numbers: tuple[int, ...]) -> None:
        assert has_arithmetic_progression(numbers)

    @pytest.mark.parametrize(
        "numbers",
        [
            (1, 2, 4, 20, 40, 50),
            (3, 5, 11, 40, 44, 52),
        ],
    )
    def test_incomplete_progressions_allowed(self, numbers: tuple[int, ...]) -> None:
        assert not has_arithmetic_progression(numbers)

    @pytest.mark.parametrize("pattern", FAMOUS_PATTERNS)
    def test_famous_patterns_detected(self, pattern: tuple[int, ...]) -> None:
        assert matches_famous_pattern(tuple(sorted(pattern)))

    def test_all_low_play_rejected(self) -> None:
        """FR-012: no Play entirely within 1-31."""
        violations = evaluate_play((1, 5, 10, 15, 20, 25))
        assert any("1-31" in v for v in violations)
        assert not is_compliant((1, 5, 10, 15, 20, 25))

    def test_compliant_play_has_no_violations(self) -> None:
        numbers = (2, 13, 27, 38, 44, 52)
        assert is_compliant(numbers)
        assert evaluate_play(numbers) == []

    def test_split_risk_note_labels_heuristic(self) -> None:
        note = split_risk_note((2, 13, 27, 38, 44, 52))
        assert "heuristic" in note.lower()

    def test_pattern_list_is_versioned(self) -> None:
        assert PATTERN_LIST_VERSION
        assert len(FAMOUS_PATTERNS) == 4


class TestBankrollKnobs:
    def test_default_stake_is_cheapest_simple_play(self) -> None:
        """FR-018: default per-draw stake = cheapest simple Play."""
        config = StrategyConfiguration(weekly_budget=30.0)
        assert resolve_stake(config) == CHEAPEST_SIMPLE_PLAY

    def test_explicit_stake_honored(self) -> None:
        config = StrategyConfiguration(weekly_budget=30.0, per_draw_stake=6.0)
        assert resolve_stake(config) == 6.0

    def test_recommendation_count_from_budget(self) -> None:
        config = StrategyConfiguration(weekly_budget=30.0)
        count, source = recommendation_count(config)
        assert count == 6  # S/ 30 weekly budget at S/ 5 per draw
        assert source == "budget"

    def test_explicit_play_count_override(self) -> None:
        config = StrategyConfiguration(weekly_budget=30.0)
        count, source = recommendation_count(config, explicit_plays=2)
        assert count == 2
        assert source == "explicit"

    def test_stop_loss(self) -> None:
        config = StrategyConfiguration(weekly_budget=30.0, stop_loss=15.0)
        assert stop_loss_reached(config, cumulative_staked=15.0)
        assert not stop_loss_reached(config, cumulative_staked=12.0)

    def test_larger_stake_only_above_break_even_pozo(self) -> None:
        """FR-011: stake above default only when pozo exceeds break-even level."""
        break_even = 100.0
        assert stake_above_default_allowed(current_pozo=150.0, break_even_pozo=break_even)
        assert not stake_above_default_allowed(current_pozo=50.0, break_even_pozo=break_even)
        assert not stake_above_default_allowed(current_pozo=None, break_even_pozo=break_even)
