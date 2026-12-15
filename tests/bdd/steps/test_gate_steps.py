"""Steps for gate.feature (T037)."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import numpy as np
import pytest
from pytest_bdd import given, parsers, scenario, then, when

from hunch.gate import run_gate
from hunch.models.registry import HunchModel
from hunch.plan.compose import compose_plan
from hunch.store.store import Draw, PrizeTier, Store
from hunch.strategy.bankroll import StrategyConfiguration

PLANTED = (7, 14, 21, 28, 35, 42)
TIER_PRIZES = {6: 1_000_000.0, 5: 20_000.0, 4: 800.0, 3: 40.0}
TIER_NAMES = {6: "Sena", 5: "Cinco", 4: "Cuatro", 3: "Tres"}


class ExploitsBias(HunchModel):
    """Known-good synthetic model: plays the planted biased combination."""

    model_id = "bias_exploiter"

    def fit(self, draws: list) -> None:
        pass

    def number_probabilities(self, as_of=None) -> list[float]:
        probs = [0.001] * 53
        for n in PLANTED:
            probs[n - 1] = 100.0
        return probs


class NoSignal(HunchModel):
    """Known-useless model: a fixed combination with no embedded signal."""

    model_id = "useless"

    def fit(self, draws: list) -> None:
        pass

    def number_probabilities(self, as_of=None) -> list[float]:
        probs = [0.001] * 53
        for n in (1, 5, 11, 27, 44, 52):
            probs[n - 1] = 10.0
        return probs


@pytest.fixture()
def gate_context() -> dict:
    return {}


def _make_planted_store(tmp_path: Path, n_draws: int = 80) -> Store:
    rng = np.random.Generator(np.random.PCG64(5))
    store = Store(tmp_path / "planted.sqlite3")
    store.upsert_regime("classic", 53, 2, __import__("datetime").date(2024, 1, 3))
    from datetime import date, timedelta

    day = date(2024, 1, 3)
    tiers = tuple(PrizeTier(TIER_NAMES[m], 1, TIER_PRIZES[m]) for m in (6, 5, 4, 3))
    for i in range(n_draws):
        if rng.random() < 0.5:
            numbers = PLANTED
        else:
            numbers = tuple(
                sorted(int(x) for x in rng.choice(np.arange(1, 54), size=6, replace=False))
            )
        store.insert_draw(
            Draw(
                draw_number=3000 + i,
                draw_date=day,
                numbers=numbers,
                pozo_amount=10_000_000.0,
                prize_tiers=tiers,
                regime_id=1,
            )
        )
        day += timedelta(days=3 if i % 2 == 0 else 4)
    return store


@given("a synthetic history with a planted number bias")
def planted_history(tmp_path_factory: pytest.TempPathFactory, gate_context: dict) -> None:
    gate_context["store"] = _make_planted_store(tmp_path_factory.mktemp("gate"))


@given("a model that exploits that bias")
def good_model(gate_context: dict) -> None:
    gate_context["model"] = ExploitsBias()


@given("a model with no predictive signal")
def useless_model(gate_context: dict) -> None:
    gate_context["model"] = NoSignal()


@given(parsers.parse('a failed Gate evaluation for model "{model_id}"'))
def failed_gate(gate_context: dict, model_id: str) -> None:
    store = gate_context["store"]
    store.save_gate_evaluation(
        {
            "model_id": model_id,
            "evaluated_at": "2026-12-15T00:00:00+00:00",
            "mean_model_return": -2.0,
            "mean_baseline_return": -1.9,
            "margin": -0.1,
            "significance": {"method": "bootstrap", "level": 0.95, "verdict": "not_significant"},
            "verdict": "failed",
            "noise_disclaimer_included": True,
            "low_confidence": False,
        }
    )


@when("the Gate evaluation runs")
def gate_runs(gate_context: dict) -> None:
    gate_context["evaluation"] = run_gate(
        gate_context["store"], model=gate_context["model"], seed=7
    )


@when("a Play Plan is composed")
def compose(gate_context: dict) -> None:
    store = gate_context["store"]
    latest = max(d.draw_date for d in store.list_draws())
    gate_context["plan"] = compose_plan(
        store, latest + timedelta(days=3), StrategyConfiguration(weekly_budget=30.0), seed=7
    )


@then(parsers.parse('the verdict is "{verdict}"'))
def verdict_is(gate_context: dict, verdict: str) -> None:
    assert gate_context["evaluation"]["verdict"] == verdict


@then("the margin over the baseline is positive")
def margin_positive(gate_context: dict) -> None:
    assert gate_context["evaluation"]["margin"] > 0


@then("the noise disclaimer is present")
def noise_disclaimer(gate_context: dict) -> None:
    assert gate_context["evaluation"]["noise_disclaimer_included"] is True
    assert "noise" in gate_context["evaluation"]["noise_disclaimer"].lower()


@then(parsers.parse('"{model_id}" is not in models_consulted'))
def not_consulted(gate_context: dict, model_id: str) -> None:
    assert model_id not in gate_context["plan"]["models_consulted"]


@scenario("../features/gate.feature", "A model with a real embedded bias passes the Gate")
def test_good_model_passes() -> None: ...


@scenario("../features/gate.feature", "A useless model fails the Gate")
def test_useless_model_fails() -> None: ...


@scenario("../features/gate.feature", "A failed model never influences Play Plans")
def test_failed_model_excluded() -> None: ...
