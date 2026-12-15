"""US1 unit tests: MultiPlaySelection validation and analysis wiring (T004)."""

from __future__ import annotations

from pathlib import Path

import pytest

from hunch.ingest import ingest_source
from hunch.metrics.multiplay import analyze_multiplay
from hunch.store.store import Store
from hunch.strategy.selection import MultiPlaySelection

FIXTURE_PAGE = Path(__file__).parents[1] / "fixtures" / "results-page.html"


@pytest.fixture()
def store(tmp_path: Path) -> Store:
    store = Store(tmp_path / "hunch.sqlite3")
    ingest_source(store, source=str(FIXTURE_PAGE))
    return store


class TestSelectionValidation:
    """MultiPlaySelection.numbers constraints per data-model.md."""

    def test_valid_selection_sorts_numbers(self) -> None:
        sel = MultiPlaySelection(numbers=(44, 2, 23, 1, 51, 9, 30), source="user")
        assert sel.numbers == (1, 2, 9, 23, 30, 44, 51)

    def test_size_below_seven_rejected(self) -> None:
        with pytest.raises(ValueError, match="covers 7-15 numbers, got 6"):
            MultiPlaySelection(numbers=(1, 2, 3, 4, 5, 6), source="user")

    def test_size_above_fifteen_rejected(self) -> None:
        numbers = tuple(range(1, 17))
        with pytest.raises(ValueError, match="covers 7-15 numbers, got 16"):
            MultiPlaySelection(numbers=numbers, source="user")

    def test_duplicates_rejected(self) -> None:
        with pytest.raises(ValueError, match="duplicate numbers"):
            MultiPlaySelection(numbers=(2, 2, 3, 4, 5, 6, 7), source="user")

    def test_out_of_pool_rejected(self) -> None:
        with pytest.raises(ValueError, match="outside the pool"):
            MultiPlaySelection(numbers=(2, 3, 4, 5, 6, 54, 7), source="user")

    def test_provenance_is_preserved(self) -> None:
        sel = MultiPlaySelection(
            numbers=(3, 1, 2, 4, 5, 6, 7), source="user", strategy_id=None, model_id=None
        )
        assert sel.numbers == (1, 2, 3, 4, 5, 6, 7)  # sorted
        assert sel.source == "user"


class TestAnalysisWiring:
    def test_figures_match_analyze_multiplay(self, store: Store) -> None:
        selection = (2, 17, 21, 23, 25, 44, 49)
        expected = analyze_multiplay(store, selection)
        # the CLI must present the same math, not a reimplementation
        assert expected["cost"] == 21.0  # C(7,6)=7 plays x S/ 3.00
        assert expected["size"] == 7
        assert expected["draws_analyzed"] > 0
        assert expected["comparison_vs_simple"] == round(
            expected["multi_play_return"]
            - expected["simple_play_return_best"]
            - (expected["cost"] - expected["simple_play_cost"]),
            2,
        )


class TestDrawsAnalyzedCountsScoredDraws:
    """US1/AC1: 'draws analyzed' must count only draws actually scored (T021)."""

    def test_tierless_draws_excluded_from_count(self, store: Store) -> None:
        from datetime import date

        from hunch.store.store import Draw

        selection = (2, 17, 21, 23, 25, 44, 49)
        baseline = analyze_multiplay(store, selection)["draws_analyzed"]
        assert baseline == 56  # fixture has 59 draws, 3 without prize tiers

        # add one more draw without prize tiers (same regime as the fixture history)
        existing = store.list_draws()
        latest = max(d.draw_number for d in existing)
        store.insert_draw(
            Draw(
                draw_number=latest + 1,
                draw_date=date(2024, 9, 4),
                numbers=(1, 2, 3, 4, 5, 6),
                pozo_amount=1_000_000.0,
                prize_tiers=(),
                regime_id=existing[0].regime_id,
            )
        )
        result = analyze_multiplay(store, selection)
        assert result["draws_analyzed"] == baseline  # tier-less draw excluded
