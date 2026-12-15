"""T058/T059/T062: convergence fixes — bankroll knob semantics in compose_plan.

- stop_loss is evaluated against actual cumulative staking, never weekly_budget
- a stake above CHEAPEST_SIMPLE_PLAY is only applied when the current pozo
  exceeds break_even_pozo (FR-011)
- skip_on_low_ev suppresses recommendations on an EV `skip` flag (FR-018)
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from hunch.plan.compose import compose_plan
from hunch.store.store import Draw, PrizeTier, Store
from hunch.strategy.bankroll import CHEAPEST_SIMPLE_PLAY, StrategyConfiguration

TIER_PRIZES = (6, 1_000_000.0), (5, 20_000.0), (4, 800.0), (3, 40.0)
TIER_NAMES = {6: "Sena", 5: "Cinco", 4: "Cuatro", 3: "Tres"}


@pytest.fixture()
def store(tmp_path: Path) -> Store:
    s = Store(tmp_path / "knobs.sqlite3")
    s.upsert_regime("classic", 53, 2, date(2024, 1, 3))
    rng = np.random.Generator(np.random.PCG64(31))
    day = date(2024, 1, 3)
    tiers = tuple(PrizeTier(TIER_NAMES[m], 1, prize) for m, prize in TIER_PRIZES)
    for i in range(30):
        numbers = tuple(sorted(int(x) for x in rng.choice(np.arange(1, 54), size=6, replace=False)))
        s.insert_draw(
            Draw(
                draw_number=8000 + i,
                draw_date=day,
                numbers=numbers,
                pozo_amount=10_000_000.0,
                prize_tiers=tiers,
                regime_id=1,
            )
        )
        day += timedelta(days=3)
    return s


def _next_draw_date(store: Store) -> date:
    return max(d.draw_date for d in store.list_draws()) + timedelta(days=3)


class TestStopLossSemantics:
    def test_stop_loss_above_actual_staking_does_not_zero_the_plan(self, store: Store) -> None:
        """A stop-loss larger than what the plan stakes must not trigger early."""
        target = _next_draw_date(store)
        config = StrategyConfiguration(weekly_budget=30.0, stop_loss=30.0, skip_on_low_ev=False)
        plan = compose_plan(store, target, config, seed=7)
        # staked this period is 0 before the plan: stop-loss must not fire early
        assert len(plan["recommendations"]) == 6  # S/ 30 budget at S/ 5 per draw

    def test_stop_loss_at_or_below_cumulative_staking_stops(self, store: Store) -> None:
        """stop_loss caps total staking at the ceiling (FR-018): 15 already
        staked against a 30 stop-loss leaves room for exactly 3 plays of S/ 5."""
        target = _next_draw_date(store)
        config = StrategyConfiguration(weekly_budget=30.0, stop_loss=30.0, skip_on_low_ev=False)
        plan = compose_plan(store, target, config, seed=7, cumulative_staked=15.0)
        assert len(plan["recommendations"]) == 3
        assert sum(r["stake"] for r in plan["recommendations"]) == 15.0


class TestStakeAboveDefault:
    def test_large_stake_below_break_even_falls_back_to_default(self, store: Store) -> None:
        """pozo below break-even → applied stake is the default (FR-011)."""
        target = _next_draw_date(store)
        config = StrategyConfiguration(weekly_budget=30.0, per_draw_stake=15.0)
        plan = compose_plan(store, target, config, seed=7)
        ev = plan["ev_assessment"]
        assert ev["current_pozo"] < ev["break_even_pozo"]  # fixture pozo far below break-even
        for rec in plan["recommendations"]:
            assert rec["stake"] == CHEAPEST_SIMPLE_PLAY

    def test_large_stake_above_break_even_is_applied(self, store: Store) -> None:
        """pozo far above break-even → the explicit larger stake is honoured."""
        target = _next_draw_date(store)
        config = StrategyConfiguration(weekly_budget=300.0, per_draw_stake=15.0)
        plan = compose_plan(store, target, config, seed=7)
        for rec in plan["recommendations"]:
            assert rec["stake"] == 15.0


class TestSkipOnLowEv:
    def test_skip_flag_suppresses_recommendations_when_knob_enabled(self, store: Store) -> None:
        target = _next_draw_date(store)
        config = StrategyConfiguration(weekly_budget=30.0, skip_on_low_ev=True)
        plan = compose_plan(store, target, config, seed=7)
        assert plan["ev_flag"] == "skip"  # fixture pozo does not justify playing
        assert plan["recommendations"] == []
        assert plan["ev_assessment"]["break_even_pozo"] > 0  # assessment still delivered

    def test_skip_flag_keeps_recommendations_when_knob_disabled(self, store: Store) -> None:
        target = _next_draw_date(store)
        config = StrategyConfiguration(weekly_budget=30.0, skip_on_low_ev=False)
        plan = compose_plan(store, target, config, seed=7)
        assert plan["ev_flag"] == "skip"
        assert len(plan["recommendations"]) == 6  # knob disabled: budget-derived count kept
