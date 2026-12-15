# Research: CLI Multi-Play Exposure with Selectable Strategies

**Feature**: 002-cli-multi-play | **Date**: 2026-12-15

All NEEDS CLARIFICATION items from the plan's Technical Context resolved — there were
none; the unknowns below are the design decisions surfaced while reusing harness
infrastructure.

## D1: New subcommand vs. extending `report`/`metrics`

**Decision**: a new `hunch multiplay` subcommand.

**Rationale**: the report's Multi-Play section is a fixed, zero-configuration view
(top-7 selection chosen by the report itself). The spec (FR-001) requires an explicit,
parameterizable surface with its own validation semantics (exit 2 for selection
violations, FR-003) and strategy/seed parameters — overloading `report` with mutually
exclusive selection/strategy flags would blur two distinct user intents and complicate
the report contract pinned in `specs/001-hunch-operation/contracts/cli.md`.

**Alternatives considered**: extending `metrics --kind multiplay` (rejected: metrics
kinds are store-wide statistics, not parameterized selections; also the metrics contract
is machine-only by design); adding flags to `report` (rejected above).

## D2: Strategy vocabulary — reuse the model registry, add a sibling strategy registry

**Decision**: "models" are the existing `HunchModel` registry entries (`random`,
`random_forest`); "strategies" are built-in selection rules registered in a new
`strategy/selection.py` registry (`frequency` deterministic default, `random`
stochastic). Both are discoverable from the command's help (FR-006, SC-004).

**Rationale**: mirrors the vocabulary the Backtest already established (models vs
strategies are distinct concepts in this harness), so no new terms are invented.
Models need a way to propose a 7-number selection: a small optional method on the
`HunchModel` protocol; models that do not implement it are simply not offered by the
multi-play command (or offered with the default proposal), and the registry listing
makes this discoverable.

**Alternatives considered**: a separate multi-play model namespace (rejected: two
names for the same registry confuses users and splits Gate-verdict provenance);
hardcoding just `frequency` and `random` without a registry (rejected: FR-006 requires
discoverability and US3-style extension with new models).

## D3: Seed semantics per strategy class

**Decision**:

- *Deterministic strategies* (`frequency`): `--seed` is **rejected** with a usage error
  (exit 2). A seed implies generation that does not exist; silently ignoring it would
  hide a user mistake and contradict FR-007's framing ("for occasions when needed").
- *Stochastic strategies and models* (`random` strategy; any model whose proposal uses
  randomness): `--seed` is optional. Supplied → honoured verbatim and recorded; omitted
  → a fresh seed is generated and recorded in the output (same behaviour as the
  existing `make_rng` contract and `hunch plan --seed` semantics). Identical
  inputs + seed → byte-identical output (FR-010).

**Rationale**: the RNG utility already returns `(generator, seed_used)` precisely so
callers can record auto-generated seeds; adopting it keeps `multiplay` consistent with
`plan` and the Gate bootstrap. Tests pin both paths.

**Alternatives considered**: requiring the seed for stochastic strategies (rejected:
the harness elsewhere auto-generates and records when omitted — same UX here);
accepting and ignoring seeds on deterministic strategies (rejected above).

## D4: How a model proposes a selection

**Decision**: models propose selections through an optional `propose_selection(store,
rng, count=7)` hook on the model protocol (default implementation: uniform seeded
sample). The multi-play command accepts `--model ID` from the same registry the
Backtest uses, resolves it, obtains the proposal, and displays the model's latest Gate
verdict from the store (passed/failed/never-evaluated). A failed-Gate model **may** be
consulted here because the analysis is informational — but its Gate status is shown
(FR-008), and nothing is written to any plan-affecting surface (FR-009).

**Rationale**: reuses the Gate store accessor (`latest_gate_evaluation`) rather than
duplicating verdict logic; keeps `gate/` as the sole writer of Gate status
(constitution II).

**Alternatives considered**: restricting selection models to Gate-passed ones only
(rejected: over-strict for an advisory analysis — the display satisfies the
transparency intent; the *binding* restriction already applies to Play Plans where it
matters); storing proposed selections (rejected: YAGNI, the provenance travels in the
output only).

## D5: Validation and error mapping

**Decision**: selection validation (duplicates, pool bounds, size 7–15) and argument
ambiguity (both selection and strategy given; seed given to a deterministic strategy;
unknown strategy/model id) are **usage errors → exit 2**, raised as a dedicated
`UsageError` handled by the CLI dispatcher before any computation. An empty store or a
window with no prize-tier-bearing draws → `PreconditionError` → exit 3 (existing
pattern). The multi-play math's existing `ValueError` guards are converted to the
usage-error path at the CLI boundary so messages stay identical to FR-003's wording.

**Rationale**: reuses the exit-code table in `specs/001-hunch-operation/contracts/cli.md`;
keeps the metrics layer's contract (it raises `ValueError`) intact.

**Alternatives considered**: mapping all of these to exit 1 (rejected: they are user
input errors, constitution IV distinguishes 1 from 2).

## D6: Rendering and the advisory statement

**Decision**: the command renders through the same style as `report` — a markdown
rendering and a JSON object — and both carry the literal advisory line stating the
analysis never alters Play Plan recommendations (FR-009). The JSON payload embeds the
selection provenance (source: user / strategy / model, strategy or model id, seed when
used) and, for models, the Gate verdict with the mandatory noise disclaimer text.

**Rationale**: one payload, two renderings matches `report --format md|json`; reusing
the existing noise-disclaimer constant keeps Gate reporting language consistent.
