# Quickstart: `hunch multiplay`

End-to-end validation for the CLI Multi-Play feature. Prerequisites: `uv sync --group
dev`, and a populated store (the deterministic test fixture suffices — see
[`../001-hunch-operation/quickstart.md`](../001-hunch-operation/quickstart.md) for the
ingestion setup, or use the fixture source below).

## Setup

```bash
export HUNCH_DB=/tmp/multiplay.sqlite3
uv run hunch ingest --source-url tests/fixtures/results-page.html
```

## Scenario 1 — Analyze my own 7-number selection (US1)

```bash
uv run hunch multiplay --numbers 2,17,21,23,25,44,49
```

**Expected**: markdown report with a cost of `C(7,6)=7` plays × stake, realized vs best
simple-play return, net comparison, draws analyzed — and the advisory line stating the
analysis never alters Play Plan recommendations. Exit code `0`.

```bash
uv run hunch multiplay --numbers 2,17,21,23,25,44,49 --json | python3 -c \
  "import json,sys; r=json.load(sys.stdin); print(r['cost'], r['draws_analyzed'])"
```

**Expected**: same figures as the markdown rendering, as labelled JSON values (FR-002).

## Validation of the machine-readable contract

```bash
uv run hunch multiplay --numbers 2,17,21,23,25,44,49 --json | python3 -m json.tool
```

**Expected**: the object shape documented in
[contracts/cli.md](contracts/cli.md) — `selection` (with provenance), `cost`,
`multi_play_return`, `simple_play_return_best`, `comparison_vs_simple`,
`draws_analyzed`, `advisory_notice`.

## Scenario: reproducible seeded selection (US2)

```bash
hunch multiplay --strategy random --seed 42 --json > /tmp/mp1.json
hunch multiplay --strategy random --seed 42 --json > /tmp/mp2.json
cmp /tmp/mp1.json /tmp/mp2.json && echo "byte-identical (FR-010)"
```

**Expected**: files identical; the JSON `seed` field equals `42`. Running without
`--seed` still succeeds and records the auto-generated seed in the output.

## Scenario: deterministic strategy rejects a seed (FR-007)

```bash
hunch multiplay --strategy frequency --seed 42; echo "exit: $?"
```

**Expected**: usage error naming the strategy, exit code `2`.

## Scenario: model-proposed selection with Gate verdict (FR-008)

```bash
hunch multiplay --model random --seed 7 --json
```

**Expected**: `selection.source` is `model`, `gate_verdict` reflects the model's latest
Gate evaluation from the store, and the noise disclaimer is present in the output.

## Scenario: error paths (FR-003/FR-005/FR-011)

```bash
hunch multiplay --numbers 2,2,3,4,5,6,7; echo $?    # duplicates        → 2
hunch multiplay --numbers 2,3,4,5,6,54,7; echo $?   # out of pool      → 2
hunch multiplay --numbers 1,2,3,4,5,6; echo $?      # fewer than 7     → 2
HUNCH_DB=/tmp/empty.sqlite3 hunch multiplay --numbers 2,3,4,5,6,7,8; echo $?  # → 3
```

**Expected**: each violation produces a clear stderr message and the listed exit code;
`--help` lists every available strategy and model id (SC-004).

## Scenario: advisory boundary (FR-009)

Run `hunch multiplay` for any selection, then `hunch plan --draw <next> --seed 42`
before and after. **Expected**: the Play Plan output is byte-identical both times —
Multi-Play analysis leaves no trace in plan composition (also pinned by an automated
test).
