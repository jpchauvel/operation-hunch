# AGENTS.md

Instructions for AI coding agents working in this repository.

## Commands

```bash
uv sync --group dev                                  # install (Python >=3.15, uv-managed)
uv run pytest -q                                     # full suite (~2 s, no services needed)
uv run pytest tests/unit/test_ev_timing.py -q        # one file
uv run pytest tests/unit/test_ev_timing.py::test_name  # single test
uv run hunch --help                                  # CLI entrypoint (src/hunch/cli.py)
```

CI runs exactly: `ruff check .`, `ruff format --check .`, `mypy` (bare — `files = ["src"]`
in pyproject), gitleaks, then `pytest -q`. **`ruff format --check` is a CI gate** — run
`uv run ruff format .` before committing (the tree once drifted 30 files past it).
Suggested order: format → lint → mypy → test.

## Where things live

- Package: `src/hunch/` — `cli.py` wires seven subcommands (`ingest`, `report`, `metrics`,
  `plan`, `backtest`, `log`, `multiplay`) onto `store/` (SQLite), `ingest/`, `metrics/`,
  `strategy/`, `plan/`, `gate/`, `playlog/`, `models/`, `llm/`.
- Active feature artifacts: `specs/001-hunch-operation/` (spec.md, plan.md, tasks.md,
  contracts/cli.md, data-model.md, research.md, quickstart.md) and
  `specs/002-cli-multi-play/` (adds the `hunch multiplay` command: contracts/cli.md,
  research decisions D1–D6, tasks with two Convergence phases). `docs/specs/` and
  `docs/adr/` are older material. Governing constraints: `.specify/memory/constitution.md`.
- BDD (pytest-bdd): `tests/bdd/features/*.feature` + `tests/bdd/steps/`.

## Hard rules (from the constitution — violations are revert-worthy)

- **Advisory-only**: no code path may purchase or place bets. `hunch log add` only records
  plays the human already bought.
- **Gate-only model influence**: models that failed the Gate must not appear in
  `models_consulted` and must not shape plan recommendations.
- **Determinism (SC-006)**: seeded commands (`plan`, `backtest`) must be byte-identical for
  the same seed, and the seed must be recorded in the output. Statistics-only code takes no
  RNG.
- **No peeking**: retrospective plans and walk-forward training may only consume draws
  strictly preceding the target date. Regimes bound backtest training windows.
- **Exit codes**: `0` ok, `1` runtime (`HunchError`), `2` usage (`UsageError` in
  `src/hunch/errors.py` — invalid selections, unknown ids, seed on a deterministic
  strategy, malformed `--from/--to` dates), `3` unmet precondition (`PreconditionError`),
  e.g. settling before the official result is ingested or analyzing an empty store.

## Gotchas

- **Draw dataclass**: always pass `boliyapa`, `si_o_si`, `pozo_amount`, `prize_tiers` by
  keyword — positional order is `draw_number, draw_date, numbers, boliyapa, si_o_si,
  pozo_amount, prize_tiers, regime_id, ingested_at`.
- **pytest-bdd**: `@scenario` bindings go *after* the step definitions in a step file.
  Step-module fixtures are globally visible, so a step fixture named `store` collides with
  same-named fixtures elsewhere — use unique names (e.g. `stability_store`).
- **pytest-bdd parse**: `{x:f}` requires a decimal point — use `{x:g}` for values like
  `60000000`.
- **Integration tests** need a populated store: set `HUNCH_DB` to a tmp path and either run
  `hunch ingest --source-url tests/fixtures/results-page.html` or insert `Draw`s directly.
- **Uniformity tests**: seeds `11` and `3` in `tests/unit/test_uniformity.py` are
  empirically lucky (p >= 0.05); don't change them without re-verifying.
- **mypy**: `scipy.*` has an `ignore_missing_imports` override (stubs not installed). Do not
  add `openai`/`sklearn` there — their overrides need per-module `files` entries or mypy
  errors.
- **Strategy semantics** (Phase 10/11 convergence): stop-loss is evaluated against actual
  `cumulative_staked` (a `compose_plan` parameter), never `weekly_budget`; a stake above
  the cheapest simple play (S/ 5.00, `CHEAPEST_SIMPLE_PLAY` in
  `src/hunch/strategy/bankroll.py`) is applied only when the pozo exceeds
  `break_even_pozo`; `skip_on_low_ev` suppresses recommendations only on a *genuine*
  low-EV verdict — a missing-pozo skip (FR-010) still delivers the rest of the plan.
- **CLI contracts** are pinned in `specs/001-hunch-operation/contracts/cli.md` and
  `specs/002-cli-multi-play/contracts/cli.md`; e.g. `backtest --strategy` accepts only
  `default` (exit 2 otherwise). Model ids: `random`, `random_forest` (auto-registered).
  Selection strategies live in `src/hunch/strategy/selection.py` (`frequency` deterministic,
  `random` stochastic); unknown `--strategy`/`--model` ids are rejected by argparse
  `choices` (exit 2) before the handler's own UsageError branch ever runs.
- **`hunch multiplay` is read-only**: it never writes the store, Play Log, or any plan
  surface — tests assert this; keep it that way (FR-009 advisory boundary). Its
  `draws_analyzed` counts only draws carrying prize tiers (fixture store: 59 draws, 56
  scored). `hunch report` has no `--seed` by design — statistics-only code takes no RNG.
- **Inserting Draws directly in tests**: `draws.regime_id` is NOT NULL — copy `regime_id`
  from an existing fixture draw or validation fails.
- **Secrets**: `KILO_API_KEY` is read from the environment only and must never be committed
  or logged. A gitignored local `.env` trips `gitleaks --no-git` — expected; git mode is
  clean.
- **Docs links**: `python3 scripts/check_docs_links.py` validates relative markdown links
  (excluding `.specify/` and `.agents/`); run it after moving files.
