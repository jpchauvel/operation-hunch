# Feature Specification: CLI Multi-Play Exposure with Selectable Strategies

**Feature Branch**: `002-cli-multi-play`

**Created**: 2026-12-15

**Status**: Draft

**Input**: User description: "Add another story to expose multi-play on the cli and yet another story to add the different models and strategies to it as well (as the seed parameter for occasions when needed)"

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Analyze My Own Multi-Play Selection (Priority: P1)

A player has specific numbers in mind (between 7 and 15 of the pool) and wants to know
what a Multi-Play built on *those* numbers would have cost and returned over the stored
history — without being forced to accept the fixed "7 most frequent numbers" selection
that the statistical report embeds. In a single command they provide their selection and
receive the analysis: total cost (an n-number Multi-Play is priced as all 6-number
combinations of it), realized return over the stored history, the best simple-play
return over the same draws, the net comparison against simple play, and how many draws
were considered. The result is available in human-readable and machine-readable form.

**Why this priority**: This is the core value — the analysis already exists buried
inside the report with a fixed selection; letting the player analyse *their* numbers is
the whole point of exposing it. Without this story, nothing else in this feature has a
surface to exist on.

**Independent Test**: Can be fully tested by ingesting a known history, running the
multi-play analysis command with a specific 7-number selection, and verifying the
cost/return/comparison figures against a hand-computed expectation; delivers value
without any selection-strategy support.

**Acceptance Scenarios**:

1. **Given** a store with ingested draws, **When** the user requests a multi-play
   analysis for a valid 7–15 number selection, **Then** the output shows the selection,
   its cost, the realized return over the stored history, the best simple-play return
   over the same draws, the net comparison versus simple play, and the number of draws
   analyzed.
2. **Given** the same store and the same selection, **When** the user requests the
   machine-readable output instead, **Then** every figure from the human output is
   present as a labelled value.
3. **Given** a store with ingested draws, **When** the user provides a selection
   containing duplicate numbers, a number outside the pool, fewer than 7 or more than
   15 numbers, **Then** the command fails with a usage error explaining the violation,
   and nothing is produced.

---

### User Story 2 - Choose How the Selection Is Produced: Strategies, Models, and Seed (Priority: P2)

A user does not always have numbers in mind; sometimes they want the harness to *propose*
a Multi-Play selection — the way it can today only implicitly (top-7 by frequency). The
user can request the analysis for a selection produced by a named strategy or model
(e.g. the frequency-based default, a randomly drawn selection) instead of supplying
numbers themselves. Whenever the chosen strategy involves randomness, the user supplies a
seed so the selection is reproducible; the same inputs and seed produce the identical
selection and output, and the seed is recorded in the output. When a registered Hunch
Model is used, the output states whether that model has passed the Gate, so the user
never mistakes an unverified model's pick for a vetted one. The analysis remains
advisory-only: it never alters Play Plan recommendations.

**Why this priority**: It builds directly on Story 1's surface and makes the feature
useful without pre-decided numbers, but the fixed-selection path (Story 1) already
delivers standalone value.

**Independent Test**: Can be fully tested by requesting a multi-play analysis via each
available strategy (with and without a seed) and verifying that a seeded strategy
reproduces byte-identical output across runs while a statistics-only strategy is
identical across runs by construction.

**Acceptance Scenarios**:

1. **Given** a stored history, **When** the user requests a multi-play analysis naming
   the frequency-based strategy, **Then** the selection is the deterministic
   most-frequent-numbers selection and repeated runs produce byte-identical output.
2. **Given** a stored history, **When** the user requests a multi-play analysis using a
   random-draw strategy with a stated seed, **Then** the output records that seed, and
   re-running with the same seed and same inputs produces byte-identical output
   including the same selection.
3. **Given** a stored history, **When** the user requests a multi-play analysis using a
   registered Hunch Model, **Then** the output identifies the model and shows its Gate
   verdict (passed/failed) alongside the selection.
4. **Given** any multi-play analysis output, **When** the user reads it, **Then** the
   output states that the analysis never alters Play Plan recommendations.

---

### Edge Cases

- What happens when the user supplies both an explicit selection and a strategy? The
  request is ambiguous — the system rejects it as a usage error rather than picking one
  silently.
- What happens when a seed is supplied for a strategy that uses no randomness? The
  system rejects it as a usage error (a seed implies generation that does not exist),
  rather than silently ignoring it.
- What happens when the store has no draws, or only draws without prize tiers? The
  command exits with the unmet-precondition error; no analysis is fabricated.
- What happens when a random-seeded strategy cannot produce a valid selection (e.g. the
  store is too small for the strategy's needs)? The command fails with a clear
  unmet-precondition error rather than degrading silently.
- What happens with the largest selection (15 numbers, 5,005 six-number subsets) over a
  long history? The analysis still completes within the same performance expectation as
  the statistical report.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST expose the Multi-Play analysis as a direct command: the
  user supplies a selection of 7–15 distinct numbers from the pool and receives the
  cost (number of 6-number combinations × the single-play stake), realized return over
  the stored history, best simple-play return over the same draws, net comparison
  against simple play, and the count of draws analyzed — without running the full
  statistical report.
- **FR-002**: The analysis MUST be available in human-readable and machine-readable
  form, and the human form MUST carry every figure the machine form carries.
- **FR-003**: The system MUST reject an invalid selection — duplicates, out-of-pool
  numbers, or a size outside 7–15 — with a usage error and exit code 2, producing no
  analysis.
- **FR-004**: The analysis command MUST accept an optional date window restricting
  which stored draws are analyzed, with the same window semantics as the statistical
  report.
- **FR-005**: The system MUST exit with the unmet-precondition code when the store has
  no draws or no draws carrying prize tiers.
- **FR-006**: The system MUST let the user obtain a selection from a named strategy or
  model instead of supplying numbers, selecting among at least: a deterministic
  frequency-based strategy (the default) and a random-draw strategy. The set of
  selectable strategies/models MUST be discoverable from the command itself.
- **FR-007**: Every strategy or model that uses randomness MUST honour a user-supplied
  seed: identical inputs and seed MUST produce byte-identical output, and the seed MUST
  be recorded in the output. Statistics-only strategies MUST reject a seed argument.
- **FR-008**: When a registered Hunch Model is used to propose a selection, the output
  MUST display the model's Gate verdict (passed/failed). A model that failed the Gate
  MAY be consulted for this analysis, but its Gate status MUST be shown — the analysis
  is informational and MUST NOT feed Play Plan composition.
- **FR-009**: Multi-Play analysis output MUST remain advisory-only: it MUST NOT alter,
  feed, or appear within Play Plan recommendations, and the output MUST state this.
- **FR-010**: Re-running the analysis with identical inputs and configuration MUST
  produce byte-identical output; where randomness is involved the seed MUST be recorded
  in the output.
- **FR-011**: Exit codes MUST follow the harness convention: 0 success, 1 runtime
  error, 2 usage error, 3 unmet precondition.

### Assumptions

- The analysis is a read-only, advisory computation over the already-ingested store; it
  purchases nothing and records nothing (consistent with the governing constitution's
  advisory-only boundary).
- The frequency-based default strategy mirrors what the statistical report's Multi-Play
  section does today (most frequent numbers of the analyzed window, ties broken by the
  smaller number), so the report remains the zero-configuration path and the new command
  is the explicit, parameterizable one.
- "Models and strategies" reuses the existing model/strategy vocabulary of the harness
  (the same identifiers a Backtest accepts, e.g. the uniform-random baseline model);
  models propose selections, strategies are the built-in selection rules.
- The date window, when omitted, means the full stored history — matching the
  statistical report's default.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A user can obtain a Multi-Play analysis for any valid 7–15 number
  selection in a single command, without editing configuration or running the report.
- **SC-002**: The same analysis command, run twice with identical inputs (including the
  seed when a random strategy is used), produces byte-identical output — verified by an
  automated test.
- **SC-003**: An analysis over the full stored history completes in under five seconds
  for the largest selection (15 numbers) — same envelope as the statistical report.
- **SC-004**: Every selectable strategy or model is discoverable from the command's
  help/usage output, and using an unknown identifier fails with a usage error naming the
  valid options.
- **SC-005**: Invalid selections (duplicates, out-of-pool, wrong size) are rejected with
  a clear message in 100% of attempts, verified by automated tests covering each
  violation class.

## Key Entities *(include if feature involves data)*

- **MultiPlaySelection**: 7–15 distinct numbers from the pool; either supplied by the
  user or proposed by a strategy/model. Carries provenance: user-supplied, or
  strategy/model identifier plus seed when applicable.
- **SelectionStrategy**: a named, registered way of proposing a selection —
  deterministic ones (frequency-based) take no randomness; stochastic ones (random
  draw) require a seed and are reproducible from it.
- **MultiPlayAnalysis**: the result — selection with provenance, cost, realized return,
  best simple-play return, net comparison, draws analyzed, and (for models) the Gate
  verdict. Carries no Play Plan fields by construction.

## Dependencies & Assumptions

- Depends on the ingested draw history (draw numbers, dates, prize tiers) already
  provided by the harness's ingestion; no new external data sources are introduced.
- Depends on the existing model registry and Gate verdicts from the Backtest feature;
  this feature only *displays* Gate verdicts, it never changes them.

## Clarifications

### 2026-12-15 — Session 1

- Q: Should multi-play analysis remain barred from influencing Play Plans? → A: Yes.
  The feature exposes the analysis more conveniently; it does not promote Multi-Play
  into Play Plan composition. FR-009 keeps the advisory boundary explicit.
