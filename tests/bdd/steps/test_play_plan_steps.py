"""Steps for play_plan.feature (T027)."""

from __future__ import annotations

from datetime import timedelta

import pytest
from pytest_bdd import given, parsers, scenario, then, when

from hunch.plan.compose import compose_plan
from hunch.strategy.bankroll import StrategyConfiguration
from hunch.strategy.split_risk import evaluate_play as pattern_violations
from tests.bdd.steps.conftest import make_synthetic_store

_NEXT_DRAW_OFFSET = timedelta(days=3)


@pytest.fixture()
def plan_context() -> dict:
    return {}


@given(parsers.parse("a synthetic store with a pozo of {pozo:g} soles"))
def synthetic_store(
    tmp_path_factory: pytest.TempPathFactory, plan_context: dict, pozo: float
) -> None:
    store = make_synthetic_store(tmp_path_factory.mktemp("bdd"), pozo=pozo)
    plan_context["store"] = store
    plan_context["latest_date"] = max(d.draw_date for d in store.list_draws())


@given(parsers.parse("a plan request with budget {budget:g} soles"))
def plan_request(plan_context: dict, budget: float) -> None:
    plan_context["budget"] = budget


@given(parsers.parse("a plan request with budget {budget:g} soles and {plays:d} plays"))
def plan_request_with_plans(plan_context: dict, budget: float, plays: int) -> None:
    plan_context["budget"] = budget
    plan_context["plays"] = plays


@given(parsers.parse("a plan request with budget {budget:g} soles and seed {seed:d}"))
def plan_request_with_seed(plan_context: dict, budget: float, seed: int) -> None:
    plan_context["budget"] = budget
    plan_context["seed"] = seed


@given("a plan request for a past draw date")
def past_draw_request(plan_context: dict) -> None:
    plan_context["retrospective_date"] = plan_context["latest_date"] - timedelta(days=7)


def _configuration(plan_context: dict) -> StrategyConfiguration:
    return StrategyConfiguration(weekly_budget=plan_context["budget"])


def _plan_kwargs(plan_context: dict) -> dict:
    return {
        "store": plan_context["store"],
        "draw_date": plan_context["latest_date"] + _NEXT_DRAW_OFFSET,
        "config": _configuration(plan_context),
        "seed": plan_context.get("seed", 7),
        "explicit_plays": plan_context.get("plays"),
    }


@when("the Play Plan is composed")
def compose(plan_context: dict) -> None:
    plan_context["result"] = compose_plan(**_plan_kwargs(plan_context))


@when("the Play Plan is composed twice")
def compose_twice(plan_context: dict) -> None:
    import json

    first = compose_plan(**_plan_kwargs(plan_context))
    second = compose_plan(**_plan_kwargs(plan_context))
    plan_context["canonical_first"] = json.dumps(first, sort_keys=True)
    plan_context["canonical_second"] = json.dumps(second, sort_keys=True)


@when("the Play Plan is composed with retrospective allowed")
def compose_retrospective(plan_context: dict) -> None:
    plan_context["result"] = compose_plan(
        store=plan_context["store"],
        draw_date=plan_context["retrospective_date"],
        config=_configuration(plan_context),
        seed=7,
        allow_retrospective=True,
    )


@then(parsers.parse("the plan contains {count:d} recommendations"))
def plan_contains(plan_context: dict, count: int) -> None:
    assert len(plan_context["result"]["recommendations"]) == count


@then(parsers.parse("each recommendation stakes {stake:g} soles"))
def each_stakes(plan_context: dict, stake: float) -> None:
    for rec in plan_context["result"]["recommendations"]:
        assert rec["stake"] == stake


@then(parsers.parse('the recommendation count source is "{source}"'))
def count_source(plan_context: dict, source: str) -> None:
    assert plan_context["result"]["recommendation_count_source"] == source


@then("no play consists entirely of numbers 1-31")
def no_all_low(plan_context: dict) -> None:
    for rec in plan_context["result"]["recommendations"]:
        assert not all(n <= 31 for n in rec["numbers"])


@then("no play contains a forbidden pattern")
def no_forbidden_patterns(plan_context: dict) -> None:
    for rec in plan_context["result"]["recommendations"]:
        assert pattern_violations(rec["numbers"]) == []


@then("the split-risk note labels the heuristic")
def note_labels_heuristic(plan_context: dict) -> None:
    for rec in plan_context["result"]["recommendations"]:
        assert "heuristic" in rec["split_risk_note"].lower()


@then("both plans are byte-identical")
def byte_identical(plan_context: dict) -> None:
    assert plan_context["canonical_first"] == plan_context["canonical_second"]


@then("the plan is labelled retrospective")
def labelled_retrospective(plan_context: dict) -> None:
    assert plan_context["result"]["retrospective"] is True


@scenario("../features/play_plan.feature", "Budget-derived recommendation count")
def test_budget_derived_count() -> None: ...


@scenario("../features/play_plan.feature", "Explicit play override")
def test_explicit_override() -> None: ...


@scenario("../features/play_plan.feature", "Split-risk heuristic is applied and labelled")
def test_split_risk() -> None: ...


@scenario("../features/play_plan.feature", "Same seed yields byte-identical plans")
def test_determinism() -> None: ...


@scenario("../features/play_plan.feature", "Retrospective plans are labelled")
def test_retrospective_labelled() -> None: ...
