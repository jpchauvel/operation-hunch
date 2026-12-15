"""T030: Play Plan end-to-end — < 1 minute (SC-002), traceability (SC-005),
llm_unavailable degradation, byte-identical determinism (SC-006), Gate-aware
models_consulted."""

from __future__ import annotations

import json
import time
from datetime import timedelta
from pathlib import Path

import pytest

from hunch.plan.compose import compose_plan
from hunch.store.store import Store
from tests.bdd.steps.conftest import make_synthetic_store


@pytest.fixture()
def store(tmp_path: Path) -> Store:
    return make_synthetic_store(tmp_path)


@pytest.fixture(autouse=True)
def no_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("KILO_API_KEY", raising=False)


def _next_draw_date(store: Store) -> object:
    return max(d.draw_date for d in store.list_draws()) + timedelta(days=3)


def test_plan_end_to_end_under_a_minute(store: Store) -> None:
    from hunch.strategy.bankroll import StrategyConfiguration

    start = time.monotonic()
    plan = compose_plan(
        store, _next_draw_date(store), StrategyConfiguration(weekly_budget=30.0), seed=42
    )
    elapsed = time.monotonic() - start
    assert elapsed < 60  # SC-002
    assert plan["recommendations"]
    assert plan["seed"] == 42


def test_same_seed_byte_identical(store: Store) -> None:
    from hunch.strategy.bankroll import StrategyConfiguration

    kwargs = {
        "store": store,
        "draw_date": _next_draw_date(store),
        "config": StrategyConfiguration(weekly_budget=30.0),
        "seed": 42,
    }
    first = json.dumps(compose_plan(**kwargs), sort_keys=True)
    second = json.dumps(compose_plan(**kwargs), sort_keys=True)
    assert first == second  # SC-006


def test_missing_pozo_still_delivers_plan(tmp_path: Path) -> None:
    from hunch.strategy.bankroll import StrategyConfiguration

    store = make_synthetic_store(tmp_path, pozo=None)
    plan = compose_plan(
        store, _next_draw_date(store), StrategyConfiguration(weekly_budget=30.0), seed=1
    )
    assert plan["ev_flag"] == "skip"
    assert plan["ev_assessment"]["annotation"] == "Pozo Millonario data unavailable"
    assert plan["recommendations"]  # rest of the plan still delivered (FR-010)


def test_recommendations_obey_split_risk(store: Store) -> None:
    from hunch.strategy.bankroll import StrategyConfiguration
    from hunch.strategy.split_risk import evaluate_play as violations

    plan = compose_plan(
        store, _next_draw_date(store), StrategyConfiguration(weekly_budget=60.0), seed=3
    )
    assert len(plan["recommendations"]) == 12  # S/ 60 budget at S/ 5 per draw
    for rec in plan["recommendations"]:
        assert violations(rec["numbers"]) == []
        assert not all(n <= 31 for n in rec["numbers"])
        assert "heuristic" in rec["split_risk_note"].lower()


def test_traceability_resolves_all_numeric_claims(store: Store) -> None:
    """SC-005: every rationale numeric claim resolves via the traceability map."""
    from hunch.strategy.bankroll import StrategyConfiguration

    plan = compose_plan(
        store, _next_draw_date(store), StrategyConfiguration(weekly_budget=30.0), seed=42
    )
    for rec in plan["recommendations"]:
        assert rec["rationale"] == "llm_unavailable"  # degradation without API key
        for entry in rec["traceability"].values():
            assert "computed_value" in entry
            assert isinstance(entry["computed_value"], (int, float, str))


def test_models_consulted_gate_aware(store: Store) -> None:
    from hunch.strategy.bankroll import StrategyConfiguration

    # A passed model may be consulted; failed/never-evaluated models may not (FR-008).
    store.save_gate_evaluation(
        {
            "model_id": "good_model",
            "evaluated_at": "2026-12-15T00:00:00+00:00",
            "mean_model_return": 10.0,
            "mean_baseline_return": 1.0,
            "margin": 9.0,
            "significance": {"verdict": "significant"},
            "verdict": "passed",
            "noise_disclaimer_included": True,
            "low_confidence": False,
        }
    )
    store.save_gate_evaluation(
        {
            "model_id": "bad_model",
            "evaluated_at": "2026-12-15T00:00:00+00:00",
            "mean_model_return": 0.5,
            "mean_baseline_return": 1.0,
            "margin": -0.5,
            "significance": {"verdict": "not_significant"},
            "verdict": "failed",
            "noise_disclaimer_included": True,
            "low_confidence": False,
        }
    )
    plan = compose_plan(
        store, _next_draw_date(store), StrategyConfiguration(weekly_budget=30.0), seed=42
    )
    assert plan["models_consulted"] == ["good_model"]


def test_explicit_plays_override_recorded(store: Store) -> None:
    from hunch.strategy.bankroll import StrategyConfiguration

    plan = compose_plan(
        store,
        _next_draw_date(store),
        StrategyConfiguration(weekly_budget=30.0),
        seed=42,
        explicit_plays=3,
    )
    assert len(plan["recommendations"]) == 3
    assert plan["recommendation_count_source"] == "explicit"


def test_retrospective_requires_flag(store: Store) -> None:
    from hunch.cli import PreconditionError
    from hunch.strategy.bankroll import StrategyConfiguration

    past_date = max(d.draw_date for d in store.list_draws()) - timedelta(days=7)
    with pytest.raises(PreconditionError):
        compose_plan(store, past_date, StrategyConfiguration(weekly_budget=30.0), seed=42)
