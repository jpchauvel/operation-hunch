# CLI Contract: `hunch multiplay`

**Feature**: 002-cli-multi-play | Extends the exit-code and style conventions pinned in
`specs/001-hunch-operation/contracts/cli.md`.

## Command

```bash
hunch multiplay (--numbers N,N,... | (--strategy ID | --model ID)) \
                [--from DATE] [--to DATE] [--stake MONEY] [--seed INT] \
                [--format md|json] [--json]
```

Mutually exclusive selection sources — exactly one of:

- `--numbers N,N,...` — 7–15 comma-separated distinct pool numbers (1–53), user-supplied;
- `--strategy ID` — a built-in selection strategy (`frequency` default, `random`);
- `--model ID` — a registered Hunch Model id (same registry as `hunch backtest --model`).

Other options:

- `--from DATE` / `--to DATE` — restrict the analyzed window (same semantics as
  `hunch report`; default: full stored history).
- `--stake MONEY` — single-play stake used for cost arithmetic (default: harness stake).
- `--seed INT` — honoured by stochastic strategies/models only; recorded in output;
  **usage error** when the chosen proposer is deterministic or when omitted source is
  ambiguous.
- `--format md|json` / `--json` — output form, identical semantics to `report`.

`--strategy frequency` is the default when neither selection, strategy, nor model is
given? **No** — with no source at all the command is a usage error; the *default
strategy* applies only when `--strategy` is requested as `frequency`. This keeps
"analyze my numbers" (US1) and "propose for me" (US2) unambiguous.

## Exit codes

| Code | Cases |
|---|---|
| 0 | analysis produced |
| 1 | runtime error |
| 2 | usage error: invalid selection (duplicates / out-of-pool / size), unknown strategy or model id, seed given to a deterministic strategy, both selection and strategy/model given, no selection source at all |
| 3 | unmet precondition: store empty, or window contains no draws with prize tiers |

## stdout — markdown (default)

```markdown
# Multi-Play Analysis

Selection [2, 17, 21, 23, 25, 44, 49] (source: user) over 59 draws.

- Cost: S/ 21.00 (7 numbers = 7 six-number plays × S/ 3.00)
- Realized return: S/ 1151.72
- Best simple-play return: S/ 287.93 (simple-play cost S/ 177.00)
- Comparison vs simple play: S/ +1010.79

This analysis never alters Play Plan recommendations (FR-017 of the harness
constitution: advisory-only).
```

For `--model ID` an additional line is rendered:

```text
Model `random` — latest Gate verdict: passed (evaluated 2026-12-14).
Passing on historical noise guarantees no future edge: lottery draws are
independent, and a Gate pass on past data guarantees nothing about future draws.
```

(Verdict text, including `failed` / never-evaluated cases, comes from the stored
evaluation; `failed` models are consultable here because the output is informational.)

## stdout — `--json`

Single object:

```json
{
  "selection": {
    "numbers": [2, 17, 21, 23, 25, 44, 49],
    "source": "user",
    "strategy_id": null,
    "model_id": null,
    "seed": null
  },
  "size": 7,
  "cost": 21.0,
  "multi_play_return": 1151.72,
  "simple_play_return_best": 287.93,
  "simple_play_cost": 177.0,
  "comparison_vs_simple": 1010.79,
  "draws_analyzed": 59,
  "window": {"from": null, "to": null},
  "gate_verdict": null,
  "noise_disclaimer": null,
  "advisory_notice": "This analysis never alters Play Plan recommendations."
}
```

`seed` is an integer whenever a stochastic proposer ran (user-supplied or
auto-generated-and-recorded), `null` otherwise. `gate_verdict` is non-null only for
model sources.

## Error messages (stderr)

- `error: a Multi-Play covers 7-15 numbers, got 5` (exit 2)
- `error: duplicate numbers in selection` (exit 2)
- `error: number 54 outside the pool 1-53` (exit 2)
- `error: provide exactly one of --numbers, --strategy, --model` (exit 2)
- `error: --seed is not valid for strategy 'frequency' (no randomness involved)` (exit 2)
- `error: unknown strategy 'median' (available: frequency, random)` (exit 2)
- `error: unknown model 'nope' (available: random, random_forest)` (exit 2)
- `error: store has no Draws — run 'hunch ingest' first` (exit 3)

## Invariants

- Determinism: identical inputs (+ identical seed where randomness applies) →
  byte-identical stdout (FR-010, constitution VI).
- Read-only: the command never writes to the store, the Play Log, or any plan surface.
- The metrics layer keeps raising `ValueError` for invalid selections; the CLI maps it
  to the usage-error path without changing the message text (research.md D5).
