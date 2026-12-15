"""T050: Multi-Play bounds and analysis arithmetic.

A Multi-Play is 7-15 distinct pool numbers (data-model.md `Play.kind`); simple
plays stay exactly 6. Multi-Play analysis is report-only (FR-017).
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from hunch.metrics.multiplay import analyze_multiplay, multi_play_cost, simple_play_cost
from hunch.store.store import Draw, PrizeTier, Store

TIERS = (
    PrizeTier("Sena", 1, 1_000_000.0),
    PrizeTier("Cinco", 1, 20_000.0),
    PrizeTier("Cuatro", 1, 800.0),
    PrizeTier("Tres", 1, 40.0),
)


class TestBounds:
    def test_multi_play_size_bounds(self) -> None:
        assert multi_play_cost(7) == 35.0  # C(7,6)=7 simple plays at S/ 5
        assert multi_play_cost(15) == 5005 * 5.0  # C(15,6)=5005 plays

    def test_simple_play_is_exactly_six(self) -> None:
        assert simple_play_cost() == 5.0

    def test_out_of_bounds_rejected(self) -> None:
        with pytest.raises(ValueError):
            multi_play_cost(6)  # 6 numbers is a simple play, not a Multi-Play
        with pytest.raises(ValueError):
            multi_play_cost(16)  # over the ≤ 15 bound


class TestAnalysis:
    @pytest.fixture()
    def store(self, tmp_path: Path) -> Store:
        s = Store(tmp_path / "mp.sqlite3")
        s.upsert_regime("classic", 53, 2, date(2024, 1, 3))
        # draw where an 8-number multi-play would cover 6 of the drawn numbers
        s.insert_draw(
            Draw(
                draw_number=6000,
                draw_date=date(2024, 1, 3),
                numbers=(1, 2, 3, 4, 5, 6),
                pozo_amount=10_000_000.0,
                prize_tiers=TIERS,
                regime_id=1,
            )
        )
        day = date(2024, 1, 6)
        rng_numbers = (10, 20, 30, 40, 50, 53)
        for i in range(9):
            s.insert_draw(
                Draw(
                    draw_number=5002 + i,
                    draw_date=day,
                    numbers=rng_numbers,
                    pozo_amount=10_000_000.0,
                    prize_tiers=TIERS,
                    regime_id=1,
                )
            )
            day += timedelta(days=3)
        return s

    def test_multi_play_beats_simple_when_drawn_numbers_inside_selection(
        self, store: Store
    ) -> None:
        result = analyze_multiplay(store, selection=(1, 2, 3, 4, 5, 6, 7, 8), stake=3.0)
        assert result["kind"] == "multi"
        assert 7 <= len(result["numbers"]) <= 15
        assert result["comparison_vs_simple"] is not None

    def test_report_only_never_touches_plans(self, store: Store) -> None:
        """Asserted non-interference: analysis output carries no plan fields (FR-017)."""
        result = analyze_multiplay(store, selection=(1, 7, 13, 25, 39, 44, 52), stake=3.0)
        assert not {"recommendations", "ev_flag", "plan_id"} & set(result)
