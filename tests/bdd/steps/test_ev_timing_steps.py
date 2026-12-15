"""Steps for ev_timing.feature (T026)."""

from __future__ import annotations

import pytest
from pytest_bdd import given, parsers, scenario, then, when

from hunch.strategy.ev import ev_assess
from tests.bdd.steps.conftest import TIER_PRIZES


@pytest.fixture()
def ev_context() -> dict:
    return {"mean_prizes": dict(TIER_PRIZES), "pozo": None, "rollover": 0, "stake": 3.0}


@given(parsers.parse("tier prizes averaging {tres:g}/{cuatro:g}/{cinco:g} soles for 3/4/5 matches"))
def tier_averages(ev_context: dict, tres: float, cuatro: float, cinco: float) -> None:
    ev_context["mean_prizes"] = {6: 1_000_000.0, 5: cinco, 4: cuatro, 3: tres}


@given(parsers.parse("a draw history with pozo {pozo:g} soles and rollover count {rollover:d}"))
def pozo_state(ev_context: dict, pozo: float, rollover: int) -> None:
    ev_context["pozo"] = pozo
    ev_context["rollover"] = rollover


@given("a draw history with no published pozo")
def no_pozo(ev_context: dict) -> None:
    ev_context["pozo"] = None


@given(parsers.parse("a per-draw stake of {stake:g} soles"))
def stake(ev_context: dict, stake: float) -> None:
    ev_context["stake"] = stake


@when("the EV-Timing assessment runs")
def run_assessment(ev_context: dict) -> None:
    ev_context["result"] = ev_assess(
        current_pozo=ev_context["pozo"],
        rollover_count=ev_context["rollover"],
        mean_prizes=ev_context["mean_prizes"],
        stake=ev_context["stake"],
    )


@then(parsers.parse('the flag is "{flag}"'))
def flag_is(ev_context: dict, flag: str) -> None:
    assert ev_context["result"]["ev_flag"] == flag


@then("the expected value is at least the stake")
def ev_at_least_stake(ev_context: dict) -> None:
    assert ev_context["result"]["expected_value"] >= ev_context["stake"]


@then(parsers.parse('the assessment is annotated "{annotation}"'))
def annotated(ev_context: dict, annotation: str) -> None:
    assert ev_context["result"]["annotation"] == annotation


@scenario("../features/ev_timing.feature", "Play when the pozo state justifies it")
def test_play_when_justified() -> None: ...


@scenario("../features/ev_timing.feature", "Skip when the pozo state does not justify playing")
def test_skip_when_not_justified() -> None: ...


@scenario("../features/ev_timing.feature", "Missing pozo defaults to skip with annotation")
def test_missing_pozo_skips() -> None: ...
