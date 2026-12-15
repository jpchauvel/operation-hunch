"""US1/US2 integration tests for `hunch multiplay` (T005, T010, T011).

Runs the real CLI entry point against the deterministic fixture store, per
contracts/cli.md (exit codes, stdout shapes, determinism, advisory boundary).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from hunch import cli
from hunch.ingest import ingest_source
from hunch.store.store import Store

FIXTURE_PAGE = Path(__file__).parents[1] / "fixtures" / "results-page.html"


@pytest.fixture()
def store(tmp_path: Path) -> Store:
    store = Store(tmp_path / "hunch.sqlite3")
    ingest_source(store, source=str(FIXTURE_PAGE))
    return store


def _run(monkeypatch, tmp_path, argv: list[str]) -> int:
    monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
    return cli.main(argv)


class TestUserSelection:
    def test_markdown_happy_path(self, monkeypatch, tmp_path, store, capsys) -> None:
        code = _run(monkeypatch, tmp_path, ["multiplay", "--numbers", "2,17,21,23,25,44,49"])
        out = capsys.readouterr().out
        assert code == 0
        assert "# Multi-Play Analysis" in out
        assert "Selection [2, 17, 21, 23, 25, 44, 49] (source: user)" in out
        assert "Cost: S/ 35.00" in out
        assert "Realized return" in out
        assert "Best simple-play return" in out
        assert "Comparison vs simple play" in out
        assert "never alters Play Plan recommendations" in out

    def test_json_carries_every_markdown_figure(self, monkeypatch, tmp_path, store, capsys) -> None:
        _run(monkeypatch, tmp_path, ["multiplay", "--numbers", "2,17,21,23,25,44,49", "--json"])
        payload = json.loads(capsys.readouterr().out)
        for key in (
            "selection",
            "size",
            "cost",
            "multi_play_return",
            "simple_play_return_best",
            "comparison_vs_simple",
            "draws_analyzed",
            "window",
            "advisory_notice",
        ):
            assert key in payload, key
        assert payload["selection"]["source"] == "user"
        assert payload["selection"]["numbers"] == [2, 17, 21, 23, 25, 44, 49]
        assert payload["cost"] == 35.0
        assert payload["advisory_notice"] == "This analysis never alters Play Plan recommendations."

    def test_window_restricts_draws_analyzed(self, monkeypatch, tmp_path, store, capsys) -> None:
        _run(monkeypatch, tmp_path, ["multiplay", "--numbers", "2,17,21,23,25,44,49", "--json"])
        full = json.loads(capsys.readouterr().out)["draws_analyzed"]
        _run(
            monkeypatch,
            tmp_path,
            ["multiplay", "--numbers", "2,17,21,23,25,44,49", "--json", "--from", "2024-05-01"],
        )
        windowed = json.loads(capsys.readouterr().out)
        assert 0 < windowed["draws_analyzed"] < full

    def test_empty_store_exits_3(self, monkeypatch, tmp_path, capsys) -> None:
        empty = tmp_path / "empty.sqlite3"
        empty.touch()
        monkeypatch.setenv("HUNCH_DB", str(empty))
        code = cli.main(["multiplay", "--numbers", "2,3,4,5,6,7,8"])
        assert code == 3
        assert "store has no Draws" in capsys.readouterr().err

    def test_duplicate_numbers_exit_2(self, monkeypatch, tmp_path, store, capsys) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--numbers", "2,2,3,4,5,6,7"])
        assert code == 2
        assert "duplicate numbers" in capsys.readouterr().err

    def test_out_of_pool_exit_2(self, monkeypatch, tmp_path, store, capsys) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--numbers", "2,3,4,5,6,54,7"])
        assert code == 2
        assert "outside the pool" in capsys.readouterr().err

    def test_too_few_numbers_exit_2(self, monkeypatch, tmp_path, store) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        assert cli.main(["multiplay", "--numbers", "1,2,3,4,5,6"]) == 2

    def test_no_source_at_all_exit_2(self, monkeypatch, tmp_path, store) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        assert cli.main(["multiplay"]) == 2

    def test_store_untouched_by_analysis(self, monkeypatch, tmp_path, store, capsys) -> None:
        """Read-only invariant: multiplay never writes Gate rows or draws."""
        from hunch.reports.render import build_report, render_markdown

        before = render_markdown(build_report(store))
        _run(monkeypatch, tmp_path, ["multiplay", "--numbers", "2,17,21,23,25,44,49"])
        capsys.readouterr()
        assert render_markdown(build_report(store)) == before


class TestStrategiesModelsSeed:
    def test_frequency_selection_byte_identical(self, monkeypatch, tmp_path, store, capsys) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        cli.main(["multiplay", "--strategy", "frequency", "--json"])
        first = capsys.readouterr().out
        cli.main(["multiplay", "--strategy", "frequency", "--json"])
        assert capsys.readouterr().out == first

    def test_seeded_random_byte_identical_with_seed_recorded(
        self, monkeypatch, tmp_path, store, capsys
    ) -> None:
        import io
        from contextlib import redirect_stdout

        def run() -> str:
            buffer = io.StringIO()
            monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
            with redirect_stdout(buffer):
                code = cli.main(["multiplay", "--strategy", "random", "--seed", "42", "--json"])
            assert code == 0
            return buffer.getvalue()

        first, second = run(), run()
        assert first == second  # FR-010 byte-identical
        payload = json.loads(first)
        assert payload["selection"]["seed"] == 42
        assert payload["selection"]["source"] == "strategy"

    def test_seedless_random_records_generated_seed(
        self, monkeypatch, tmp_path, store, capsys
    ) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        cli.main(["multiplay", "--strategy", "random", "--json"])
        payload = json.loads(capsys.readouterr().out)
        assert isinstance(payload["selection"]["seed"], int)

    def test_seed_on_deterministic_strategy_exit_2(
        self, monkeypatch, tmp_path, store, capsys
    ) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--strategy", "frequency", "--seed", "42"])
        assert code == 2
        assert "not valid for strategy 'frequency'" in capsys.readouterr().err

    def test_seed_with_user_numbers_exit_2(self, monkeypatch, tmp_path, store, capsys) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--numbers", "2,3,4,5,6,7,8", "--seed", "1"])
        assert code == 2

    def test_numbers_plus_strategy_exit_2(self, monkeypatch, tmp_path, store) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--numbers", "2,3,4,5,6,7,8", "--strategy", "frequency"])
        assert code == 2

    def test_help_lists_strategies_and_models(self, monkeypatch, tmp_path, store, capsys) -> None:
        monkeypatch.setattr("sys.argv", ["hunch", "multiplay", "--help"])
        with pytest.raises(SystemExit):
            cli.main(["multiplay", "--help"])
        usage = capsys.readouterr().out
        assert "frequency" in usage
        assert "random" in usage
        assert "random_forest" in usage

    def test_model_selection_shows_gate_verdict(self, monkeypatch, tmp_path, store, capsys) -> None:
        store.save_gate_evaluation(
            {
                "model_id": "random",
                "evaluated_at": "2026-12-14T00:00:00+00:00",
                "mean_model_return": 1.0,
                "mean_baseline_return": 0.9,
                "margin": 0.1,
                "significance": {"level": 0.95, "significant": True},
                "verdict": "passed",
                "noise_disclaimer_included": True,
                "low_confidence": False,
            }
        )
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--model", "random", "--seed", "7", "--json"])
        payload = json.loads(capsys.readouterr().out)
        assert code == 0
        assert payload["selection"]["source"] == "model"
        assert payload["selection"]["model_id"] == "random"
        assert payload["selection"]["seed"] == 7
        assert payload["gate_verdict"] == "passed"
        assert "historical noise" in payload["noise_disclaimer"]

    def test_model_never_evaluated_verdict_null(self, monkeypatch, tmp_path, store, capsys) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--model", "random_forest", "--seed", "7", "--json"])
        payload = json.loads(capsys.readouterr().out)
        assert code == 0
        assert payload["gate_verdict"] is None

    def test_markdown_records_seed(self, monkeypatch, tmp_path, store, capsys) -> None:
        """FR-002/FR-007: the human form carries the seed the JSON records (T018)."""
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--strategy", "random", "--seed", "42"])
        out = capsys.readouterr().out
        assert code == 0
        assert "seed 42" in out

    def test_markdown_records_model_seed(self, monkeypatch, tmp_path, store, capsys) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--model", "random", "--seed", "7"])
        out = capsys.readouterr().out
        assert code == 0
        assert "seed 7" in out

    def test_invalid_from_date_exit_2(self, monkeypatch, tmp_path, store, capsys) -> None:
        """FR-011: a malformed window date is a usage error, not a crash (T019)."""
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--numbers", "2,17,21,23,25,44,49", "--from", "nonsense"])
        captured = capsys.readouterr()
        assert code == 2
        assert "invalid --from date" in captured.err
        assert "nonsense" in captured.err
        assert captured.out == ""  # nothing produced

    def test_invalid_to_date_exit_2(self, monkeypatch, tmp_path, store, capsys) -> None:
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--numbers", "2,17,21,23,25,44,49", "--to", "20241399"])
        captured = capsys.readouterr()
        assert code == 2
        assert "invalid --to date" in captured.err

    def test_model_never_evaluated_markdown_states_it(
        self, monkeypatch, tmp_path, store, capsys
    ) -> None:
        """US2/AC3: an unverified model's pick must be labelled as such (T020)."""
        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        code = cli.main(["multiplay", "--model", "random_forest", "--seed", "7"])
        out = capsys.readouterr().out
        assert code == 0
        assert "never evaluated" in out
        assert "historical noise" in out

    def test_fifteen_numbers_full_history_within_five_seconds(
        self, monkeypatch, tmp_path, store, capsys
    ) -> None:
        """SC-003: the largest selection (5,005 six-number subsets) stays in the
        same performance envelope as the statistical report (T022)."""
        import time

        monkeypatch.setenv("HUNCH_DB", str(tmp_path / "hunch.sqlite3"))
        numbers = ",".join(str(n) for n in range(1, 16))
        start = time.perf_counter()
        code = cli.main(["multiplay", "--numbers", numbers, "--json"])
        elapsed = time.perf_counter() - start
        payload = json.loads(capsys.readouterr().out)
        assert code == 0
        assert payload["size"] == 15
        assert payload["cost"] == 5005 * 5.0  # C(15,6)=5005 plays x S/ 5.00
        assert elapsed < 5.0

    def test_plan_output_unchanged_by_multiplay(self, monkeypatch, tmp_path, store, capsys) -> None:
        # FR-009 advisory boundary: multiplay leaves no trace in plan output
        from hunch.reports.render import build_report, render_markdown

        before = render_markdown(build_report(store))
        cli.main(["multiplay", "--numbers", "2,17,21,23,25,44,49"])
        capsys.readouterr()
        after = render_markdown(build_report(store))
        assert before == after
