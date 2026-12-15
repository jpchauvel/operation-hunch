"""T063: `hunch backtest --strategy` accepts only `default` per contracts/cli.md."""

from __future__ import annotations

import pytest

from hunch.cli import main


class TestStrategyArgument:
    def test_valid_default_strategy(self, monkeypatch) -> None:
        monkeypatch.setenv("HUNCH_DB", "/nonexistent/hunch.sqlite3")
        # argument validation must pass; the command then fails on the missing
        # store (precondition/runtime), which is fine for this check
        try:
            main(["backtest", "--strategy", "default", "--seed", "7"])
        except SystemExit as exc:
            raise AssertionError("usage error raised for --strategy default") from exc
        except Exception:
            pass

    def test_unknown_strategy_value_is_usage_error(self, capsys) -> None:
        with pytest.raises(SystemExit) as excinfo:
            main(["backtest", "--strategy", "turbo", "--seed", "7"])
        assert excinfo.value.code == 2
        assert "invalid choice" in capsys.readouterr().err
