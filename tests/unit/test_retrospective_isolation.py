"""T060: retrospective plans use only data preceding the target draw.

No peeking: mean tier prizes for a retrospective plan must come exclusively
from draws before the target date (spec Edge Case).
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np

from hunch.plan.compose import compose_plan, mean_tier_prizes
from hunch.store.store import Draw, PrizeTier, Store
from hunch.strategy.bankroll import StrategyConfiguration
from hunch.strategy.ev import ev_assess


def _build_store(tmp_path: Path) -> Store:
    s = Store(tmp_path / "retro.sqlite3")
    s.upsert_regime("classic", 53, 2, date(2024, 1, 3))
    rng = np.random.Generator(np.random.PCG64(17))
    day = date(2024, 1, 3)
    # early draws carry tiny Tres prizes; later draws carry huge ones — a
    # retrospective plan for a mid-history draw must not see the later prizes
    for i in range(24):
        prize = 10.0 if i < 15 else 50_000.0
        tiers = (
            PrizeTier("Sena", 1, 1_000_000.0),
            PrizeTier("Cinco", 1, 20_000.0),
            PrizeTier("Cuatro", 1, 800.0),
            PrizeTier("Tres", 1, prize),
        )
        numbers = tuple(sorted(int(x) for x in rng.choice(np.arange(1, 54), size=6, replace=False)))
        s.insert_draw(
            Draw(
                draw_number=9000 + i,
                draw_date=day,
                numbers=numbers,
                pozo_amount=10.0,
                prize_tiers=tiers,
                regime_id=1,
            )
        )
        day += timedelta(days=3)
    return s


def test_retrospective_plan_uses_only_prior_prize_data(tmp_path: Path) -> None:
    store = _build_store(tmp_path)
    draws = sorted(store.list_draws(), key=lambda d: d.draw_number)
    target = draws[19].draw_date  # mid-history draw

    plan = compose_plan(
        store,
        target,
        StrategyConfiguration(weekly_budget=30.0, skip_on_low_ev=False),
        seed=7,
        allow_retrospective=True,
    )

    prior = [d for d in draws if d.draw_date < target]
    expected = ev_assess(10.0, 0, mean_tier_prizes(prior), 3.0)
    assert (
        plan["ev_assessment"]["lower_tier_expected_return"]
        == expected["lower_tier_expected_return"]
    )

    # the full history (including future draws) would produce a different value
    full = ev_assess(10.0, 0, mean_tier_prizes(store.list_draws()), 3.0)
    assert plan["ev_assessment"]["lower_tier_expected_return"] != full["lower_tier_expected_return"]
