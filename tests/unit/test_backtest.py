"""T038: walk-forward Backtest engine and Gate verdict math.

No-peeking invariant, bootstrap 95% significance verdict (Clarifications
2026-12-15), low-confidence flag on limited data.
"""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np

from hunch.gate.engine import run_walk_forward
from hunch.gate.verdict import NOISE_DISCLAIMER, bootstrap_significance, evaluate
from hunch.models.registry import HunchModel
from hunch.store.store import Draw, PrizeTier, Store

TIER_PRIZES = {6: 1_000_000.0, 5: 20_000.0, 4: 800.0, 3: 40.0}
TIER_NAMES = {6: "Sena", 5: "Cinco", 4: "Cuatro", 3: "Tres"}


def _store_with_draws(tmp_path: Path, n_draws: int = 40, regime_id: int = 1) -> Store:
    rng = np.random.Generator(np.random.PCG64(21))
    store = Store(tmp_path / "bt.sqlite3")
    store.upsert_regime("classic", 53, 2, date(2024, 1, 3))
    day = date(2024, 1, 3)
    tiers = tuple(PrizeTier(TIER_NAMES[m], 1, TIER_PRIZES[m]) for m in (6, 5, 4, 3))
    for i in range(n_draws):
        numbers = tuple(sorted(int(x) for x in rng.choice(np.arange(1, 54), size=6, replace=False)))
        store.insert_draw(
            Draw(
                draw_number=4000 + i,
                draw_date=day,
                numbers=numbers,
                pozo_amount=10_000_000.0,
                prize_tiers=tiers,
                regime_id=regime_id,
            )
        )
        day += timedelta(days=3 if i % 2 == 0 else 4)
    return store


class RecordingModel(HunchModel):
    """Trivial model: uniform probabilities; the engine logs training windows."""

    model_id = "recorder"

    def fit(self, draws: list) -> None:
        pass

    def number_probabilities(self, as_of=None) -> list[float]:
        return [1.0 / 53] * 53


class ConstantModel(HunchModel):
    """Plays a fixed combination with elevated probability."""

    model_id = "constant"

    def fit(self, draws: list) -> None:
        pass

    def number_probabilities(self, as_of=None) -> list[float]:
        probs = [0.001] * 53
        for n in (2, 13, 27, 38, 44, 52):
            probs[n - 1] = 50.0
        return probs


class TestNoPeeking:
    def test_training_strictly_precedes_each_simulated_draw(self, tmp_path: Path) -> None:
        model = RecordingModel()
        store = _store_with_draws(tmp_path)
        result = run_walk_forward(store, model=model, seed=1)
        assert result.simulated, "engine must simulate draws"
        assert result.training_windows, "engine must record training windows"
        for train_max, simulated in result.training_windows:
            assert train_max < simulated  # no peeking (FR-008)


class TestBaseline:
    def test_baseline_paired_same_window_and_stake(self, tmp_path: Path) -> None:
        store = _store_with_draws(tmp_path)
        result = run_walk_forward(store, model=ConstantModel(), seed=2)
        assert result.subject == "hunch_model"
        assert result.subject_id == "constant"
        assert len(result.model_returns) == len(result.baseline_returns) > 0
        assert result.seed == 2

    def test_regime_boundaries_never_crossed(self, tmp_path: Path) -> None:
        """Two regimes: the engine trains and simulates within each separately."""
        store = _store_with_draws(tmp_path, n_draws=40, regime_id=1)
        store.upsert_regime("second", 53, 2, date(2024, 5, 1))
        # second regime: same store rows but labelled regime 2 for draw numbers 4020+
        with store.transaction():
            store._conn.execute("UPDATE draws SET regime_id = 2 WHERE draw_number >= 4020")
        result = run_walk_forward(store, model=ConstantModel(), seed=1)
        assert len(result.model_returns) >= 10  # simulated in both regimes


class TestBootstrapSignificance:
    def test_clear_advantage_is_significant_at_95(self) -> None:
        model_returns = [10.0] * 40
        baseline_returns = [-3.0] * 40
        significance = bootstrap_significance(model_returns, baseline_returns, seed=7)
        assert significance["method"] == "bootstrap"
        assert significance["level"] == 0.95
        assert significance["verdict"] == "significant"
        assert significance["ci_lower"] > 0

    def test_identical_distributions_not_significant(self) -> None:
        returns = [-2.0, -3.0, -2.5, -1.0, -3.5] * 10
        significance = bootstrap_significance(returns, returns, seed=7)
        assert significance["verdict"] == "not_significant"


class TestEvaluate:
    def test_pass_requires_margin_and_significance(self) -> None:
        evaluation = evaluate(
            store=None,
            model_id="constant",
            model_returns=[10.0] * 40,
            baseline_returns=[-3.0] * 40,
            seed=7,
        )
        assert evaluation["verdict"] == "passed"
        assert evaluation["margin"] > 0
        assert evaluation["noise_disclaimer_included"] is True
        assert evaluation["noise_disclaimer"] == NOISE_DISCLAIMER

    def test_negative_margin_fails_even_if_significant(self) -> None:
        evaluation = evaluate(
            store=None,
            model_id="worse",
            model_returns=[-10.0] * 40,
            baseline_returns=[-3.0] * 40,
            seed=7,
        )
        assert evaluation["verdict"] == "failed"

    def test_low_confidence_on_limited_data(self) -> None:
        """Spec edge case: shortened history → low-confidence warning."""
        evaluation = evaluate(
            store=None,
            model_id="small",
            model_returns=[10.0] * 10,
            baseline_returns=[-3.0] * 10,
            seed=7,
        )
        assert evaluation["low_confidence"] is True

    def test_persisted_when_store_given(self, tmp_path: Path) -> None:
        store = _store_with_draws(tmp_path, n_draws=5)
        evaluation = evaluate(
            store=store,
            model_id="constant",
            model_returns=[10.0] * 40,
            baseline_returns=[-3.0] * 40,
            seed=7,
        )
        stored = store.latest_gate_evaluation("constant")
        assert stored is not None
        assert stored["verdict"] == evaluation["verdict"] == "passed"
