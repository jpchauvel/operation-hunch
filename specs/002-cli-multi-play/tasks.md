---
description: "Task list for 002-cli-multi-play"
---

# Tasks: CLI Multi-Play Exposure with Selectable Strategies

**Input**: Design documents from `/specs/002-cli-multi-play/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/cli.md, quickstart.md

**Tests**: Included — the governing constitution's Test Strategy requires automated
red/green evidence for every feature change, and SC-002/SC-005 name automated
verification explicitly.

**Organization**: Tasks are grouped by user story. US1 (explicit-selection analysis) is
a standalone MVP; US2 (strategies/models + seed) builds on US1's command surface.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to ([US1], [US2])
- Exact file paths included in every description

## Path Conventions

Single-package CLI harness (unchanged from 001): code in `src/hunch/`, tests in
`tests/unit|integration|bdd/`, feature artifacts in `specs/002-cli-multi-play/`.

---

## Phase 1: Setup

- [X] T001 [P] Add `UsageError(HunchError)` to `src/hunch/errors.py` and map it to exit
  code 2 in the CLI dispatcher in `src/hunch/cli.py` (currently every `HunchError` maps
  to exit 1; `PreconditionError` keeps exit 3) per `contracts/cli.md` and
  `research.md` D5
- [X] T002 [P] Create the selection value objects in `src/hunch/strategy/selection.py`:
  `MultiPlaySelection` dataclass with `numbers` (sorted), `source`
  (`user|strategy|model`), `strategy_id`, `model_id`, `seed` exactly as constrained in
  `data-model.md` `MultiPlaySelection.numbers/.source/.strategy_id/.model_id/.seed`;
  validate on construction — duplicates, out-of-pool (Pool = 1..`POOL_SIZE`), and size
  outside 7–15 raise `ValueError` (the CLI layer maps these to `UsageError`/exit 2,
  `research.md` D5)

## Phase 2: Foundational

- [X] T003 Create the selection-strategy registry in `src/hunch/strategy/selection.py`
  (`register`/`get`/`known_strategy_ids` mirroring `src/hunch/models/registry.py`) with
  the `SelectionStrategy` shape from `data-model.md SelectionStrategy` — including the
  `stochastic` flag that gates `--seed` acceptance — registering no strategies yet
  (strategies arrive in US2); unit-test registry behaviour in
  `tests/unit/test_multiplay_selection.py`

**Checkpoint**: registry importable, `UsageError` reachable from the CLI (exit 2).

---

## Phase 3: User Story 1 — Analyze My Own Multi-Play Selection (Priority: P1)

**Goal**: a player can run `hunch multiplay --numbers n,n,...` for any valid 7–15
selection and get the full analysis in md/json without running `hunch report`.

**Independent Test**: ingest the deterministic fixture store, run
`hunch multiplay --numbers 2,17,21,23,25,44,49`, verify cost/returns/comparison against
`analyze_multiplay`'s documented math and the exit-code table in `contracts/cli.md`.

### Tests (red first)

- [X] T004 [US1] Write failing unit tests in `tests/unit/test_multiplay_cli.py`:
  selection validation classes (duplicate, out-of-pool per `data-model.md`
  `MultiPlaySelection.numbers`, size <7 and >15 → `ValueError` from the value object);
  analysis figures equal `metrics.multiplay.analyze_multiplay` output for the same
  selection over the fixture store
- [X] T005 [US1] Write failing integration tests in
  `tests/integration/test_multiplay_cli.py`: happy path exit 0 with cost/return/
  comparison/draws_analyzed in stdout (markdown), JSON form carrying every human figure
  (FR-002), `--from/--to` window restricting `draws_analyzed` (FR-004), empty-store run
  exits 3 with the store message, each invalid selection exits 2 with the FR-003
  message wording from `contracts/cli.md`
- [X] T006 [US1] Write failing BDD feature `tests/bdd/features/multiplay.feature` +
  steps in `tests/bdd/steps/` covering the US1 acceptance scenarios (analyze valid
  selection → figures shown; invalid selection → usage error, nothing produced)

### Implementation

- [X] T007 [US1] Wire the `multiplay` subcommand into `src/hunch/cli.py`: parser with
  `--numbers`, `--from/--to`, `--stake`, `--format md|json`, `--json` per
  `contracts/cli.md`; parse `--numbers` into `MultiPlaySelection(source="user")`
  (converting its `ValueError`s to `UsageError`), load draws from the store over the
  window, exit 3 via `PreconditionError` when no draws or no prize tiers (FR-005),
  compute via the existing `hunch.metrics.multiplay.analyze_multiplay`
- [X] T008 [US1] Render US1 output in the handler per `contracts/cli.md` stdout shapes:
  markdown block and JSON object carrying `selection` provenance
  (`data-model.md MultiPlaySelection.source`) and the literal `advisory_notice`
  line (`data-model.md MultiPlayAnalysis.advisory_notice`); verify the green run of
  T004–T006

**Verification**: run the quickstart "Analyze my own selection" and "error paths"
scenarios from `specs/002-cli-multi-play/quickstart.md` end-to-end.

---

## Phase 4: User Story 2 — Strategies, Models, and Seed (Priority: P2)

**Goal**: the user can request a *proposed* selection (`--strategy`/`--model`) instead
of numbers; stochastic proposers honour and record `--seed`; models display their Gate
verdict; advisory boundary intact.

**Note**: depends on Phase 3 (the command surface exists) and Phase 2 (registry).

### Tests (red first)

- [X] T009 [US2] Write failing unit tests in
  `tests/unit/test_multiplay_selection.py`: `frequency` selection equals the report's
  top-N most-frequent numbers with ties broken by smaller number and is byte-stable
  across runs; `random` strategy with the same seed returns the same selection and
  records it (`data-model.md MultiPlaySelection.seed`); seedless random strategy
  generates and records a fresh seed
- [X] T010 [US2] Write failing CLI tests: `--seed` with `--strategy frequency` → exit 2
  naming the strategy (FR-007); unknown `--strategy`/`--model` id → exit 2 listing
  valid options (SC-004); `--numbers` together with `--strategy`/`--model` → exit 2
  (`data-model.md MultiPlaySelection.source` mutual exclusion); `--help` output lists
  strategies and models (FR-006, SC-004); same seed byte-identical stdout across runs
  (FR-010)
- [X] T011 [US2] Write failing integration tests for model-proposed selections
  (`tests/integration/test_multiplay_cli.py`): output shows the model id and its latest
  Gate verdict from the store accessor (`data-model.md MultiPlayAnalysis.gate_verdict`)
  plus the noise disclaimer (`constitution II`); plan-boundary test — `hunch plan`
  output byte-identical before/after any `hunch multiplay` run (FR-009)

### Implementation

- [X] T012 [US2] Implement `frequency` (deterministic; top-N by frequency in the analyzed
  window, ties → smaller number, mirroring the report's selection) and `random`
  (uniform seeded draw via `hunch.rng.make_rng`) strategies in
  `src/hunch/strategy/selection.py` against the Phase-2 registry; make T009's tests green
- [X] T013 [US2] Add the optional `propose_selection(store, rng, count=7)` hook to
  `HunchModel` in `src/hunch/models/base.py` (default: seeded uniform sample) so any
  registered model can propose a selection; implement `RandomModel.propose_selection`
  using `hunch.rng.sample_numbers`
- [X] T014 [US2] Extend the `multiplay` parser in `src/hunch/cli.py` with `--strategy`,
  `--model`, `--seed` and the ambiguity rules from `research.md` D3/D5 (exactly one
  source; seed only for stochastic proposers); resolve Gate verdicts via the store's
  latest-evaluation accessor and attach `gate_verdict` + `noise_disclaimer` to the
  payload (`data-model.md MultiPlayAnalysis.gate_verdict/.noise_disclaimer`); record
  the seed in both renderings; make T011–T013 green

**Checkpoint**: US2 independently demonstrable — seeded reruns byte-identical, help
discoverable, Gate verdicts displayed.

---

## Phase 4: Polish & Cross-Cutting Concerns

- [X] T015 [P] Document `hunch multiplay` in `README.md` (usage block entry + short
  subsection covering selection vs strategy/model sources, `--seed` semantics, and the
  advisory-only notice), consistent with `contracts/cli.md`
- [X] T016 Run every quickstart scenario in `specs/002-cli-multi-play/quickstart.md`
  end-to-end against the fixture store and record results in
  `specs/002-cli-multi-play/quickstart-results.md`; then run the full gate suite:
  `uv run ruff format .`, `uv run ruff check .`, `uv run mypy`, `uv run pytest -q`,
  `python3 scripts/check_docs_links.py`
- [X] T017 Verify the advisory boundary mechanically: add an integration assertion that a
  full `hunch multiplay` run over the fixture store produces a `git`-clean store
  (read-only invariant) and does not appear anywhere in `hunch plan` output; mark
  spec SC-001..SC-005 satisfied in the run notes

---

## Dependencies

- Phase 1 (T001–T002) → Phase 2 (T003) → Phase 3 US1 (T004–T008) → Phase 4 US2
  (T009–T014) → Phase 5 (T015–T016)
- US2 depends on US1's CLI surface (the command exists) but not on any US1 *test*
  beyond the shared value objects
- T015–T016 last (docs + end-to-end validation)

## Parallel Execution Examples

- **Phase 1**: T001 (`errors.py` + dispatcher) and T002 (`strategy/selection.py`
  value objects) touch disjoint files → parallel
- Phase 3: T004–T006 are test files (red) → writable in parallel once T003 lands;
  T007 (cli.py) is the single implementation touchpoint → sequential after tests
- Phase 4: T012 (`strategy/selection.py`) and T011 (`models/base.py`) are disjoint
  files → parallelizable; T014 (cli.py flags) depends on both
- T015 (README) parallelizable with any story phase after contracts exist

## Implementation Strategy

- **MVP first**: Phases 1–3 (T001–T008) deliver US1 end-to-end — a working,
  independently testable `hunch multiplay --numbers …` command. Ship and validate with
  the quickstart before touching US2.
- **Incremental**: US2 adds proposers without touching the US1 selection path
  (`--numbers` keeps working identically; ambiguity rules only *reject* new ambiguous
  combinations).
- **Validation loops**: every story ends with its integration test green and the
  constitution's four gate layers (ruff, format, mypy, pytest) clean before commit.

## Phase 5: Convergence

- [X] T018 Record the seed in the markdown rendering of `hunch multiplay` in
  `src/hunch/cli.py` (`_render_multiplay_markdown`): when `selection.seed` is
  non-null, show it alongside the selection/source line so the human form carries
  every figure the JSON carries (FR-002), keeping FR-007's "seed recorded in the
  output" true on the default path; extend the byte-identical integration test to
  assert the seed appears in markdown (partial)
- [X] T019 Map an invalid `--from`/`--to` date in `hunch multiplay` to the usage
  path: catch the `ValueError` from `_date.fromisoformat` in `_multiplay_window`
  (`src/hunch/cli.py`) and raise `UsageError` with a clear message (exit 2, errors
  to stderr, no traceback) instead of the current unhandled crash (exit 1) per
  FR-011 and the harness exit-code convention; test with `--from nonsense` (partial)
- [X] T020 Render an explicit Gate line for a never-evaluated model in
  `_render_multiplay_markdown` (`src/hunch/cli.py`): when `gate_verdict` is null on
  a model-source payload, show e.g. `Model 'random_forest' — latest Gate verdict:
  never evaluated.` plus the noise disclaimer, so an unverified model's pick is never
  mistaken for a vetted one (US2/AC3, FR-008) (partial)
- [X] T021 Make `draws_analyzed` in `src/hunch/metrics/multiplay.py` count only
  draws actually scored (those carrying prize tiers), matching US1/AC1's "number of
  draws analyzed"; add a unit/integration test whose window mixes tiered and
  tier-less draws and asserts the count excludes the tier-less ones (partial)
- [X] T022 Add an automated SC-003 check: an integration test running a 15-number
  selection over the full fixture history asserts the analysis completes well under
  the five-second envelope (SC-003) (partial)
