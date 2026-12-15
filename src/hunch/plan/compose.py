"""Play Plan composition (FR-010/011/012/013, data-model.md `PlayPlan`).

Immutable per-Draw deliverable: EV-Timing flag, budget-derived recommendations
honouring the split-risk heuristic, traceability map, and Gate-passed model
contributions only (FR-008). Same inputs + seed → byte-identical plan (SC-006).
"""

from __future__ import annotations

from datetime import date
from typing import Any

import numpy as np

from hunch.errors import HunchError, PreconditionError
from hunch.llm import client as llm_client
from hunch.metrics.rollover import rollover_history
from hunch.rng import make_rng
from hunch.store.store import POOL_SIZE, Draw, Store, utcnow
from hunch.strategy.bankroll import (
    CHEAPEST_SIMPLE_PLAY,
    StrategyConfiguration,
    recommendation_count,
    resolve_stake,
    stake_above_default_allowed,
    stop_loss_reached,
)
from hunch.strategy.ev import ev_assess
from hunch.strategy.split_risk import is_compliant, split_risk_note

TIER_MATCHES = {"Sena": 6, "Cinco": 5, "Cuatro": 4, "Tres": 3}


def mean_tier_prizes(draws: list[Draw]) -> dict[int, float]:
    """Historical mean prize per match tier from draws with complete prize data."""
    per_tier: dict[str, list[float]] = {}
    for draw in draws:
        if not draw.prize_tiers:
            continue
        for tier in draw.prize_tiers:
            if tier.prize_amount is not None:
                per_tier.setdefault(tier.tier_name, []).append(tier.prize_amount)
    means: dict[int, float] = {}
    for name, values in per_tier.items():
        matches = TIER_MATCHES.get(name)
        if matches is not None:
            means[matches] = round(sum(values) / len(values), 2)
    return means


def pozo_state(draws: list[Draw], before_date: date) -> tuple[float | None, int]:
    """Latest published pozo and trailing rollover count preceding the target."""
    history = rollover_history([d for d in draws if d.draw_date < before_date])["history"]
    if not history:
        return None, 0
    current_pozo = history[-1]["pozo_amount"]
    rollover_count = 0
    for entry in reversed(history):
        if entry["change"] == 0:
            rollover_count += 1
        else:
            break
    return current_pozo, rollover_count


def select_plays(
    rng: Any, count: int, number_weights: list[float] | None = None
) -> list[tuple[int, ...]]:
    """Seeded selection of split-risk-compliant, distinct plays.

    Optional per-number weights come from Gate-passed Hunch Models only.
    """
    plays: list[tuple[int, ...]] = []
    attempts = 0
    while len(plays) < count and attempts < 10_000:
        attempts += 1
        if number_weights is None:
            numbers = tuple(
                sorted(
                    int(n) for n in rng.choice(np.arange(1, POOL_SIZE + 1), size=6, replace=False)
                )
            )
        else:
            total = sum(number_weights)
            probs = [w / total for w in number_weights]
            numbers = tuple(
                sorted(
                    int(n)
                    for n in rng.choice(np.arange(1, POOL_SIZE + 1), size=6, replace=False, p=probs)
                )
            )
        if not is_compliant(numbers):
            continue
        if numbers in plays:
            continue
        plays.append(numbers)
    if len(plays) < count:
        raise HunchError(f"could not generate {count} split-risk-compliant plays from the pool")
    return plays


def compose_plan(
    store: Store,
    draw_date: date,
    config: StrategyConfiguration,
    seed: int | None = None,
    explicit_plays: int | None = None,
    allow_retrospective: bool = False,
    cumulative_staked: float = 0.0,
) -> dict[str, Any]:
    """Compose the Play Plan for the target draw date.

    Retrospective plans (target date <= latest stored draw) require
    `allow_retrospective` and are labelled `retrospective: true`. When
    `KILO_API_KEY` is unset the rationale degrades to "llm_unavailable"
    (FR-013, Principle I) — advisory output never depends on the LLM.
    `cumulative_staked` is the amount already staked this budget period; the
    stop-loss knob (FR-018) stops recommending once it reaches the ceiling.
    """
    ordered = sorted(store.list_draws(), key=lambda d: d.draw_number)
    if not ordered:
        raise PreconditionError("store has no Draws — run `hunch ingest` first")
    latest = ordered[-1]

    retrospective = draw_date <= latest.draw_date
    if retrospective and not allow_retrospective:
        raise PreconditionError(
            f"draw {draw_date} is not the next unplayed official draw; "
            "pass --allow-retrospective for retrospective plans"
        )
    target_draw = next((d for d in ordered if d.draw_date == draw_date), None)

    # No peeking: every input is computed only from data preceding the target.
    prior_draws = [d for d in ordered if d.draw_date < draw_date]
    current_pozo, rollover_count = pozo_state(prior_draws, draw_date)
    mean_prizes = mean_tier_prizes(prior_draws)

    stake = resolve_stake(config)
    assessment = ev_assess(current_pozo, rollover_count, mean_prizes, stake)
    if stake > CHEAPEST_SIMPLE_PLAY and not stake_above_default_allowed(
        current_pozo, assessment["break_even_pozo"]
    ):
        # FR-011: a stake larger than the default is justified only when the
        # current pozo exceeds the break-even pozo level — fall back otherwise.
        stake = CHEAPEST_SIMPLE_PLAY
        assessment = ev_assess(current_pozo, rollover_count, mean_prizes, stake)
    count, count_source = recommendation_count(config, explicit_plays)

    if (
        config.skip_on_low_ev
        and assessment["ev_flag"] == "skip"
        and assessment["annotation"] is None
    ):
        # EV-driven skip (FR-018): suppress recommendations on a genuine low-EV
        # verdict. A missing-pozo skip is a data gap (FR-010) — the rest of the
        # plan is still delivered in that case.
        count = 0

    rng, seed_used = make_rng(seed)
    models_consulted = store.passed_model_ids()
    weights = _model_number_weights(models_consulted)

    recommendations: list[dict[str, Any]] = []
    staked = cumulative_staked
    for i, numbers in enumerate(select_plays(rng, count, weights) if count else [], start=1):
        if stop_loss_reached(config, staked):
            break  # stop-loss reached on actual cumulative staking (FR-018)
        computed: dict[str, float] = {
            "recommendation_count": count,
            "stake": stake,
            "rollover_count": rollover_count,
            "break_even_pozo": assessment["break_even_pozo"],
            f"play_{i + 1}_sum": sum(numbers),
            f"play_{i + 1}_stake": stake,
        }
        if assessment["expected_value"] is not None:
            computed["current_pozo"] = assessment["current_pozo"]
            computed["expected_value"] = assessment["expected_value"]
            computed["pozo_distance_to_break_even"] = assessment["pozo_distance_to_break_even"]
        traceability = {claim: {"computed_value": value} for claim, value in computed.items()}

        rationale = llm_client.LLM_UNAVAILABLE
        if llm_client.is_available():
            rationale = llm_client.generate_rationale(computed, assessment)

        recommendations.append(
            {
                "numbers": list(numbers),
                "stake": stake,
                "rationale": rationale,
                "split_risk_note": split_risk_note(numbers),
                "traceability": traceability,
            }
        )
        staked += stake

    plan: dict[str, Any] = {
        "plan_id": f"PP-{draw_date.isoformat()}-{seed_used}",
        "draw_number": target_draw.draw_number if target_draw else latest.draw_number + 1,
        "draw_date": draw_date.isoformat(),
        "ev_flag": assessment["ev_flag"],
        "ev_assessment": assessment,
        "recommendations": recommendations,
        "models_consulted": models_consulted,
        "seed": seed_used,
        "recommendation_count_source": count_source,
        "retrospective": retrospective,
    }

    # created_at is provenance only — kept out of the deterministic output (SC-006).
    store.save_play_plan(
        {
            "plan_id": plan["plan_id"],
            "draw_number": plan["draw_number"],
            "created_at": utcnow(),
            "ev_flag": plan["ev_flag"],
            "ev_assessment": plan["ev_assessment"],
            "seed": plan["seed"],
            "recommendations": plan["recommendations"],
            "models_consulted": plan["models_consulted"],
            "retrospective": plan["retrospective"],
        }
    )
    return plan


def _model_number_weights(model_ids: list[str]) -> list[float] | None:
    """Per-number weights from Gate-passed models, or None for uniform selection."""
    if not model_ids:
        return None
    from hunch.models import registry

    weights = [1.0] * POOL_SIZE
    contributed = False
    for model_id in model_ids:
        model = registry.get(model_id)
        if model is None:
            continue
        for index, probability in enumerate(model.number_probabilities()):
            weights[index] *= max(float(probability), 1e-9)
        contributed = True
    return weights if contributed else None
