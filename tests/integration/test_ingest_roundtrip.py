"""T012: ingestion round trip over the recorded fixture page.

fixture HTML → store counts, idempotent re-run, gap recording with reason,
partial-draw rejection, regime detection.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from hunch.ingest import ingest_source
from hunch.store.store import Store

FIXTURE_PAGE = Path(__file__).parents[1] / "fixtures" / "results-page.html"


@pytest.fixture()
def store(tmp_path: Path) -> Store:
    return Store(tmp_path / "hunch.sqlite3")


def _ingest(store: Store) -> dict:
    return ingest_source(store, source=str(FIXTURE_PAGE))


class TestIngestRoundTrip:
    def test_first_run_ingests_all_available_draws(self, store: Store) -> None:
        result = _ingest(store)
        assert result["draws_ingested"] > 0
        # 60 fixture draws, draw 1040 cancelled → 59 rows, gap recorded
        assert store.count_draws() == result["draws_ingested"]
        assert result["validation"]["matched"] == result["validation"]["sampled"]
        assert result["validation"]["sampled"] > 0

    def test_second_run_is_idempotent(self, store: Store) -> None:
        _ingest(store)
        before = store.list_draws()
        result = _ingest(store)
        assert result["draws_ingested"] == 0
        assert store.list_draws() == before

    def test_gap_recorded_with_reason(self, store: Store) -> None:
        _ingest(store)
        gaps = {g.draw_number: g.reason for g in store.gaps()}
        assert 1040 in gaps
        assert gaps[1040]  # explicit reason string

    def test_regimes_detected_and_persisted(self, store: Store) -> None:
        result = _ingest(store)
        regimes = store.regimes()
        assert len(regimes) >= 2  # weekly cadence → two draws/week discontinuity
        assert result["regime_changes"]
        draws = store.list_draws()
        assert all(d.regime_id is not None for d in draws)

    def test_absent_optional_fields_explicitly_absent(self, store: Store) -> None:
        _ingest(store)
        draw = store.get_draw(1003)
        assert draw is not None
        assert draw.pozo_amount is None  # fixture draw 1003 has no pozo
        draw = store.get_draw(1012)
        assert draw is not None
        assert draw.prize_tiers == ()  # fixture draw 1012 has no prize tiers

    def test_partially_scraped_draw_never_stored(self, store: Store, tmp_path: Path) -> None:
        page = FIXTURE_PAGE.read_text()
        # Corrupt one draw row so its numbers are missing (partial scrape).
        broken = page.replace("<td>2, 9, 20, 25, 33, 41</td>", "<td>—</td>", 1)
        broken_path = tmp_path / "broken.html"
        broken_path.write_text(broken)
        result = ingest_source(store, source=str(broken_path))
        assert store.get_draw(1001) is None
        assert result["rejected"]
        assert any(r["draw_number"] == 1001 for r in result["rejected"])

    def test_database_uniqueness_still_enforced(self, store: Store) -> None:
        _ingest(store)
        # Direct duplicate insertion at the storage layer must still fail loudly.
        with pytest.raises(sqlite3.IntegrityError):
            from hunch.store.store import Draw

            store.insert_draw(
                Draw(
                    draw_number=1001,
                    draw_date=store.get_draw(1001).draw_date,
                    numbers=store.get_draw(1001).numbers,
                )
            )
