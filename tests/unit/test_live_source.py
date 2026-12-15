"""T065/T066/T067: live per-draw-page source adapter (tinkaresultados.com).

The pinned single-table source is dead (JS-rendered SPA); the live archive is
an index page enumerating per-draw detail pages. Fixtures under
tests/fixtures/live/ are captured live server-rendered HTML.
"""

from __future__ import annotations

from pathlib import Path

from hunch.ingest.normalize import normalize_draw
from hunch.ingest.scraper import (
    DEFAULT_SOURCE_URL,
    parse_draw_index,
    parse_draw_page,
)
from hunch.store.store import Store

FIXTURES = Path(__file__).parent.parent / "fixtures" / "live"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class TestParseDrawIndex:
    def test_index_enumerates_draw_pages(self) -> None:
        links = parse_draw_index(_fixture("index.html"))
        assert len(links) == 30
        assert "/sorteos-historicos/jugada-1359-del-13-12-2026" in links
        assert all("jugada-" in link for link in links)

    def test_index_without_links_returns_empty(self) -> None:
        assert parse_draw_index("<html><body><p>no results</p></body></html>") == []


class TestParseDrawPage:
    def test_extracts_full_draw_row(self) -> None:
        row = parse_draw_page(_fixture("draw-1359.html"))
        assert row["draw_number"] == "1359"
        assert row["draw_date"] == "2026-12-13"
        assert row["numbers"] == "28,43,02,04,22,33"
        assert row["boliyapa"] == "51"
        # the live source publishes a 3-ball "Sí o sí" combo; the schema's
        # single-int field cannot represent it → explicitly absent (FR-002)
        assert row["si_o_si"] == "—"
        assert row["pozo_amount"] == "13329424"

    def test_prizes_use_canonical_names_plus_boliyapa_variants(self) -> None:
        row = parse_draw_page(_fixture("draw-1359.html"))
        # parse via the normalizer's prize parser
        from hunch.ingest.normalize import parse_prize_tiers

        parsed = {t[0]: (t[1], t[2]) for t in parse_prize_tiers(row["prizes"])}
        assert parsed["Sena"] == (0, 13329424.0)
        assert parsed["Cinco"] == (9, 5000.0)
        assert parsed["Cinco Boliyapa"] == (0, 100000.0)
        assert parsed["Cuatro"] == (448, 100.0)
        assert parsed["Tres"] == (8566, 10.0)
        assert parsed["Tres Boliyapa"] == (358, 50.0)
        # the "Sí o Sí" product row is a separate game, not a Tinka tier
        assert "Sí o Sí" not in parsed

    def test_normalizer_accepts_the_row(self) -> None:
        row = parse_draw_page(_fixture("draw-1355.html"))
        draw = normalize_draw(row)
        assert draw.draw_number == 1355
        assert draw.draw_date.isoformat() == "2026-11-29"
        assert len(draw.numbers) == 6
        assert draw.boliyapa is not None
        assert draw.pozo_amount is not None and draw.pozo_amount > 0
        assert draw.prize_tiers

    def test_detail_page_without_numbers_is_rejected(self) -> None:
        row = parse_draw_page(_fixture("index.html"))
        assert row is None


class TestIngestCrawl:
    def test_crawl_ingests_detail_pages(self, tmp_path, monkeypatch) -> None:
        from hunch.ingest import ingest_source

        base = "https://www.tinkaresultados.com/sorteos-historicos"
        index_html = (
            "<html><body>"
            f'<a href="{base}/jugada-1359-del-13-12-2026">Sorteo 1359</a>'
            f'<a href="{base}/jugada-1358-del-9-12-2026">Sorteo 1358</a>'
            "</body></html>"
        )
        pages = {
            base: index_html,
            f"{base}/jugada-1359-del-13-12-2026": _fixture("draw-1359.html"),
            f"{base}/jugada-1358-del-9-12-2026": _fixture("draw-1355.html"),
        }
        monkeypatch.setattr("hunch.ingest.fetch_source", lambda url: pages[url])
        store = Store(tmp_path / "live.sqlite3")
        result = ingest_source(store, source=base)
        assert result["draws_ingested"] == 2
        assert result["validation"]["sampled"] == 2
        assert result["validation"]["matched"] == 2
        assert result["warnings"] == []
        # idempotent re-run
        assert ingest_source(store, source=base)["draws_ingested"] == 0

    def test_unparseable_source_is_disclosed_loudly(self, tmp_path, monkeypatch, capsys) -> None:
        from hunch.ingest import ingest_source

        monkeypatch.setattr(
            "hunch.ingest.fetch_source",
            lambda url: "<html><body>no results here</body></html>",
        )
        store = Store(tmp_path / "empty.sqlite3")
        result = ingest_source(store, source="https://example.com/results")
        assert result["draws_ingested"] == 0
        assert any("no parseable rows" in w for w in result["warnings"])

        # T067: the CLI surfaces the warning in human output too
        from hunch.cli import main

        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "empty.sqlite3"))
        monkeypatch.setattr(
            "hunch.ingest.fetch_source",
            lambda url: "<html><body>no results here</body></html>",
        )
        assert main(["ingest", "--source-url", "https://example.com/results"]) == 0
        assert "warning: source produced no parseable rows" in capsys.readouterr().out


def test_default_source_points_at_live_archive() -> None:
    assert DEFAULT_SOURCE_URL == "https://www.tinkaresultados.com/sorteos-historicos"
