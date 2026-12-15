"""Steps for multiplay.feature (002-cli-multi-play, US1)."""

from __future__ import annotations

import io
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, scenario, then, when

from tests.bdd.steps.conftest import make_synthetic_store

_FEATURE = "../features/multiplay.feature"


@given("an ingested draw history")
def ingested_history(mp_store) -> None:
    assert mp_store.list_draws()


@pytest.fixture()
def mp_store(tmp_path: Path):
    return make_synthetic_store(tmp_path)


@pytest.fixture()
def mp_context() -> dict:
    return {"exit_code": None, "stdout": "", "stderr": ""}


def _run_multiplay(monkeypatch, store, argv: list[str]) -> None:
    """Run the real CLI against the populated store, capturing both streams."""
    from hunch import cli

    monkeypatch.setenv("HUNCH_DB", str(store.path))
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = cli.main(argv)
    return code, out.getvalue(), err.getvalue()


@when(parsers.parse('the user asks for a multi-play analysis of numbers "{numbers}"'))
def ask_numbers(monkeypatch, mp_store, mp_context, numbers: str) -> None:
    mp_context["exit_code"], mp_context["stdout"], mp_context["stderr"] = _run_multiplay(
        monkeypatch, mp_store, ["multiplay", "--numbers", numbers]
    )


@when("the user asks for a multi-play analysis with duplicate numbers")
def ask_duplicates(monkeypatch, mp_store, mp_context) -> None:
    mp_context["exit_code"], mp_context["stdout"], mp_context["stderr"] = _run_multiplay(
        monkeypatch, mp_store, ["multiplay", "--numbers", "2,2,3,4,5,6,7"]
    )


@then("the command succeeds")
def command_succeeds(mp_context: dict) -> None:
    assert mp_context["exit_code"] == 0


@then(parsers.parse("the command exits with code {code:d}"))
def exits_with(mp_context: dict, code: int) -> None:
    assert mp_context["exit_code"] == code


@then("the output shows the selection, cost, returns and comparison")
def figures_shown(mp_context: dict) -> None:
    out = mp_context["stdout"]
    assert "# Multi-Play Analysis" in out
    assert "Cost: S/" in out
    assert "Realized return" in out
    assert "Comparison vs simple play" in out


@then("the output states the analysis never alters Play Plan recommendations")
def advisory_stated(mp_context: dict) -> None:
    assert "never alters Play Plan recommendations" in mp_context["stdout"]


@then("no analysis is produced")
def nothing_produced(mp_context: dict) -> None:
    assert "# Multi-Play Analysis" not in mp_context["stdout"]


# scenario bindings (kept after step definitions per repo convention)
@scenario(_FEATURE, "Analyze a valid user selection")
def test_analyze_valid_selection() -> None: ...


@scenario(_FEATURE, "An invalid selection is rejected without producing output")
def test_invalid_selection_rejected() -> None: ...
