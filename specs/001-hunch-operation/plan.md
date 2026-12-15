# Implementation Plan: Hunch Operation

**Branch**: `001-hunch-operation` | **Date**: 2026-12-15 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/001-hunch-operation/spec.md`

## Summary

Build the Operation Hunch advisory harness: ingest the complete La Tinka draw history into a canonical local store, compute the must-have statistical metrics and uniformity tests, generate per-draw **Play Plans** (EV-Timing play/skip flag, split-risk-heuristic number picks, budget-derived stake), evaluate **Hunch Models** through the walk-forward **Gate** against a uniform-random baseline, and keep a **Play Log** of actually purchased plays. Technical approach: a single Python CLI package with a deterministic statistics core (pandas/numpy/scipy), a SQLite canonical store, a requests/BeautifulSoup scraper with recorded HTML fixtures, a scikit-learn Random Forest as the first Hunch Model candidate, pytest-bdd for the behavior-heavy acceptance criteria, and an LLM rationale layer (Kilo/Globant, OpenAI-compatible) that only interprets computed JSON and is post-validated for numeric traceability.

## Technical Context

**Language/Version**: Python 3.15, uv-managed (pinned via `.python-version`; wheel availability verified — no floor downgrade needed)

**Primary Dependencies**: pandas 3.1.2, numpy, scipy 1.18.1, scikit-learn 1.10.0 (RF candidate), requests + beautifulsoup4 (scraper), openai SDK (OpenAI-compatible client pointed at the Kilo/Globant endpoint), argparse (stdlib CLI), pytest 9.2.0 + pytest-bdd 9.0.1, mypy, ruff 0.17.7, pre-commit + gitleaks

**Storage**: SQLite canonical store under `data/` (gitignored); curated fixture snapshots under `tests/fixtures/` (committed)

**Testing**: pytest with pytest-bdd; four layers per constitution (unit / integration / system / BDD); red-green discipline

**Target Platform**: CLI on macOS (dev) and Linux (CI); text-in/text-out

**Project Type**: cli

**Performance Goals**: Play Plan < 1 min; statistical report < 1 min; full-history Backtest < 5 min (per SC-002/SC-003/SC-004)

**Constraints**: advisory-only — no operator credentials, no purchasing paths; all randomness seeded and recorded; LLM receives only structured computed output and its numeric claims are post-validated against that output; API credentials exclusively via `KILO_API_KEY` environment variable

**Scale/Scope**: ~2,700+ Draws since inception, 2 per week; single user; 6 CLI capabilities (ingest, report, plan, backtest, log, metrics)

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Status | Evidence in design |
|-----------|--------|--------------------|
| I. Deterministic Core, AI at the Front | ✅ Pass | All metrics/selection in deterministic modules; LLM layer is a leaf that consumes metrics JSON and emits rationale only; FR-013 traceability enforced by a post-generation numeric-claims check (§ contracts) |
| II. The Gate Is Non-Negotiable | ✅ Pass | Gate module blocks model influence on plans unless walk-forward Backtest beats baseline in mean AND 95% bootstrap significance; pass/fail + margins reported every run (ADR 0001) |
| III. Advisory-Only Boundary | ✅ Pass | No purchase/credential code path exists in any module; Play Log records purchases for human execution (ADR 0002) |
| IV. CLI Text I/O | ✅ Pass | argparse, one subcommand per capability; `--json` structured output on stdout; errors on stderr with non-zero exit codes |
| V. Simplicity (YAGNI) | ✅ Pass | stdlib argparse over CLI frameworks; SQLite over a database server; no queue/scheduler; RF candidate is the only model |
| VI. Reproducibility | ✅ Pass | numpy PCG64 seeded RNG, seed recorded in every output; idempotent ingestion; fixture-pinned tests |
| Test Strategy (4 layers + red/green) | ✅ Pass | tests/unit, tests/integration, tests/system, tests/bdd (pytest-bdd Gherkin for EV-Timing, Gate, Play Plan composition) |
| Tooling constraints | ✅ Pass | uv-managed 3.15 (verified), pre-commit suite per constitution, gitignore policy honored — **API token excluded from all tracked files** |

## Project Structure

### Documentation (this feature)

```text
specs/001-hunch-operation/
├── plan.md              # This file (/speckit.plan command output)
├── research.md          # Phase 0 output (/speckit.plan command)
├── data-model.md        # Phase 1 output (/speckit.plan command)
├── quickstart.md        # Phase 1 output (/speckit.plan command)
├── contracts/           # Phase 1 output (/speckit.plan command)
└── tasks.md             # Phase 2 output (/speckit.tasks command - NOT created by /speckit.plan)
```

### Source Code (repository root)

```text
pyproject.toml            # uv-managed project; deps, tool config (ruff, mypy, pytest)
.python-version           # 3.15 (uv-managed)
src/hunch/
├── cli.py                # argparse entry: ingest|report|plan|backtest|log|metrics
├── rng.py                # seeded RNG (numpy PCG64) shared by plan, gate, and models
├── ingest/               # scraper + normalization into the canonical store
├── store/                # SQLite canonical store access + schema migrations
├── metrics/              # frequency, gaps, spreads, rollover, payout ratio
├── stats/                # uniformity tests (chi-square/multinomial)
├── strategy/             # EV-Timing, split-risk heuristic, bankroll policy
├── models/               # Hunch Model interface + Random Forest candidate
├── gate/                 # Backtest engine, random baseline, Gate verdict
├── plan/                 # Play Plan composition + traceability validation
├── playlog/              # Play Log recording + performance measurement
├── reports/              # Markdown/JSON rendering
└── llm/                  # Kilo/Globant client; rationale assembly + numeric-claim validation
tests/
├── unit/                 # pure logic, sub-second
├── integration/          # scraper↔store, report generation, Gate over fixtures
├── system/               # end-to-end pipeline against pinned snapshot
├── bdd/
│   ├── features/         # Gherkin: ev_timing.feature, gate.feature, play_plan.feature
│   └── steps/
└── fixtures/             # committed pinned history snapshots + recorded HTML
data/                     # gitignored runtime store
```

**Structure Decision**: Single project (Python CLI package `src/hunch/` with layered modules); no services, no frontend — advisory-only and CLI-text-I/O principles make a monolith package the simplest shape that satisfies the constitution.

## Complexity Tracking

> No constitution violations to justify — all gates pass by design.

## Post-Design Constitution Re-Check (after Phase 1)

- **I** — LLM is invoked only after deterministic artifacts exist; contracts define the metrics JSON hand-off and a numeric-claims traceability check that rejects ungrounded rationales. ✅
- **II** — `gate/` is the only writer of model Gate status; `plan/` reads it and excludes failed models. Verdict + margins + noise disclaimer are contract-mandated output. ✅
- **III** — no HTTP client to operator account surfaces exists anywhere in `src/`; scraper is read-only public results. Play Log write path is human-invoked. ✅
- **IV** — every capability = one argparse subcommand, `--json` flag, stdout/stderr split, documented exit codes. ✅
- **V** — dependencies limited to the verified stack; argparse (stdlib) chosen over CLI frameworks; no new abstractions beyond the module list above. ✅
- **VI** — seed recorded in all outputs; ingestion idempotency contract-tested; fixture datasets pinned in `tests/fixtures/`. ✅
