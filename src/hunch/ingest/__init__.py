"""Ingestion orchestrator: fetch → parse → normalize → regimes → write → validate.

Idempotent (FR-005): re-running against an unchanged source stores nothing new.
A partially scraped draw is never stored; validation requires a 100% spot-check
match (FR-004) or the caller exits 3. A reachable source that yields zero
parseable rows is disclosed loudly (T067) so a structure change cannot
masquerade as "already up to date".
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import urljoin

from hunch.ingest.normalize import PartialDrawError, normalize_draw
from hunch.ingest.regimes import detect_regimes
from hunch.ingest.scraper import (
    DEFAULT_SOURCE_URL,
    fetch_source,
    parse_draw_index,
    parse_draw_page,
    parse_results_page,
)
from hunch.ingest.validate import DEFAULT_SAMPLE_SIZE, validate_spot_check
from hunch.ingest.writer import assign_regime_ids, ensure_regimes, record_source_gaps, write_draws
from hunch.store.store import Store

NO_ROWS_WARNING = "source produced no parseable rows - structure may have changed"


def _resolve_link(source: str, href: str) -> str:
    """Resolve a detail-page href against the fetched source location."""
    if source.startswith(("http://", "https://")):
        return urljoin(source, href)
    base = Path(source).parent
    return str(base / href.lstrip("/"))


def _collect_rows(source: str, page_text: str) -> tuple[list[dict[str, str]], list[str]]:
    """Rows from one page — single-table directly, or by crawling the
    per-draw detail pages an index enumerates. Second value is the warnings."""
    rows = parse_results_page(page_text)
    if rows:
        return rows, []
    links = parse_draw_index(page_text)
    if not links:
        return [], [NO_ROWS_WARNING]
    rows = []
    for href in links:
        detail = fetch_source(_resolve_link(source, href))
        row = parse_draw_page(detail)
        if row is not None:
            rows.append(row)
    if not rows:
        return [], [NO_ROWS_WARNING]
    return rows, []


def ingest_source(
    store: Store,
    source: str | None = None,
    from_scratch: bool = False,
    sample_size: int = DEFAULT_SAMPLE_SIZE,
) -> dict[str, Any]:
    if from_scratch:
        store.wipe_draws()

    resolved_source = source or DEFAULT_SOURCE_URL
    page_text = fetch_source(resolved_source)
    rows, warnings = _collect_rows(resolved_source, page_text)

    normalized = []
    rejected: list[dict[str, Any]] = []
    for row in rows:
        try:
            normalized.append(normalize_draw(row))
        except (PartialDrawError, ValueError) as exc:
            raw_number = row.get("draw_number", "")
            try:
                number: int | None = int(raw_number)
            except ValueError:
                number = None
            rejected.append({"draw_number": number, "reason": str(exc)})

    regime_changes = ensure_regimes(store, detect_regimes(normalized))
    with_regime = assign_regime_ids(store, normalized)

    draws_ingested = write_draws(store, with_regime)
    gaps = record_source_gaps(store, [d.draw_number for d in normalized])
    validation = validate_spot_check(store, rows, sample_size)

    return {
        "draws_ingested": draws_ingested,
        "gaps": gaps,
        "validation": validation,
        "regime_changes": regime_changes,
        "rejected": rejected,
        "warnings": warnings,
    }
