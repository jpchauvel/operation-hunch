# Implementation Plan: CLI Multi-Play Exposure with Selectable Strategies

**Branch**: `002-cli-multi-play` | **Date**: 2026-12-15 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/002-cli-multi-play/spec.md`

## Summary

Expose the existing Multi-Play analysis (currently a fixed-selection section inside
`hunch report`) as a first-class CLI command so a player can analyze any 7–15 number
selection they choose, and let them instead request a *proposed* selection from a named
strategy or registered Hunch Model — with a `--seed` parameter honoured by stochastic
strategies (recorded in output, byte-identical re-runs) and Gate verdicts displayed for
models. The analysis stays read-only and advisory-only: it never feeds Play Plan
composition (FR-009).

Technical approach: a new `hunch multiplay` subcommand wired in `src/hunch/cli.py`,
reusing `hunch.metrics.multiplay.analyze_multiplay` (computation already built and
tested in US6), a small selection-strategy registry beside the existing model registry,
and the existing seeded-RNG utility (`hunch.rng.make_rng`, constitution VI) for
stochastic selection. No store-schema changes; Gate verdicts are read via the store's
existing latest-evaluation accessor.

## Technical Context

**Language/Version**: Python 3.15 (uv-managed, same toolchain as 001-hunch-operation)

**Primary Dependencies**: numpy (PCG64 seeded RNG via `hunch.rng`), no new dependencies

**Storage**: existing SQLite store (`hunch.store.store.Store`), read-only for this
feature — no schema changes

**Testing**: pytest (+ pytest-bdd layers as in the harness); unit → integration →
system, TDD red/green per constitution

**Target Platform**: CLI (macOS/Linux), single process

**Project Type**: library/cli (existing single-package harness)

**Performance Goals**: full-history analysis with the largest selection (15 numbers =
5,005 six-number subsets) completes in under five seconds (SC-003) — the same envelope
as `hunch report` (< 1 minute budget, actual sub-second)

**Constraints**: byte-identical output for identical inputs + seed (FR-010,
constitution VI); statistics-only strategies must reject `--seed`; advisory-only output
(FR-009); exit codes 0/1/2/3 (constitution IV)

**Scale/Scope**: one new CLI subcommand, one new module (selection strategies),
reuse of the model registry and Multi-Play math; two user stories, 11 FRs

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principle | Verdict | Evidence |
|---|---|---|
| I. Deterministic Core, AI at the Front | PASS | Selection strategies and analysis are deterministic given inputs (+seed); LLM layer untouched — no AI-supplied numbers |
| II. The Gate Is Non-Negotiable | PASS | Feature only *displays* Gate verdicts via the store's existing accessor; `gate/` remains the sole verdict writer; no plan influence (FR-008/FR-009) |
| III. Advisory-Only Boundary | PASS | Output is informational; no purchase path, no Play Log writes; output states it never alters Play Plans (FR-009) |
| IV. CLI Exit Codes | PASS | 0 ok, 2 usage (invalid selection, unknown strategy, seed on deterministic strategy), 3 unmet precondition (empty store), 1 runtime |
| V. YAGNI | PASS | Reuses `analyze_multiplay`, `models.registry`, `hunch.rng`; no new storage, no new service |
| VI. Reproducibility | PASS | Seeded strategies flow through `make_rng`; seed recorded in output (FR-007); statistics-only strategies reject a seed (documented in research.md D4) |

**Post-Phase-1 re-check**: no violations introduced — design adds one pure module and
one CLI parser; store remains read-only; `models_consulted` / Play Plan composition
untouched (see Complexity Tracking: empty).

## Project Structure

### Documentation (this feature)

```text
specs/002-cli-multi-play/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/
│   └── cli.md           # `hunch multiplay` grammar, output shapes, exit codes
└── tasks.md             # Phase 2 output (/speckit.tasks — NOT created here)
```

### Source Code (repository root)

```text
src/hunch/
├── cli.py               # + `multiplay` subcommand parser & handler
├── metrics/
│   └── multiplay.py     # existing analyze_multiplay (reused, unchanged math)
├── strategy/
│   └── selection.py     # NEW: selection-strategy registry (frequency, random)
├── models/
│   ├── base.py          # + optional selection-proposal hook on HunchModel
│   └── registry.py      # reused as-is (model ids discoverable)
├── rng.py               # existing seeded-RNG utility (reused, unchanged)
└── errors.py            # + UsageError (exit 2) if not already present

tests/
├── unit/                # selection strategies, validation, seed semantics
├── integration/         # end-to-end command runs over the fixture store
└── bdd/                 # one feature file: analyze-own-selection journey
```

**Structure Decision**: extend the existing single-package CLI layout — no new top-level
package. The selection-strategy registry mirrors `models/registry.py` (same pattern,
same vocabulary), and the analysis core is the already-tested
`metrics/multiplay.analyze_multiplay`; only selection proposal, validation, and
rendering are new.

## Complexity Tracking

> **Fill ONLY if Constitution Check has violations that must be justified**

No violations — table intentionally empty.
