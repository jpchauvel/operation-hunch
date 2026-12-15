"""T052: plan non-interference — Multi-Play analysis (FR-017).

A Play Plan's recommendations must be byte-identical whether or not Multi-Play
analysis results are available in the store/report.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pytest

from hunch.metrics.multiplay import analyze_multiplay
from hunch.plan.compose import compose_plan
from hunch.reports.render import build_report, render_markdown
from hunch.store.store import Draw, PrizeTier, Store
from hunch.strategy.bankroll import StrategyConfiguration

TIERS = (
    PrizeTier("Sena", 1, 1_000_000.0),
    PrizeTier("Cinco", 1, 20_000.0),
    PrizeTier("Cuatro", 1, 800.0),
    PrizeTier("Tres", 1, 40.0),
)


@pytest.fixture()
def stability_store(tmp_path: Path) -> Store:
    import numpy as np

    s = Store(tmp_path / "stability.sqlite3")
    s.upsert_regime("classic", 53, 2, date(2024, 1, 3))
    rng = np.random.Generator(np.random.PCG64(9))
    day = date(2024, 1, 3)
    for i in range(30):
        numbers = tuple(sorted(int(x) for x in rng.choice(np.arange(1, 54), size=6, replace=False)))
        s.insert_draw(
            Draw(
                draw_number=7000 + i,
                draw_date=day,
                numbers=numbers,
                pozo_amount=10_000_000.0,
                prize_tiers=TIERS,
                regime_id=1,
            )
        )
        day += timedelta(days=3)
    return s


def test_multiplay_analysis_does_not_alter_plan(stability_store: Store) -> None:
    target = max(d.draw_date for d in stability_store.list_draws()) + timedelta(days=3)

    plan_without = compose_plan(
        stability_store, target, StrategyConfiguration(weekly_budget=30.0), seed=7
    )
    canonical_without = json.dumps(plan_without, sort_keys=True)

    # Multi-Play analysis results become available (report-only computation).
    analysis = analyze_multiplay(stability_store, selection=(1, 2, 3, 4, 5, 6, 7, 8), stake=3.0)
    assert analysis["kind"] == "multi"

    plan_with = compose_plan(
        stability_store, target, StrategyConfiguration(weekly_budget=30.0), seed=7
    )
    canonical_with = json.dumps(plan_with, sort_keys=True)

    assert canonical_without == canonical_with  # recommendations unchanged (FR-017)
    assert not {"multiplay", "multi_play_return"} & set(plan_with)


def test_report_carries_multiplay_section(stability_store: Store) -> None:
    report = build_report(stability_store)
    assert report["multiplay"]["kind"] == "multi"
    assert "Multi-Play (report-only)" in render_markdown(report)
