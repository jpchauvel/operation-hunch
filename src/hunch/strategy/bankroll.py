"""Bankroll policy (FR-011, FR-018): weekly budget, per-draw stake, stop-loss,
EV-driven skips. The default per-draw stake is the cheapest simple Play; a
larger stake is only justified when the current pozo exceeds the break-even
pozo level.
"""

from __future__ import annotations

from dataclasses import dataclass

CHEAPEST_SIMPLE_PLAY = 5.0  # S/ 5.00 — cheapest simple Tinka Play (official price)


@dataclass(frozen=True)
class StrategyConfiguration:
    """Bankroll knobs (data-model.md `StrategyConfiguration`, FR-018)."""

    weekly_budget: float
    per_draw_stake: float | None = None
    stop_loss: float | None = None
    skip_on_low_ev: bool = True


def resolve_stake(config: StrategyConfiguration) -> float:
    """Effective per-draw stake; defaults to the cheapest simple Play (FR-018)."""
    return config.per_draw_stake if config.per_draw_stake is not None else CHEAPEST_SIMPLE_PLAY


def recommendation_count(
    config: StrategyConfiguration, explicit_plays: int | None = None
) -> tuple[int, str]:
    """Derive the number of recommendations from budget / stake (FR-011).

    An explicit count override is recorded with source "explicit".
    """
    if explicit_plays is not None:
        return explicit_plays, "explicit"
    stake = resolve_stake(config)
    return int(config.weekly_budget // stake), "budget"


def stake_above_default_allowed(current_pozo: float | None, break_even_pozo: float) -> bool:
    """A stake larger than the default is justified only when the current pozo
    exceeds the computed break-even pozo level (FR-011)."""
    if current_pozo is None:
        return False
    return current_pozo > break_even_pozo


def stop_loss_reached(config: StrategyConfiguration, cumulative_staked: float) -> bool:
    """FR-018: stop-loss knob — stop recommending once cumulative staking
    reaches the configured ceiling."""
    return config.stop_loss is not None and cumulative_staked >= config.stop_loss
