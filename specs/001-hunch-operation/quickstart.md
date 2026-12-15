# Quickstart: Hunch Operation

**Feature**: 001-hunch-operation
Validation scenarios that prove the feature end to end. References: [contracts/cli.md](./contracts/cli.md) for exact command shapes, [data-model.md](./data-model.md) for entities, [spec.md](./spec.md) for requirements.

## Prerequisites

- uv (manages Python; the constitution forbids the Homebrew system Python)
- Network access only for live ingestion and LLM rationale generation; every test scenario below runs offline against committed fixtures

```bash
uv sync                 # creates .venv from .python-version (3.15) and resolves deps
uv run pre-commit install
uv run pre-commit install --hook-type pre-push
```

## Scenario 1 — Ingestion is idempotent and validated (SC-001, FR-004/005)

```bash
uv run hunch ingest --source-url tests/fixtures/results-page.html   # fixture-backed store
uv run hunch ingest --source-url tests/fixtures/results-page.html
```

Expected: first run reports `draws_ingested > 0`; second run reports `draws_ingested: 0` (idempotent); the embedded validation spot-check reports 100% match. Exit code `0` both times.

## Scenario 2 — Statistical report incl. uniformity verdict (SC-003)

```bash
uv run hunch report --format json > /tmp/report.json && python -m json.tool /tmp/report.json | head
```

Expected: single command, all must-have metrics present, `uniformity.verdict` present (`no_significant_deviation` is a valid, non-error outcome on uniform fixture data). Completes well under one minute on the fixture dataset.

## Scenario 3 — Play Plan with EV-Timing and traceable rationale (SC-002, SC-005, FR-010/012/013)

```bash
KILO_API_KEY=... uv run hunch plan --draw 2026-12-16 --seed 42 --json
uv run hunch plan --draw 2026-12-16 --seed 42 --json   # same seed → byte-identical (SC-006)
```

Expected: `ev_flag` computed from the pozo state; recommendations respect budget and the split-risk heuristic (no all-1–31 plays, no pattern sequences, heuristic labelled); every rationale number resolves via `traceability`; running twice with the same seed yields identical output. With `KILO_API_KEY` unset, the plan still succeeds with `rationale: "llm_unavailable"` — advisory output never depends on the LLM being reachable.

## Scenario 4 — Gate decides model influence (FR-008/009, SC-004)

```bash
uv run hunch backtest --model random_forest --seed 7 --json
```

Expected: walk-forward evaluation over the full history in under five minutes; `significance.verdict` at the 95% level; `noise_disclaimer` present in every result; a failed model provably stops appearing in subsequent `hunch plan` output (`models_consulted` empty).

## Scenario 5 — Play Log measures reality (FR-014)

```bash
uv run hunch log add --draw 2026-12-13 --numbers 5,12,23,34,41,50 --stake 5 --plan-id PP-2026-12-16
uv run hunch log settle --draw 2026-12-13
uv run hunch log performance
```

Expected: settled entries report matches and realized prize; `performance` reports cumulative staked and returns versus both the plan and the theoretical expectation. Nothing in this path contacts the operator (Principle III).

## Automated test suites (all four layers)

```bash
uv run pytest tests/unit -q          # sub-second
uv run pytest tests/integration -q   # scraper↔store, report, Gate over fixtures
uv run pytest tests/system -q        # end-to-end plan generation vs pinned snapshot
uv run pytest tests/bdd -q           # Gherkin: ev_timing.feature, gate.feature, play_plan.feature
```

Expected: all green; BDD scenarios are the executable acceptance criteria for EV-Timing, the Gate, and Play Plan composition.
