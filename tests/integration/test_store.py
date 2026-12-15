"""T010: store round trip — absent optional fields preserved as explicitly absent,
regime rows persisted, unique draw_number enforced."""

from __future__ import annotations

import sqlite3
from datetime import date

import pytest

from hunch.store.store import Draw, PrizeTier, Regime, Store


@pytest.fixture()
def store() -> Store:
    return Store(":memory:")


def _draw(draw_number: int, regime_id: int = 1, **overrides: object) -> Draw:
    defaults: dict = {
        "draw_number": draw_number,
        "draw_date": date(2024, 1, 3),
        "numbers": (2, 9, 20, 25, 33, 41),
        "boliyapa": 49,
        "si_o_si": 33,
        "pozo_amount": 1_500_000.0,
        "prize_tiers": (PrizeTier("Sena", 0, 500_000.0), PrizeTier("Tres", 900, 20.0)),
        "regime_id": regime_id,
    }
    defaults.update(overrides)
    return Draw(**defaults)


class TestRegimes:
    def test_regime_round_trip(self, store: Store) -> None:
        regime_id = store.upsert_regime(
            name="classic",
            pool_size=53,
            draws_per_week=1,
            effective_from=date(2024, 1, 3),
            effective_to=date(2024, 2, 21),
        )
        regimes = store.regimes()
        assert regimes == [
            Regime(
                regime_id=regime_id,
                name="classic",
                pool_size=53,
                draws_per_week=1,
                effective_from=date(2024, 1, 3),
                effective_to=date(2024, 2, 21),
            )
        ]


class TestDrawRoundTrip:
    def test_full_draw_preserved(self, store: Store) -> None:
        regime_id = store.upsert_regime("classic", 53, 1, date(2024, 1, 3))
        draw = _draw(1001, regime_id)
        store.insert_draw(draw)
        loaded = store.get_draw(1001)
        assert loaded is not None
        assert loaded.draw_number == draw.draw_number
        assert loaded.draw_date == draw.draw_date
        assert loaded.numbers == draw.numbers
        assert loaded.boliyapa == draw.boliyapa
        assert loaded.si_o_si == draw.si_o_si
        assert loaded.pozo_amount == draw.pozo_amount
        assert loaded.prize_tiers == draw.prize_tiers
        assert loaded.regime_id == draw.regime_id
        assert loaded.ingested_at  # provenance recorded

    def test_absent_optional_fields_stay_explicitly_absent(self, store: Store) -> None:
        """FR-002: unpublished fields are None — never guessed, defaulted, or imputed."""
        regime_id = store.upsert_regime("classic", 53, 1, date(2024, 1, 3))
        draw = _draw(1002, regime_id, boliyapa=None, si_o_si=None, pozo_amount=None, prize_tiers=())
        store.insert_draw(draw)
        loaded = store.get_draw(1002)
        assert loaded is not None
        assert loaded.boliyapa is None
        assert loaded.si_o_si is None
        assert loaded.pozo_amount is None
        assert loaded.prize_tiers == ()

    def test_null_distinct_from_zero(self, store: Store) -> None:
        regime_id = store.upsert_regime("classic", 53, 1, date(2024, 1, 3))
        draw = _draw(1003, regime_id, pozo_amount=0.0, boliyapa=None)
        store.insert_draw(draw)
        loaded = store.get_draw(1003)
        assert loaded is not None
        assert loaded.pozo_amount == 0.0
        assert loaded.boliyapa is None

    def test_unique_draw_number_enforced(self, store: Store) -> None:
        regime_id = store.upsert_regime("classic", 53, 1, date(2024, 1, 3))
        store.insert_draw(_draw(1001, regime_id))
        with pytest.raises(sqlite3.IntegrityError):
            store.insert_draw(_draw(1001, regime_id, draw_date=date(2024, 1, 10)))

    def test_insert_if_absent_is_idempotent(self, store: Store) -> None:
        regime_id = store.upsert_regime("classic", 53, 1, date(2024, 1, 3))
        assert store.insert_draw_if_absent(_draw(1001, regime_id)) is True
        assert store.insert_draw_if_absent(_draw(1001, regime_id)) is False
        assert store.count_draws() == 1

    def test_list_draws_ordered_and_filtered(self, store: Store) -> None:
        regime_id = store.upsert_regime("classic", 53, 1, date(2024, 1, 3))
        for n, day in ((1, date(2024, 1, 3)), (2, date(2024, 1, 10)), (3, date(2024, 1, 17))):
            store.insert_draw(_draw(1000 + n, regime_id, draw_date=day))
        assert [d.draw_number for d in store.list_draws()] == [1001, 1002, 1003]
        assert [d.draw_number for d in store.list_draws(from_date=date(2024, 1, 10))] == [
            1002,
            1003,
        ]
        assert [d.draw_number for d in store.list_draws(to_date=date(2024, 1, 10))] == [1001, 1002]
        assert [d.draw_number for d in store.list_draws(regime_id=regime_id)] == [1001, 1002, 1003]
        assert store.list_draws(regime_id=9999) == []

    def test_invalid_numbers_rejected(self, store: Store) -> None:
        regime_id = store.upsert_regime("classic", 53, 1, date(2024, 1, 3))
        with pytest.raises(ValueError, match="distinct"):
            store.insert_draw(_draw(1001, regime_id, numbers=(2, 9, 9, 25, 33, 41)))
        with pytest.raises(ValueError, match="outside pool"):
            store.insert_draw(_draw(1002, regime_id, numbers=(1, 2, 3, 4, 5, 54)))
        with pytest.raises(ValueError, match="exactly 6"):
            store.insert_draw(_draw(1003, regime_id, numbers=(1, 2, 3, 4, 5)))


class TestGaps:
    def test_gap_recorded_with_reason(self, store: Store) -> None:
        store.record_gap(1040, "draw not present in official source")
        (gap,) = store.gaps()
        assert gap.draw_number == 1040
        assert gap.reason == "draw not present in official source"
        assert gap.recorded_at  # provenance recorded
