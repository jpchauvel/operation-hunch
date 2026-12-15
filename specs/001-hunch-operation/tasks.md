# Tasks: Hunch Operation

**Input**: Design documents from `/specs/001-hunch-operation/`

**Prerequisites**: plan.md (required), spec.md (required for user stories), research.md, data-model.md, contracts/

**Tests**: MANDATORY for this feature — the constitution makes red/green discipline non-negotiable; every story phase writes its tests first.

**Organization**: Tasks are grouped by user story to enable independent implementation and testing of each story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (e.g., US1, US2, US3)
- Include exact file paths in descriptions

## Path Conventions

Single project (per plan.md): `src/hunch/` package, `tests/` at repository root, `data/` gitignored runtime store.

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Project initialization and basic structure

- [X] T001 Initialize uv-managed Python 3.15 project: create `pyproject.toml` (deps per plan.md: pandas, numpy, scipy, scikit-learn, requests, beautifulsoup4, openai; dev: pytest, pytest-bdd, mypy, ruff) and `.python-version` pinned to 3.15
- [X] T002 Configure ruff, mypy, pytest in `pyproject.toml`; create `.gitignore` per constitution (data/, reports, caches, .env — test fixtures remain tracked) and `.env.example` with `KILO_API_KEY`/`KILO_BASE_URL`/`KILO_MODEL` placeholders
- [X] T003 [P] Configure pre-commit in `.pre-commit-config.yaml`: ruff, mypy, gitleaks, hygiene hooks (trailing whitespace, EOF newline, YAML/TOML validity, large-file guard), docs-link check; unit suite on pre-push
- [X] T004 [P] Create CI workflow `.github/workflows/ci.yml`: lint, type check, secret scan, full test suite on every push; red build blocks merge
- [X] T005 [P] Create `src/hunch/` package skeleton with empty modules per plan.md structure (ingest, store, metrics, stats, strategy, models, gate, plan, playlog, reports, llm, cli.py)

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core infrastructure that MUST be complete before ANY user story can be implemented

**⚠️ CRITICAL**: No user story work can begin until this phase is complete

- [X] T006 Implement SQLite canonical store schema and access layer in `src/hunch/store/` (`schema.sql`, `store.py`): `draws` table with unique `draw_number`, nullable `boliyapa`/`si_o_si`/`pozo_amount`, prize-tier child rows, and `regimes` table — canonical definitions in `specs/001-hunch-operation/data-model.md` (`Draw.*`, `Regime.*`)
- [X] T007 [P] Implement seeded RNG utility in `src/hunch/rng.py`: numpy PCG64, explicit seed argument, seed value returned for recording in outputs (constitution Principle VI)
- [X] T008 [P] Implement CLI skeleton in `src/hunch/cli.py`: argparse subparsers `ingest|report|plan|backtest|log|metrics`, `--json` flag, exit codes 0/1/2/3, stdout/stderr split per `specs/001-hunch-operation/contracts/cli.md`
- [X] T009 [P] Commit fixture snapshots in `tests/fixtures/`: pinned draw-history dataset and recorded official-results HTML page (deterministic, version-controlled)
- [X] T010 Integration test: store round trip in `tests/integration/test_store.py` — write/read Draw with absent optional fields preserved as explicitly absent; regime rows persisted; unique draw_number enforced

**Checkpoint**: Foundation ready — user story implementation can begin.

---

## Phase 3: User Story 1 — Ingest and Preserve the Complete Draw History (Priority: P1) 🎯

**Goal**: complete official history ingested, idempotently, with gaps recorded and 100% spot-check validation.

**Independent Test**: `hunch ingest` against the fixture source twice — first run ingests N draws, second reports 0 new; validation reports 100% match (quickstart.md Scenario 1).

### Tests for User Story 1 (write FIRST, ensure they FAIL)

- [X] T011 [P] [US1] Unit tests in `tests/unit/test_ingest.py`: normalization enforces 6 distinct numbers within 1–53 (`data-model.md` `Draw.numbers`); unpublished fields stored explicitly absent (`data-model.md` `Draw.boliyapa`, `Draw.si_o_si`, `Draw.pozo_amount`); prize tiers nullable (`data-model.md` `Draw.prize_tiers`)
- [X] T012 [P] [US1] Integration test in `tests/integration/test_ingest_roundtrip.py`: fixture HTML → store counts, idempotent re-run, gap recording with reason, partial-draw rejection

### Implementation for User Story 1

- [X] T013 [P] [US1] Implement fetcher/parser in `src/hunch/ingest/scraper.py` (requests + beautifulsoup4, read-only public results pages — Principle III)
- [X] T014 [US1] Implement normalizer in `src/hunch/ingest/normalize.py`: raw page → Draw records honoring `Draw.numbers` and explicit-absence semantics (FR-002)
- [X] T015 [US1] Implement regime detection in `src/hunch/ingest/regimes.py`: pool-size/draw-count discontinuity opens a new regime per `data-model.md` `Regime.pool_size` and `Regime.draws_per_week` (discontinuity bounds form the effective date range)
- [X] T016 [US1] Implement idempotent incremental writer in `src/hunch/ingest/writer.py`: unique `draw_number`, gaps with reason, never store a partially scraped draw; each draw committed in a single transaction so concurrent runs serialize and the final store state is ordering-independent (spec race edge case)
- [X] T017 [US1] Implement validation spot-check in `src/hunch/ingest/validate.py`: configurable sample, 100% match, exit code 3 on mismatch (FR-004)
- [X] T018 [US1] Wire `hunch ingest` subcommand in `src/hunch/cli.py` (`--from-scratch`, `--source-url`, `--json`) per `specs/001-hunch-operation/contracts/cli.md`

**Checkpoint**: quickstart.md Scenario 1 passes — history trustworthy.

---

## Phase 4: User Story 2 — Generate the Statistical Report (Priority: P1)

**Goal**: one-request report with all must-have metrics and first-class uniformity verdicts.

**Independent Test**: `hunch report --format json` on the fixture store returns every metric section and a uniformity verdict in under one minute (quickstart.md Scenario 2).

### Tests for User Story 2 (write FIRST, ensure they FAIL)

- [X] T019 [P] [US2] Unit tests in `tests/unit/test_metrics.py`: frequency (full + trailing windows), last-seen gaps, sum/odd-even/low-high spreads, rollover/pozo growth, implied payout ratio per draw
- [X] T020 [P] [US2] Unit tests in `tests/unit/test_uniformity.py`: chi-square verdict `no_significant_deviation` on uniform synthetic data; `deviation_found` with statistical evidence on synthetic biased data (FR-007)
- [X] T021 [P] [US2] Integration test in `tests/integration/test_report.py`: full report from store in < 1 minute (SC-003), both md and json formats; re-running on identical inputs yields byte-identical output (SC-006)

### Implementation for User Story 2

- [X] T022 [P] [US2] Implement metric modules in `src/hunch/metrics/`: `frequency.py`, `gaps.py`, `spreads.py`, `rollover.py`, `payout.py` (trailing windows; regime-aware); payout metrics exclude draws with missing prize data and expose the exclusion count for disclosure (spec edge case, rendered by T024)
- [X] T023 [US2] Implement uniformity tests in `src/hunch/stats/uniformity.py`: scipy chi-square per research.md R-5; verdict enum with `no_significant_deviation` as a first-class result
- [X] T024 [US2] Implement report renderer in `src/hunch/reports/render.py`: Markdown + JSON outputs, uniformity verdict always present (FR-006/FR-007)
- [X] T025 [US2] Wire `hunch report` and `hunch metrics` subcommands in `src/hunch/cli.py` (`--from/--to/--regime`, `--format`, `--json`, `--kind`, `--window`) per `specs/001-hunch-operation/contracts/cli.md`

**Checkpoint**: quickstart.md Scenario 2 passes — analytics deliverable works standalone.

---

## Phase 5: User Story 3 — Generate a Play Plan for an Upcoming Draw (Priority: P1) 🎯

**Goal**: per-draw Play Plan: EV-Timing flag, budget-derived recommendations, split-risk notes, traceable rationale.

**Independent Test**: `hunch plan --draw ... --seed 42 --json` twice → byte-identical; recommendations obey budget + heuristic; every rationale number traceable; missing pozo → skip with annotation (quickstart.md Scenario 3).

### Tests for User Story 3 (write FIRST, ensure they FAIL)

- [X] T026 [P] [US3] BDD feature `tests/bdd/features/ev_timing.feature`: play/skip from pozo state; missing pozo → skip annotated "Pozo Millonario data unavailable" with rest of plan delivered (`data-model.md` `PlayPlan.ev_flag`)
- [X] T027 [P] [US3] BDD feature `tests/bdd/features/play_plan.feature`: budget-derived recommendation count; no all-1–31 play; no pattern sequences; heuristic labelled; same-seed byte-identical output (SC-006); retrospective labelling
- [X] T028 [P] [US3] Unit tests in `tests/unit/test_ev_timing.py`: EV components from pozo/rollover state (`data-model.md` `PlayPlan.ev_assessment`); skip-default on absent pozo (FR-010)
- [X] T029 [P] [US3] Unit tests in `tests/unit/test_strategy.py`: split-risk rules; bankroll knobs honoring `data-model.md` `StrategyConfiguration.per_draw_stake` (default = cheapest simple Play), `StrategyConfiguration.stop_loss` (FR-011, FR-018)
- [X] T030 [P] [US3] Integration test in `tests/integration/test_plan.py`: plan end-to-end < 1 minute (SC-002); every rationale numeric claim resolves via traceability map (SC-005); `KILO_API_KEY` unset → succeeds with `rationale: "llm_unavailable"`

### Implementation for User Story 3

- [X] T031 [P] [US3] Implement EV-Timing in `src/hunch/strategy/ev.py`: per-draw EV from pozo + rollover state; skip-with-annotation default when pozo absent (FR-010)
- [X] T032 [P] [US3] Implement split-risk heuristic in `src/hunch/strategy/split_risk.py`: Pool-wide spread, no all-1–31 plays, no forbidden patterns from an explicit versioned list in `src/hunch/strategy/patterns.py` — (1) ≥ 3 consecutive numbers, (2) arithmetic progressions of ≥ 4 numbers with step 2–10, (3) documented famous sequences: 1-2-3-4-5-6, 7-14-21-28-35-42, 5-10-15-20-25-30, 1-2-4-8-16-32 — heuristic labelled as such (FR-012)
- [X] T033 [US3] Implement bankroll policy in `src/hunch/strategy/bankroll.py`: weekly budget, per-draw stake default = cheapest simple Play, stop-loss, EV-driven skips honoring `data-model.md` `StrategyConfiguration.skip_on_low_ev`; larger stake only above the break-even pozo level per FR-011 (FR-011, FR-018)
- [X] T034 [US3] Implement Play Plan composition in `src/hunch/plan/compose.py`: recommendations honoring `data-model.md` `Recommendation.numbers`, `Recommendation.rationale`, `Recommendation.split_risk_note`, `Recommendation.traceability` (claim → computed_value map); consult only Gate-passed models (`PlayPlan.model_contributions`) (FR-013)
- [X] T035 [US3] Implement LLM rationale layer in `src/hunch/llm/client.py`: `openai` SDK with `KILO_BASE_URL` (default `https://api.clients.globant.com/chat/completions`), model `KILO_MODEL` (default `globant_dgx/GLM-5.3-Flash`), key from `KILO_API_KEY` env only, `temperature=0`; numeric-claims validator — ungrounded claim → one regeneration then exit 1; unset key → `rationale: "llm_unavailable"` degradation (FR-013, Principle I)
- [X] T036 [US3] Wire `hunch plan` subcommand in `src/hunch/cli.py`: `--draw`, `--budget`, `--stake`, `--plays` (explicit count override recorded as `recommendation_count_source: "explicit"` per FR-011), `--seed` recorded in `data-model.md` `PlayPlan.seed`, `--json`, `--allow-retrospective`, retrospective labelling per `specs/001-hunch-operation/contracts/cli.md`

**Checkpoint**: MVP complete — quickstart.md Scenario 3 passes; SC-001–SC-003, SC-005, SC-006 verifiable.

---

## Phase 6: User Story 4 — Evaluate a Hunch Model through the Gate (Priority: P2)

**Goal**: walk-forward Backtest + Gate verdict controls which models may influence plans.

**Independent Test**: synthetic model with real embedded bias passes; useless model fails; failed model absent from subsequent plans (quickstart.md Scenario 4).

### Tests for User Story 4 (write FIRST, ensure they FAIL)

- [X] T037 [P] [US4] BDD feature `tests/bdd/features/gate.feature`: good synthetic model passes, useless fails, failed model excluded from `models_consulted`, noise disclaimer present in every result (`data-model.md` `GateEvaluation.verdict`, `GateEvaluation.noise_disclaimer_included`)
- [X] T038 [P] [US4] Unit tests in `tests/unit/test_backtest.py`: walk-forward no-peeking invariant; bootstrap 95% significance verdict (Clarifications 2026-12-15); low-confidence flag on limited data (`data-model.md` `GateEvaluation.low_confidence`)
- [X] T039 [P] [US4] Integration test in `tests/integration/test_backtest.py`: full-history Backtest paired with uniform-random baseline in < 5 minutes (SC-004)

### Implementation for User Story 4

- [X] T040 [P] [US4] Implement Hunch Model interface + Random Forest candidate in `src/hunch/models/`: `base.py` (interface), `rf.py` (scikit-learn), `features.py` (date parts, frequency, recency, prize impact per research.md R-7)
- [X] T041 [US4] Implement walk-forward Backtest engine in `src/hunch/gate/engine.py`: training strictly precedes each simulated draw, regime boundaries never crossed, baseline pairing per `data-model.md` `BacktestRun.baseline_run` and outcome distribution per `BacktestRun.outcomes` (uniform random 6-of-53, same stake, recorded seed)
- [X] T042 [US4] Implement Gate verdict writer in `src/hunch/gate/verdict.py`: mean returns and margin per `data-model.md` `GateEvaluation.mean_model_return`, `GateEvaluation.mean_baseline_return`, `GateEvaluation.margin`, bootstrap significance, verdict per `data-model.md` `GateEvaluation.verdict`, low-confidence flag, mandatory noise disclaimer (FR-009); sole writer of Gate status
- [X] T043 [US4] Wire `hunch backtest` subcommand in `src/hunch/cli.py`: `--model ID | --strategy default`, `--from`, `--seed`, `--json` per `specs/001-hunch-operation/contracts/cli.md`
- [X] T044 [US4] Integrate exclusion in `src/hunch/plan/compose.py`: failed/never-passed models never contribute to Play Plans (completes FR-008 loop opened by T034)

**Checkpoint**: quickstart.md Scenario 4 passes — Gate enforced end to end.

---

## Phase 7: User Story 5 — Record Plays and Measure Real Performance (Priority: P2)

**Goal**: Play Log records human purchases; settlement and performance measurement close the advisory loop.

**Independent Test**: add → settle → performance reports correct realized outcomes vs plan and theoretical expectation (quickstart.md Scenario 5).

### Tests for User Story 5 (write FIRST, ensure they FAIL)

- [X] T045 [P] [US5] Integration test in `tests/integration/test_playlog.py`: add/list/settle/performance; settlement requires ingested official result (exit 3); lifecycle `recorded → settled` with `data-model.md` `PlayLogEntry.realized` null until settled
- [X] T046 [P] [US5] Unit tests in `tests/unit/test_settlement.py`: prize-tier matching arithmetic (matches count → prize mapping per `data-model.md` `PlayLogEntry.realized`), cumulative staked/returned totals, and variance-vs-theoretical-EV calculation (pure logic extracted from `src/hunch/playlog/performance.py`)

### Implementation for User Story 5

- [X] T047 [P] [US5] Implement Play Log storage in `src/hunch/playlog/store.py`: entries linked to Draws and Play Plans (`data-model.md` `PlayLogEntry.plan_ref`, nullable) with origin recorded per `data-model.md` `Play.source` (`plan` | `human`); no operator contact ever (Principle III)
- [X] T048 [US5] Implement settlement + performance in `src/hunch/playlog/performance.py`: matches/prize on settle; cumulative staked, realized returns, variance vs plan and theoretical EV (FR-014)
- [X] T049 [US5] Wire `hunch log add|list|settle|performance` subcommands in `src/hunch/cli.py` per `specs/001-hunch-operation/contracts/cli.md`

**Checkpoint**: quickstart.md Scenario 5 passes — real performance measurable.

---

## Phase 8: User Story 6 — Report Multi-Play Analysis (Priority: P3)

**Goal**: Multi-Play opportunities computed and reported; never alters plans.

**Independent Test**: Multi-Play analysis appears where fixture history triggers it; Play Plan output is byte-identical with the analysis present or absent.

### Tests for User Story 6 (write FIRST, ensure they FAIL)

- [X] T050 [P] [US6] Unit tests in `tests/unit/test_multiplay.py`: 7–15 number Multi-Plays vs simple plays honoring `data-model.md` `Play.kind` (`multi`) and the ≤ 15 bound on `Play.numbers`

### Implementation for User Story 6

- [X] T051 [US6] Implement Multi-Play analysis in `src/hunch/metrics/multiplay.py`: report-only, asserted non-interference with plan outputs (FR-017)
- [X] T052 [US6] Add Multi-Play section to report renderer in `src/hunch/reports/render.py` and prove plan non-interference via system test `tests/system/test_plan_stability.py`

**Checkpoint**: All six stories independently functional.

---

## Phase 9: Polish & Cross-Cutting Concerns

- [X] T053 [P] Update `README.md` usage section (six commands, LLM env vars, constitution pointer); verify docs-link check passes
- [X] T054 [P] Run full `specs/001-hunch-operation/quickstart.md` validation (all scenarios + four suites) and record results in the feature directory
- [X] T055 Security pass: `gitleaks` clean, no operator credentials or purchase code paths anywhere in `src/` (audit against Principle III), `KILO_API_KEY` only via environment
- [X] T056 Performance verification: report < 1 min, plan < 1 min, full-history backtest < 5 min (SC-002/SC-003/SC-004)
- [X] T057 Cross-cutting cleanup: ruff/mypy zero findings; seed recorded in all outputs audit (Principle VI); commit history organized per story checkpoints

---

## Phase 10: Convergence

- [X] T058 Fix stop-loss semantics in `src/hunch/plan/compose.py`: evaluate `stop_loss_reached` against actual cumulative staking (staked so far this budget period), never against `weekly_budget` — currently any `stop_loss <= weekly_budget` unconditionally zeroes recommendations (FR-018) (contradicts)
- [X] T059 Enforce larger-than-default stake rule in `src/hunch/plan/compose.py`: apply `--stake` above `CHEAPEST_SIMPLE_PLAY` only when the current pozo exceeds `break_even_pozo` (via `stake_above_default_allowed`), falling back to the default stake otherwise and recording the applied stake in the plan output (FR-011) (partial)
- [X] T060 Compute mean tier prizes only from draws preceding the target draw date in `src/hunch/plan/compose.py` so retrospective plans use no post-draw data (spec Edge Case: retrospective plans computed only from data preceding that draw) (partial)
- [X] T061 Add variance-vs-plan to Play Log performance in `src/hunch/playlog/performance.py`: compare realized outcomes (and stakes) against the referenced Play Plan's expectation via `plan_ref`, reported alongside the theoretical-EV variance (FR-014, US5/AC1) (partial)
- [X] T062 Honor `StrategyConfiguration.skip_on_low_ev` in `src/hunch/plan/compose.py`: when the EV-Timing flag is `skip` and the knob is enabled, suppress recommendations while still delivering the assessment (FR-018) (partial)
- [X] T063 Restrict `hunch backtest --strategy` to the value `default` per `specs/001-hunch-operation/contracts/cli.md`, exiting 2 on any other value (partial)

---

## Phase 11: Convergence

- [X] T064 Render the variance-vs-plan comparison in the human-readable `hunch log performance` output in `src/hunch/cli.py` (plan-expected prize, realized prize on plan-linked plays, variance) so both output modes report performance versus the Play Plan per FR-014 and `specs/001-hunch-operation/contracts/cli.md` (partial)

---

## Phase 12: Convergence

- [X] T065 Re-point ingestion at a reachable source: the pinned `DEFAULT_SOURCE_URL` (`https://www.tinka.pe/resultados-historicos`) now 301-redirects to a JS-rendered Angular SPA whose static HTML contains zero `<table>` elements, so live `hunch ingest` silently ingests nothing (verified in-browser); adopt the verified structured per-draw archive at `https://www.tinkaresultados.com/sorteos-historicos` (index page enumerates `jugada-<n>-del-<d-m-yyyy>` detail pages carrying draw number, date, winning numbers, Boliyapa, Sí o Sí, pozo and prize tiers), update `DEFAULT_SOURCE_URL`, and record browser-rendered live HTML fixtures (index + at least one detail page) under `tests/fixtures/live/` per FR-001 and the plan's scraper decision (contradicts)
- [X] T066 Add a per-draw-page source adapter in `src/hunch/ingest/scraper.py`: `parse_draw_index()` returning detail-page URLs and `parse_draw_page()` producing a raw row (`draw_number` from URL/H1, Spanish-format date converted to ISO, 6 winning numbers, `boliyapa`, `si_o_si`, `pozo_amount` from the "6 aciertos" prize row, `prizes` with canonical Sena/Cinco/Cuatro/Tres names plus separately named "+ boliyapa" variants — never merged or guessed, FR-002) that feeds `normalize_draw` unchanged; extend `ingest_source` to detect an index page (zero table rows + draw links present) and fetch each detail page, preserving the existing single-table parser and idempotence (FR-003, US1) (missing)
- [X] T067 Make `hunch ingest` disclose loudly when a reachable source yields zero parseable rows (today a silent `draws_ingested: 0, sampled: 0` indistinguishable from up-to-date): add an explicit "source produced no parseable rows - structure may have changed" gap/warning in both human and `--json` output per `specs/001-hunch-operation/contracts/cli.md` (FR-003) (partial)

---

## Phase 13: Convergence

- [ ] T068 Fix the unanchored `reports/` rule in `.gitignore` (intended for the repo-root local output dir) so it no longer excludes `src/hunch/reports/` — anchor it as `/reports/` — then commit the US2 report engine (`src/hunch/reports/__init__.py`, `src/hunch/reports/render.py`: `build_report`, `render_markdown` imported by `src/hunch/cli.py` and `tests/integration/test_report.py`) and verify `git ls-files` tracks all 43 `src/**/*.py` modules, restoring `hunch report` on fresh checkouts and clearing CI's ruff I001 failures (contradicts)
- [ ] T069 Add a source-tracking guard so a gitignored module can never silently vanish from checkouts again: extend `scripts/` with a check that fails when any `*.py` under `src/` or `tests/` matches a gitignore rule, and invoke it in the `.github/workflows/ci.yml` quality job before lint (partial)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: no dependencies — start immediately
- **Foundational (Phase 2)**: depends on Setup — **BLOCKS all user stories**
- **US1 (Phase 3)**: depends on Foundational only
- **US2 (Phase 4)**: depends on US1 (needs ingested Draws)
- **US3 (Phase 5)**: depends on US1 (Draws, pozo state); Gate-aware but valid without US4 (models_consulted empty)
- **US4 (Phase 6)**: depends on US1 + US2 (history and metrics substrate)
- **US5 (Phase 7)**: depends on US3 (plans to compare) + US1 (official results for settlement)
- **US6 (Phase 8)**: depends on US2 (reports) + US3 (stability check)
- **Polish (Phase 9)**: depends on all desired stories

### User Story Dependencies

- US1 → US2 → US3 form the MVP spine; US4/US5/US6 are independent of each other once their inputs exist
- Within each story: tests first (red) → models/services → CLI wiring → integration

### Parallel Opportunities

- Setup: T002–T005 in parallel
- US1: T011–T013 parallel; US2: T019–T022 parallel; US3: T026–T029 and T031–T032 parallel; US4: T037–T040 parallel; US5: T045–T047 parallel
- Stories US4/US5/US6 can proceed in parallel once US3's checkpoint is reached (single developer: sequential in priority order)

---

## Implementation Strategy

### MVP First (US1 → US2 → US3)

1. Complete Phase 1 + Phase 2 (foundation)
2. Phase 3 (US1) → validate with quickstart Scenario 1
3. Phase 4 (US2) → validate Scenario 2
4. Phase 5 (US3) → **STOP and VALIDATE: MVP demo with Scenario 3** (SC-001–SC-003, SC-005, SC-006)

### Incremental Delivery

- Add US4 → Gate governs model influence
- Add US5 → real-world measurement loop
- Add US6 → Multi-Play reporting (non-actionable by design)
- Each story is a green, independently demonstrable increment

### Notes

- Tests MANDATORY (constitution red/green): each story's test tasks precede implementation and must fail first
- [P] tasks = different files, no dependencies on incomplete tasks
- Commit after each task or logical group; stop at every story checkpoint to validate independently
