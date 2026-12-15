# CLI Contracts: Hunch Operation

**Feature**: 001-hunch-operation
One subcommand per capability (Principle IV). All commands: results on stdout, errors on stderr, `--json` switches structured output. Exit codes: `0` success; `1` runtime error; `2` usage error; `3` unmet precondition (e.g. store not initialized). Deterministic commands accept `--seed` and record the seed used in their output.

Common types: `Numbers = [int, …]` (subset of 1–53); `Money = decimal` (soles); timestamps are ISO-8601.

## `hunch ingest`

Updates the canonical store from the official results source.

```
hunch ingest [--from-scratch] [--source-url URL] [--json]
```

- stdout (human): per-draw progress summary; final line `Ingested N new draws, M gaps recorded, K draws validated (spot-check)`.
- stdout (json): `{draws_ingested, gaps: [{draw_number, reason}], validation: {sampled, matched}, regime_changes: [...]}`.
- Behavior: idempotent (re-run with unchanged source → `draws_ingested: 0`); never stores a partially scraped draw; missing operator fields stored as explicitly absent; exits `0` even with 0 new draws.
- Precondition: network reachable (or `--source-url` overridden). Exit `3` if validation spot-check match rate < 100%.

## `hunch report`

Statistical report over stored history. Target: < 1 minute (SC-003).

```
hunch report [--from DATE] [--to DATE] [--regime ID] [--format md|json]  (default: md; --json implies json)
```

- Content (both formats): per-number frequencies (full history + trailing windows), last-seen gaps, sum/odd-even/low-high spreads, rollover & pozo growth history, implied payout ratio per draw (House Edge), uniformity test results with statistic and p-value.
- Uniformity outcome is first-class: `uniformity.verdict ∈ {deviation_found, no_significant_deviation}` — the latter is a normal result, not an error (FR-007).
- json: single object with the same sections; md: rendered report.
- Exit `3` if the store has no Draws (suggest `ingest`).

## `hunch plan`

Produces the Play Plan for a target Draw. Target: < 1 minute (SC-002).

```
hunch plan --draw YYYY-MM-DD [--budget MONEY] [--stake MONEY] [--plays N] [--seed INT] [--json]
```

- `--plays N` is an explicit override of the budget-derived recommendation count (FR-011 default derivation); when given, the plan output records `recommendation_count_source: "explicit"`.

- Output: `ev_flag` (`play` | `skip`), `ev_assessment` (components + pozo/rollover state), `recommendations: [{numbers, stake, rationale, split_risk_note, traceability: {claim → computed_value}}]`, `models_consulted` (Gate-passed only), `seed`.
- When the current pozo is unavailable: `ev_flag = "skip"`, `ev_assessment.annotation = "Pozo Millonario data unavailable"`; the rest of the plan is still produced (FR-010).
- Rationales are produced by the LLM layer from the plan's computed JSON only; the traceability validator runs before output — any numeric claim not present in the computed values aborts with exit `1` after one regeneration attempt (FR-013, Principle I).
- Recommendations obey: no Play entirely within 1–31; no arithmetic/famous-pattern sequences; heuristic labelled as such (FR-012).
- Exit `3` if the target Draw is not the next unplayed official draw and `--allow-retrospective` is not passed (retrospective plans are labelled `retrospective: true`).

## `hunch backtest`

Runs the walk-forward Backtest + Gate evaluation for a Hunch Model or the default strategy. Target: < 5 minutes (SC-004).

```
hunch backtest --model ID | --strategy default [--from DATE] [--seed INT] [--json]
```

- Output: `{subject, mean_model_return, mean_baseline_return, margin, significance: {method: "bootstrap", level: 0.95, verdict}, overall: "passed"|"failed", outcomes: {percentiles...}, theoretical_ev_reference, low_confidence, noise_disclaimer}` — `noise_disclaimer` is always present (FR-009).
- Training strictly precedes each simulated draw (FR-008). Regime boundaries are never crossed within a run.
- Only `gate/` writes Gate status; a `passed` verdict is what later licenses `models_consulted` in `hunch plan`.

## `hunch log`

Records and queries the Play Log. Human purchases only (Principle III).

```
hunch log add --draw YYYY-MM-DD --numbers 3,17,22,31,40,52 [--stake MONEY] [--plan-id ID] [--purchased-at DATE]
hunch log list [--draw YYYY-MM-DD] [--json]
hunch log settle --draw YYYY-MM-DD        # pulls official result into stored Plays
hunch log performance [--json]            # cumulative staked, realized returns, variance vs plan and theoretical EV
```

- `log add` never contacts the operator; it records a purchase the human already made.
- `log settle` exits `3` if the official result for that Draw is not in the store.

## `hunch metrics`

Must-have metric set for ad-hoc consumption (machine-friendly).

```
hunch metrics --kind frequency|gaps|spreads|rollover|payout [--window N] [--json]   (--json default)
```

- Emits the computed values only — no narrative, no LLM involvement; this is the deterministic substrate the LLM layer and `report`/`plan` build on.

## LLM configuration (environment, never committed)

| Variable | Purpose |
|----------|---------|
| `KILO_API_KEY` | Bearer credential for the Kilo/Globant OpenAI-compatible endpoint (required only by `plan` rationale generation; absent key → plan degrades to computed-only output with an explicit `rationale: "llm_unavailable"` note, never an invented one) |
| `KILO_BASE_URL` | Optional override; default `https://api.clients.globant.com/chat/completions` |
| `KILO_MODEL` | Optional override; default `globant_dgx/GLM-5.3-Flash` |

LLM calls use `temperature=0`. The LLM receives only computed metrics JSON; it never receives raw store contents.
