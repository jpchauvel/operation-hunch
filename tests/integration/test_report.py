"""T021: full report from the fixture store — both formats, byte-identical
re-runs (SC-006), under one minute (SC-003)."""

from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from hunch.ingest import ingest_source
from hunch.reports.render import build_report, render_markdown
from hunch.store.store import Store

FIXTURE_PAGE = Path(__file__).parents[1] / "fixtures" / "results-page.html"

SECTIONS = ["frequencies", "gaps", "spreads", "rollover", "payout", "uniformity"]


@pytest.fixture()
def store(tmp_path: Path) -> Store:
    store = Store(tmp_path / "hunch.sqlite3")
    ingest_source(store, source=str(FIXTURE_PAGE))
    return store


def test_report_contains_every_metric_section(store: Store) -> None:
    start = time.monotonic()
    report = build_report(store)
    elapsed = time.monotonic() - start
    for section in SECTIONS:
        assert section in report, f"missing metric section: {section}"
    assert elapsed < 60  # SC-003


def test_uniformity_verdict_always_present(store: Store) -> None:
    report = build_report(store)
    assert report["uniformity"]["verdict"] in {"deviation_found", "no_significant_deviation"}
    assert "p_value" in report["uniformity"]
    assert "statistic" in report["uniformity"]


def test_json_and_markdown_formats(store: Store) -> None:
    report = build_report(store)
    rendered = render_markdown(report)
    assert "# Statistical Report" in rendered
    assert "Uniformity" in rendered
    # JSON round trip keeps the same sections (used by --format json)
    assert set(SECTIONS) <= set(json.loads(json.dumps(report)).keys())


def test_identical_inputs_byte_identical_output(store: Store) -> None:
    """SC-006: re-running on identical inputs yields byte-identical output."""
    first = json.dumps(build_report(store), sort_keys=True)
    second = json.dumps(build_report(store), sort_keys=True)
    assert first == second
    assert render_markdown(build_report(store)) == render_markdown(build_report(store))


def test_report_filters_by_window(store: Store) -> None:
    from datetime import date

    full = build_report(store)
    scoped = build_report(store, from_date=date(2024, 6, 1))
    assert scoped["frequencies"]["draws_considered"] < full["frequencies"]["draws_considered"]


def test_report_on_empty_store_is_precondition_error(tmp_path: Path) -> None:
    from hunch.cli import PreconditionError

    store = Store(tmp_path / "empty.sqlite3")
    with pytest.raises(PreconditionError):
        build_report(store)
