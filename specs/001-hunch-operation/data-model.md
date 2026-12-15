# Data Model: Hunch Operation

**Feature**: 001-hunch-operation | **Date**: 2026-12-15
Glossary terms are bolded; definitions live in [GLOSSARY.md](../../../GLOSSARY.md). Physical storage (SQLite) is named where contracts depend on persistence, per plan.md.

## Entities

### Draw

One official Tinka event.

| Field | Type | Rules |
|-------|------|-------|
| draw_number | integer | unique identifier assigned by the operator; uniqueness constraint |
| draw_date | date | one of the official draw days (Wednesday/Sunday); ordered |
| numbers | set<int> | exactly 6 distinct values from the **Pool** (1–53) |
| boliyapa | int \| null | from the **Pool**; null when operator does not publish it |
| si_o_si | int \| null | secondary draw result; null when unpublished |
| pozo_amount | money \| null | **Pozo Millonario** carried for this draw; null when unpublished |
| prize_tiers | list<TierResult> | winners count + prize amount per tier; each nullable when unpublished |
| regime_id | id | links to the game-structure regime in force (see Regime) |
| ingested_at | timestamp | ingestion provenance |

**Validation**: numbers ⊂ Pool, |numbers| = 6, all distinct; draw_number unique; money fields non-negative; unknown fields stored as explicitly absent (never imputed) per FR-002.

**Regime** (embedded entity): pool_size, draws_per_week, effective date range. A detected structure discontinuity closes the current regime and opens a new one; statistics and backtests never mix regimes (spec Edge Case).

### Play

A paid entry: one 6-number combination for a specific Draw.

| Field | Type | Rules |
|-------|------|-------|
| numbers | set<int> | exactly 6 distinct values from the Pool |
| draw_number | id → Draw | the Draw entered |
| kind | enum | `simple` \| `multi` (Multi-Play: 7–15 numbers) |
| stake | money | cost paid |
| source | enum | `plan` \| `human` — whether it came from a Play Plan or the user's own choice |

**Validation**: Multi-Play 6 < |numbers| ≤ 15; stake > 0.

### PlayPlan

Per-Draw advisory deliverable.

| Field | Type | Rules |
|-------|------|-------|
| draw_number | id → Draw | target Draw |
| created_at | timestamp | |
| ev_flag | enum | `play` \| `skip`; `skip` with annotation `pozo_unavailable` when current pozo is absent (FR-010) |
| ev_assessment | object | computed EV components + pozo/rollover state used |
| recommendations | list<Recommendation> | count derived from budget/stake (FR-011) |
| seed | int | recorded RNG seed (Principle VI) |
| model_contributions | list<model_id> | Hunch Models whose numbers influenced recommendations — only Gate-passed models may appear (FR-008) |

**Recommendation**: `numbers` (6 distinct Pool values), `rationale` (text; every numeric token must resolve via the map below), `split_risk_note` (heuristic-labelled), `traceability` (claim → computed value id). The traceability map is enforced by the traceability validator.

**State transitions**: none (immutable once produced; re-generation with same inputs + seed yields identical plan, SC-006).

### PlayLogEntry

Record of a Play actually purchased.

| Field | Type | Rules |
|-------|------|-------|
| entry_id | id | |
| draw_number | id → Draw | |
| numbers | set<int> | mirrors the purchased Play |
| stake | money | |
| purchased_at | date | |
| plan_ref | id → PlayPlan \| null | set when the play followed a plan recommendation |
| realized | object \| null | matches count, prize amount; populated after the Draw's official result is ingested |

**Lifecycle**: `recorded` → `settled` (official result ingested) ; `realized` is null until settled.

### HunchModel + GateEvaluation

| Field | Type | Rules |
|-------|------|-------|
| model_id | id | |
| kind | string | e.g. `random_forest`, `frequency_weighting` |
| parameters | object | hyperparameters, feature list |

**GateEvaluation** (result of running the Gate):

| Field | Type | Rules |
|-------|------|-------|
| model_id | id → HunchModel | |
| evaluated_at | timestamp | |
| mean_model_return / mean_baseline_return | money | realized prize money, walk-forward, no peeking |
| significance | object | bootstrap result, 95% verdict (Clarifications 2026-12-15) |
| margin | money | model − baseline mean |
| verdict | enum | `passed` \| `failed` |
| noise_disclaimer_included | bool | MUST be true (FR-009) |
| low_confidence | bool | true when evaluation spanned limited data (spec edge case) |

**State transitions**: HunchModel `unevaluated` → `passed` / `failed` on each Gate run; latest evaluation governs plan influence.

### BacktestRun

The spec's "Backtest" entity, persisted as a `BacktestRun` row (terminology note: "Backtest" is the capability; `BacktestRun` is the stored record).

| Field | Type | Rules |
|-------|------|-------|
| run_id | id | |
| subject | enum | `strategy` \| `hunch_model` |
| subject_id | id | |
| baseline_run | id | paired uniform-random baseline over identical window/stake |
| outcomes | distribution | realized returns (percentiles), theoretical EV reference line |
| duration | duration | MUST be < 5 min (SC-004) |
| seed | int | |

### StrategyConfiguration

Bankroll knobs (FR-018): weekly_budget, per_draw_stake (default = cheapest simple Play), stop_loss, skip_on_low_ev (from EV-Timing). All user-set; the system never widens stakes beyond what the pozo state justifies (FR-011).

## Relationships

- Draw 1—* Play ; Play *—1 PlayLogEntry ; PlayPlan 1—* Recommendation
- PlayPlan *—* HunchModel via model_contributions (Gate-passed only)
- HunchModel 1—* GateEvaluation (latest wins)
- BacktestRun *—1 HunchModel / strategy config
- Draw *—1 Regime

## Data volume / scale

~2,700+ Draws at inception, +104/year; fixture snapshots pinned in `tests/fixtures/`. Volume is trivial for SQLite and for in-memory pandas analysis (whole-history statistics well under the 1-minute report target).
