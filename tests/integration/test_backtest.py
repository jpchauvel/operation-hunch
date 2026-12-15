"""T039: full-history Backtest paired with the uniform-random baseline in
under five minutes (SC-004) — over the committed fixture snapshot."""

from __future__ import annotations

import time
from pathlib import Path

import pytest

from hunch.gate import run_gate
from hunch.ingest import ingest_source
from hunch.models.registry import HunchModel, register
from hunch.store.store import Store

FIXTURE_PAGE = Path(__file__).parents[1] / "fixtures" / "results-page.html"


class Uniformish(HunchModel):
    """Toy model: uniform probabilities with slight tilt (expected Gate fail)."""

    model_id = "toy"

    def fit(self, draws: list) -> None:
        pass

    def number_probabilities(self, as_of=None) -> list[float]:
        probs = [1.0 / 53] * 53
        probs[0] = 0.04  # tilt toward number 1
        return probs


register(Uniformish)


@pytest.fixture(scope="module")
def fixture_store(tmp_path_factory: pytest.TempPathFactory) -> Store:
    store = Store(tmp_path_factory.mktemp("bt") / "hunch.sqlite3")
    ingest_source(store, source=str(FIXTURE_PAGE))
    return store


def test_full_history_backtest_under_five_minutes(fixture_store: Store) -> None:
    start = time.monotonic()
    evaluation = run_gate(fixture_store, model=Uniformish(), seed=7)
    elapsed = time.monotonic() - start
    assert elapsed < 300  # SC-004
    assert evaluation["verdict"] in {"passed", "failed"}
    assert evaluation["noise_disclaimer_included"] is True
    assert evaluation["significance"]["method"] == "bootstrap"
    assert evaluation["significance"]["level"] == 0.95


def test_backtest_for_unknown_model_is_error(fixture_store: Store) -> None:
    from hunch.errors import HunchError

    with pytest.raises(HunchError, match="unknown model"):
        run_gate(fixture_store, model=None, model_id="does-not-exist", seed=7)
