"""T045: Play Log integration — add/list/settle/performance lifecycle.

Settlement requires the ingested official result (exit 3 = PreconditionError);
`realized` stays null until settled (data-model.md PlayLogEntry).
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pytest

from hunch.errors import PreconditionError
from hunch.playlog.performance import performance_summary
from hunch.playlog.store import PlayLogStore
from hunch.store.store import Draw, PrizeTier, Store

TIER_PRIZES = {6: 1_000_000.0, 5: 20_000.0, 4: 800.0, 3: 40.0}
TIER_NAMES = {6: "Sena", 5: "Cinco", 4: "Cuatro", 3: "Tres"}


@pytest.fixture()
def store(tmp_path: Path) -> Store:
    s = Store(tmp_path / "log.sqlite3")
    s.upsert_regime("classic", 53, 2, date(2024, 1, 3))
    day = date(2024, 1, 3)
    tiers = tuple(PrizeTier(TIER_NAMES[m], 1, TIER_PRIZES[m]) for m in (6, 5, 4, 3))
    # draw 5000: numbers 1-6; draw 5001: numbers 7-12
    s.insert_draw(
        Draw(
            draw_number=5000,
            draw_date=day,
            numbers=(1, 2, 3, 4, 5, 6),
            pozo_amount=10_000_000.0,
            prize_tiers=tiers,
            regime_id=1,
        )
    )
    s.insert_draw(
        Draw(
            draw_number=5001,
            draw_date=day + timedelta(days=3),
            numbers=(7, 8, 9, 10, 11, 12),
            pozo_amount=10_000_000.0,
            prize_tiers=tiers,
            regime_id=1,
        )
    )
    return s


def test_add_and_list_play(store: Store) -> None:

    log = PlayLogStore(store)
    entry_id = log.add(
        draw_number=5000,
        numbers=(1, 2, 3, 4, 5, 6),
        stake=3.0,
        purchased_at=date(2024, 1, 2),
        plan_ref=None,
        source="human",
    )
    entries = log.list_entries()
    assert len(entries) == 1
    assert entries[0]["entry_id"] == entry_id
    assert entries[0]["numbers"] == [1, 2, 3, 4, 5, 6]
    assert entries[0]["stake"] == 3.0
    assert entries[0]["realized"] is None  # lifecycle: recorded, not settled
    assert entries[0]["status"] == "recorded"


def test_list_filter_by_draw(store: Store) -> None:

    log = PlayLogStore(store)
    log.add(5000, (1, 2, 3, 4, 5, 6), 3.0, date(2024, 1, 2))
    log.add(5001, (7, 8, 9, 10, 11, 12), 3.0, date(2024, 1, 5))
    assert len(log.list_entries()) == 2
    assert [e["entry_id"] for e in log.list_entries(draw_number=5000)]


def test_settle_requires_ingested_result(store: Store) -> None:

    log = PlayLogStore(store)
    log.add(5099, (1, 2, 3, 4, 5, 6), 3.0, date(2024, 1, 2))
    with pytest.raises(PreconditionError):
        log.settle(draw_number=5099)  # official result not in store → exit 3


def test_settle_populates_realized(store: Store) -> None:

    log = PlayLogStore(store)
    log.add(5000, (1, 2, 3, 14, 25, 36), 3.0, date(2024, 1, 2))  # 3 matches → Tres
    log.add(5000, (1, 2, 3, 4, 5, 6), 3.0, date(2024, 1, 2))  # 6 matches → Sena
    log.settle(draw_number=5000)
    entries = {tuple(e["numbers"]): e for e in log.list_entries(draw_number=5000)}
    tres = entries[(1, 2, 3, 14, 25, 36)]
    sena = entries[(1, 2, 3, 4, 5, 6)]
    assert tres["status"] == "settled"
    assert tres["realized"] == {"matches": 3, "tier": "Tres", "prize": 40.0}
    assert sena["realized"] == {"matches": 6, "tier": "Sena", "prize": 1_000_000.0}
    # settled entries are idempotent: re-settle does not double-count
    log.settle(draw_number=5000)
    assert len(log.list_entries(draw_number=5000)) == 2


def test_performance_summary(store: Store) -> None:

    log = PlayLogStore(store)
    log.add(5000, (1, 2, 3, 14, 25, 36), 3.0, date(2024, 1, 2))
    log.add(5001, (50, 51, 52, 53, 1, 2), 3.0, date(2024, 1, 5))
    log.settle(draw_number=5000)
    summary = performance_summary(store, theoretical_ev=-2.4)
    assert summary["cumulative_staked"] == 6.0
    assert summary["realized_return"] == 40.0  # only the settled Tres win
    assert summary["pending_entries"] == 1
    assert "variance_vs_theoretical_ev" in summary


def test_performance_reports_variance_vs_plan(store: Store) -> None:
    """FR-014 / US5-AC1: performance is measured versus the Play Plan too."""
    store.save_play_plan(
        {
            "plan_id": "PP-2024-01-06-42",
            "draw_number": 5001,
            "created_at": "2024-01-05T00:00:00+00:00",
            "ev_flag": "play",
            "ev_assessment": {"expected_value": 10.0},
            "seed": 42,
            "recommendations": [{"numbers": [50, 51, 52, 53, 1, 2], "stake": 3.0}],
            "models_consulted": [],
            "retrospective": False,
        }
    )
    log = PlayLogStore(store)
    log.add(5001, (50, 51, 52, 53, 1, 2), 3.0, date(2024, 1, 5), plan_ref="PP-2024-01-06-42")
    log.settle(draw_number=5001)  # play matches 7-12 draw by 2 → no prize
    summary = performance_summary(store, theoretical_ev=-2.4)
    # plan expected a prize of 10.00 per play (ev_assessment.expected_value);
    # realized 0.00 -> variance vs plan = 0 - 10 = -10
    assert summary["variance_vs_plan"] == -10.0
    assert summary["plays_with_plan"] == 1


def test_cli_performance_human_output_includes_plan_comparison(
    store: Store,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """T064 (FR-014): the human-readable `log performance` output also reports
    the comparison versus the Play Plan, not only versus theoretical EV."""
    store.save_play_plan(
        {
            "plan_id": "PP-2024-01-06-42",
            "draw_number": 5001,
            "created_at": "2024-01-05T00:00:00+00:00",
            "ev_flag": "play",
            "ev_assessment": {"expected_value": 10.0},
            "seed": 42,
            "recommendations": [{"numbers": [50, 51, 52, 53, 1, 2], "stake": 3.0}],
            "models_consulted": [],
            "retrospective": False,
        }
    )
    log = PlayLogStore(store)
    log.add(5001, (50, 51, 52, 53, 1, 2), 3.0, date(2024, 1, 5), plan_ref="PP-2024-01-06-42")
    log.settle(draw_number=5001)

    monkeypatch.setenv("HUNCH_DB", str(tmp_path / "log.sqlite3"))
    from hunch.cli import main

    assert main(["log", "performance"]) == 0
    out = capsys.readouterr().out
    assert "plays with plan:" in out
    assert "plan-expected prize:" in out
    assert "variance vs plan:    S/ -10.00" in out
    assert "variance vs theory:" in out
