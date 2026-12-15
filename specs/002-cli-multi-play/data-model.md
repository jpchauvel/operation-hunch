# Data Model: CLI Multi-Play Exposure with Selectable Strategies

**Feature**: 002-cli-multi-play | **Date**: 2026-12-15

Read-only feature: no store-schema changes, no persisted entities. All new concepts are
in-memory value objects rendered into the command output. Existing entities are
referenced, not modified.

## New Entities

### MultiPlaySelection

The 7–15 number selection to analyze, with provenance.

| Field | Type | Rules |
|---|---|---|
| numbers | sorted list<int> | 7–15 distinct values from the **Pool** (1–53) |
| source | enum | `user` \| `strategy` \| `model` |
| strategy_id | str \| null | required when `source = strategy` (e.g. `frequency`, `random`) |
| model_id | str \| null | required when `source = model` (registry id, e.g. `random`) |
| seed | int \| null | present when and only when a stochastic proposer produced it; recorded in every output (FR-007/FR-010) |

Validation (FR-003): duplicates → usage error; out-of-pool → usage error; size < 7 or
> 15 → usage error. Both a user selection *and* a strategy/model given → usage error
(ambiguous request, research.md D5).

### SelectionStrategy

A named built-in rule proposing a selection over a draw window.

| Field | Type | Rules |
|---|---|---|
| id | str | registry key; `frequency` and `random` in scope |
| stochastic | bool | `false` → `--seed` forbidden (usage error); `true` → seed honoured/recorded |
| propose | function | (store, window, rng) → MultiPlaySelection; deterministic ones take no rng |

Registry pattern mirrors `models/registry.py`; the command lists known ids in help text
(FR-006, SC-004).

### MultiPlayAnalysis (in-memory result — extends the existing analysis payload)

Computed by the existing `analyze_multiplay` math; the command adds provenance and
Gate context around it.

| Field | Type | Source |
|---|---|---|
| selection | MultiPlaySelection | user input or proposer |
| size | int | len(numbers), 7–15 |
| cost | money | C(size, 6) × single-play stake (existing math) |
| multi_play_return | money | realized return of every 6-subset over analyzed draws |
| simple_play_return_best | money | best per-draw 6-subset return summed over draws |
| simple_play_cost | money | stake × draws analyzed |
| comparison_vs_simple | money | multi_return − simple_return − (cost − simple_cost) |
| draws_analyzed | int | draws in window with prize tiers |
| gate_verdict | str \| null | model source only: `passed`/`failed`/`low_confidence`/null (never evaluated) |
| noise_disclaimer | str | included whenever a model is consulted (constitution II) |
| advisory_notice | str | literal line: analysis never alters Play Plan recommendations (FR-009) |

Carries **no** Play Plan fields by construction (advisory boundary, FR-009).

## Reused Entities (read-only)

| Entity | Usage |
|---|---|
| `Draw` (store) | numbers + prize tiers feed the realized-return math; `POOL_SIZE` bounds validation |
| `GateEvaluation` (store) | latest verdict per model id, read via the existing store accessor; `gate/` remains the sole writer |

## State Transitions

None — the feature is a read-only computation; no entity it touches changes state.
