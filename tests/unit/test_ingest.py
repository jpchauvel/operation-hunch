"""T011: normalizer unit tests.

Covers data-model.md `Draw.numbers` validation, explicit-absence semantics
(FR-002) for `boliyapa`/`si_o_si`/`pozo_amount`, and nullable prize tiers.
"""

from __future__ import annotations

from datetime import date

import pytest

from hunch.ingest.normalize import PartialDrawError, normalize_draw


def _raw(**overrides: str) -> dict[str, str]:
    row = {
        "draw_number": "1001",
        "draw_date": "2024-01-03",
        "numbers": "2, 9, 20, 25, 33, 41",
        "boliyapa": "49",
        "si_o_si": "33",
        "pozo_amount": "1,500,000.00",
        "prizes": "Sena: 0 x 500,000.00; Tres: 900 x 20.00",
    }
    row.update(overrides)
    return row


class TestNumbersValidation:
    def test_valid_numbers_normalized_sorted(self) -> None:
        draw = normalize_draw(_raw(), regime_id=1)
        assert draw.numbers == (2, 9, 20, 25, 33, 41)
        assert draw.draw_date == date(2024, 1, 3)

    def test_numbers_unsorted_input_sorted(self) -> None:
        draw = normalize_draw(_raw(numbers="41, 2, 33, 20, 25, 9"), regime_id=1)
        assert draw.numbers == (2, 9, 20, 25, 33, 41)

    def test_not_six_numbers_rejected(self) -> None:
        with pytest.raises(PartialDrawError, match="exactly 6"):
            normalize_draw(_raw(numbers="2, 9, 20, 25, 33"), regime_id=1)

    def test_duplicate_numbers_rejected(self) -> None:
        with pytest.raises(PartialDrawError, match="distinct"):
            normalize_draw(_raw(numbers="2, 9, 9, 25, 33, 41"), regime_id=1)

    def test_number_outside_pool_rejected(self) -> None:
        with pytest.raises(PartialDrawError, match="pool"):
            normalize_draw(_raw(numbers="2, 9, 20, 25, 33, 54"), regime_id=1)

    def test_missing_numbers_cell_rejected(self) -> None:
        with pytest.raises(PartialDrawError):
            normalize_draw(_raw(numbers="—"), regime_id=1)

    def test_missing_draw_number_rejected(self) -> None:
        with pytest.raises(PartialDrawError):
            normalize_draw(_raw(draw_number=""), regime_id=1)


class TestExplicitAbsence:
    """FR-002: unpublished fields stored as explicitly absent, never defaulted."""

    @pytest.mark.parametrize("field", ["boliyapa", "si_o_si", "pozo_amount"])
    def test_dash_means_absent(self, field: str) -> None:
        draw = normalize_draw(_raw(**{field: "—"}), regime_id=1)
        assert getattr(draw, field) is None

    @pytest.mark.parametrize("field", ["boliyapa", "si_o_si", "pozo_amount"])
    def test_empty_cell_means_absent(self, field: str) -> None:
        draw = normalize_draw(_raw(**{field: ""}), regime_id=1)
        assert getattr(draw, field) is None

    def test_absent_distinct_from_zero(self) -> None:
        draw = normalize_draw(_raw(pozo_amount="0.00"), regime_id=1)
        assert draw.pozo_amount == 0.0

    def test_money_with_thousands_separators_parsed(self) -> None:
        draw = normalize_draw(_raw(pozo_amount="13,624,585.63"), regime_id=1)
        assert draw.pozo_amount == 13_624_585.63


class TestPrizeTiers:
    def test_prize_tiers_parsed(self) -> None:
        draw = normalize_draw(_raw(), regime_id=1)
        tiers = draw.prize_tiers
        assert len(tiers) == 2
        assert tiers[0].tier_name == "Sena"
        assert tiers[0].winners == 0
        assert tiers[0].prize_amount == 500_000.0
        assert tiers[1].tier_name == "Tres"
        assert tiers[1].winners == 900
        assert tiers[1].prize_amount == 20.0

    def test_prize_tiers_nullable(self) -> None:
        """data-model.md Draw.prize_tiers: nullable when unpublished."""
        draw = normalize_draw(_raw(prizes="—"), regime_id=1)
        assert draw.prize_tiers == ()

    def test_partial_tier_values_nullable(self) -> None:
        draw = normalize_draw(_raw(prizes="Sena: — x 500,000.00; Cinco: 3 x —"), regime_id=1)
        assert draw.prize_tiers[0].winners is None
        assert draw.prize_tiers[0].prize_amount == 500_000.0
        assert draw.prize_tiers[1].winners == 3
        assert draw.prize_tiers[1].prize_amount is None
