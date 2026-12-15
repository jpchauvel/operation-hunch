# Feature Specification: Hunch Operation

**Feature Branch**: `001-hunch-operation`

**Created**: 2026-12-15

**Status**: Draft

**Input**: User description: "Create a specification for the Hunch Operation based on docs/specs/, docs/adr/ and GLOSSARY.md (Use README.md as reference)"

## Clarifications

### Session 2026-12-15

- Q: What exactly must a Hunch Model achieve over the random baseline for the Gate to count it as passing? → A: Beat the baseline's average realized return AND the difference must be statistically significant at the 95% level (bootstrap over the walk-forward results).
- Q: How should the EV-Timing play/skip flag behave when the current Pozo Millonario amount is missing from the data? → A: Flag as skip, annotated "Pozo Millonario data unavailable", and still deliver the rest of the plan.
- Q: What measurable time targets should the statistical report and the full-history Backtest each be held to? → A: Report under 1 minute; Backtest under 5 minutes.

## User Scenarios & Testing *(mandatory)*

<!--
  IMPORTANT: User stories should be PRIORITIZED as user journeys ordered by importance.
  Each user story/journey must be INDEPENDENTLY TESTABLE - meaning if you implement just ONE of them,
  you should still have a viable MVP (Minimum Viable Product) that delivers value.

  Assign priorities (P1, P2, P3, etc.) to each story, where P1 is the most critical.
  Think of each story as a standalone slice of functionality that can be:
  - Developed independently
  - Tested independently
  - Deployed independently
  - Demonstrated to users independently
-->

### User Story 1 - Ingest and Preserve the Complete Draw History (Priority: P1)

A user with an empty store requests ingestion of Tinka draw history. The system collects every available **Draw** since the game's inception from the official results source, stores the full record of each draw, and validates the result by spot-checking a sample of draws against the official published results. History gaps that exist in the source are recorded as explicitly missing, with a reason.

**Why this priority**: every other capability — analysis, strategy, backtesting — depends on a trustworthy, complete record of past Draws. Nothing else functions without it.

**Independent Test**: can be fully tested by running ingestion against the official results and verifying that a random sample of stored Draws matches the officially published results exactly, and that the count of stored Draws is consistent with two draws per week since inception (minus recorded gaps).

**Acceptance Scenarios**:

1. **Given** an empty store, **When** the user requests ingestion, **Then** all available Draws are stored with their numbers, extra balls, jackpot amount, and per-tier winners and prizes, and a summary reports the number of Draws ingested and any gaps found.
2. **Given** a store already populated, **When** the user requests ingestion again and no new Draws have occurred, **Then** the store is unchanged (idempotent re-ingestion).
3. **Given** a store already populated, **When** new Draws have occurred since the last ingestion, **Then** only the new Draws are added, and existing records are untouched.
4. **Given** the official source lists a draw but omits some prize details, **When** that draw is ingested, **Then** the missing fields are stored as explicitly absent — never guessed or defaulted.

---

### User Story 2 - Generate the Statistical Report (Priority: P1)

A user requests the statistical report in a single action. The system produces a report over the stored history containing: per-number frequency (full history and trailing windows), last-seen gaps per number, sum / odd-even / low-high spread distributions of winning draws, rollover and Pozo Millonario growth history, implied payout ratio per draw (the measured **House Edge** over time), and formal uniformity tests of number frequencies against randomness.

**Why this priority**: the report is the analytical foundation for every strategic decision, and it is where the owner's central Hunch ("are some numbers inclined to appear?") is answered with statistical evidence rather than intuition.

**Independent Test**: can be fully tested by producing the report from a pinned fixture dataset and verifying every metric against independently computed reference values.

**Acceptance Scenarios**:

1. **Given** a populated store, **When** the user requests the statistical report, **Then** the report includes all must-have metrics and uniformity test results, produced in a single request with no manual data gathering.
2. **Given** history whose number frequencies are statistically indistinguishable from uniform randomness, **When** the report is generated, **Then** "no significant deviation found" is presented as a first-class result, not as an error or omission.
3. **Given** history containing a genuine statistical deviation (synthetic test data), **When** the report is generated, **Then** the deviation is reported with its statistical evidence.

---

### User Story 3 - Generate a Play Plan for an Upcoming Draw (Priority: P1)

For a specified upcoming **Draw**, the user requests a **Play Plan**. The system produces: recommended 6-number **Plays** (the count derived from the user's configured budget, with the cheapest simple play as the default stake), an **EV-Timing** assessment of the draw with a play/skip flag driven by the current **Pozo Millonario** size and rollover state, and split-risk notes per recommendation. Every recommendation carries a rationale in which each quantitative claim is traceable to a computed value.

**Why this priority**: this is the product's reason to exist — the actionable, data-informed advice for playing strategically.

**Independent Test**: can be fully tested by requesting a Play Plan for a draw against a pinned dataset and verifying the recommended Plays obey the budget and split-risk rules, the play/skip flag matches the EV computation from the stored pozo state, and every cited number appears in the underlying computed outputs.

**Acceptance Scenarios**:

1. **Given** a populated store and a configured budget, **When** the user requests a Play Plan for the next Draw, **Then** the plan contains the recommended Plays, the EV-Timing play/skip flag, and split-risk notes.
2. **Given** the recommended Plays, **When** each is inspected, **Then** no Play consists entirely of numbers from 1–31, and no Play contains an obvious arithmetic or famous-pattern sequence (the documented split-risk heuristic).
3. **Given** a Pozo Millonario state that does not justify playing, **When** the Play Plan is generated, **Then** the plan carries an explicit skip flag with its EV reasoning.
4. **Given** any rationale in the plan, **When** a quantitative claim in it is traced, **Then** it corresponds to a computed value from the system's outputs.

---

### User Story 4 - Evaluate a Hunch Model through the Gate (Priority: P2)

A user submits a **Hunch Model** for evaluation. The system runs a **Backtest**: a walk-forward simulation over the full history in which the model, at each historical draw, may only use data preceding that draw (no peeking). The system compares the model's realized prize money against the uniform-random baseline at the same stake and reports pass/fail, margins, and the distribution of outcomes with the theoretical expected value as a reference line. A model that fails the Gate is excluded from influencing any Play Plan, and its exclusion is visible in subsequent plans.

**Why this priority**: the Gate protects the product's integrity — it is what prevents statistical noise from masquerading as signal — but it is only exercised once Hunch Models exist, after the P1 stories.

**Independent Test**: can be fully tested by running a known-good synthetic model (one with a real embedded bias) and a known-useless model against a synthetic history, and verifying the Gate passes exactly the former.

**Acceptance Scenarios**:

1. **Given** any Hunch Model, **When** the Gate evaluation runs, **Then** training data for each simulated draw strictly precedes that draw, and the result reports pass/fail and the margin over the random baseline.
2. **Given** a Hunch Model that fails the Gate, **When** a subsequent Play Plan is generated, **Then** the failed model's number recommendations do not appear in the plan.
3. **Given** a Gate evaluation of any kind, **When** the report is produced, **Then** it includes the statement that passing on historical noise guarantees no future edge.

---

### User Story 5 - Record Plays and Measure Real Performance (Priority: P2)

The user records in the **Play Log** the Plays they actually purchased for each Draw. The system compares realized outcomes against the Play Plan's recommendations and the strategy's expectation, producing a running measurement of real strategy performance distinct from simulation.

**Why this priority**: measurable feedback against reality is what makes the advisory loop honest, but it accumulates value over time and depends on Play Plans existing first.

**Independent Test**: can be fully tested by recording a set of purchased Plays for a historical draw, feeding in the official result, and verifying the system reports the correct realized outcome and its comparison to the plan.

**Acceptance Scenarios**:

1. **Given** purchased Plays recorded for a Draw, **When** that Draw's official result is ingested, **Then** the system reports each Play's matches and realized prize against the Play Plan's expectation.
2. **Given** a history of logged Plays, **When** the user requests a performance summary, **Then** the system reports cumulative staked, realized returns, and variance versus both the plan and the theoretical expectation.

---

### User Story 6 - Report Multi-Play Analysis (Priority: P3)

The system computes and reports when a Multi-Play (more than 6 numbers, up to 15) would have been advantageous over the history, as information. Multi-Play analysis does not drive Play Plan recommendations in this version.

**Why this priority**: informative but not actionable in v1; the strategy levers that act are EV-Timing, split-risk, and bankroll policy.

**Independent Test**: can be fully tested by verifying the Multi-Play analysis appears in reports where its trigger conditions occur in the fixture history, and that it never alters Play Plan recommendations.

**Acceptance Scenarios**:

1. **Given** a report generated over history, **When** Multi-Play opportunities existed historically, **Then** they are reported with their computed comparison against simple plays.
2. **Given** any Play Plan, **When** Multi-Play analysis results are available, **Then** the plan's recommendations are unchanged by their presence.

---

### Edge Cases

- What happens when the official source is unreachable mid-ingestion? The system resumes from the last complete draw on the next run and never stores a partially scraped draw.
- What happens when the operator changes game structure (e.g. pool size or draw count)? Draws ingested before the change keep their recorded structure; the system detects the discontinuity, records it, and treats pre/post-change history as distinct regimes for all statistics and backtests.
- What happens when the user requests a Play Plan for a past draw? The system generates a retrospective plan clearly labelled as retrospective, computed only from data preceding that draw.
- What happens when a Hunch Model passes the Gate on a shortened or gap-ridden history? The Gate result is reported with a low-confidence warning tied to the data volume it was evaluated on.
- What happens when prize details for a draw are missing? Statistics that depend on payout data exclude those draws and disclose the exclusion count; number-frequency statistics are unaffected.
- What happens when the Pozo Millonario amount is missing at plan time (e.g. not yet published by the official source)? The EV-Timing flag defaults to skip with an explicit "data unavailable" annotation; the remainder of the Play Plan is still produced.
- What happens when two ingestion runs race? Ingestion is idempotent, so the final store state is identical regardless of ordering.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: System MUST ingest the complete available Tinka draw history from the official results source, including draw number, date, the 6 winning numbers of the **Pool**, **Boliyapa**, **Sí o Sí** result, **Pozo Millonario** amount, and winners and prize amounts per tier.
- **FR-002**: System MUST store fields the official source does not publish as explicitly absent — never guessed, defaulted, or imputed.
- **FR-003**: System MUST record history gaps as explicit gaps with a reason, rather than silently skipping them.
- **FR-004**: System MUST validate ingested history by spot-checking a configurable sample of Draws against the official published results, with a 100% match requirement.
- **FR-005**: System MUST make ingestion idempotent and incremental: re-running against unchanged data changes nothing; new data adds only new Draws.
- **FR-006**: System MUST generate, in a single user request, a statistical report containing: per-number frequencies (full history and trailing windows), last-seen gaps, sum/odd-even/low-high spread distributions, rollover and Pozo Millonario growth history, and implied payout ratio per draw.
- **FR-007**: System MUST include formal uniformity tests of number frequencies in the statistical report, presenting statistical evidence either way and treating "no significant deviation found" as a first-class result.
- **FR-008**: System MUST permit a Hunch Model's number recommendations to influence a Play Plan only if the model has passed the **Gate**: beating the uniform-random baseline in a walk-forward Backtest over the full history on realized prize money — both in average realized return and with that difference statistically significant at the 95% level (bootstrap over the walk-forward results) — with training data strictly preceding each simulated draw.
- **FR-009**: System MUST report Gate pass/fail and margins on every evaluation, and MUST include in the report the statement that passing on historical noise guarantees no future edge.
- **FR-010**: System MUST compute an EV-Timing assessment for each requested Draw from the current Pozo Millonario size and rollover state, and MUST express it as a play/skip flag in the Play Plan. When the current Pozo Millonario amount is unavailable, the flag MUST default to skip, annotated "Pozo Millonario data unavailable", while the rest of the plan is still delivered.
- **FR-011**: System MUST derive the number of recommended Plays in a Play Plan from the user's configured budget at the configured per-draw stake (knobs owned by FR-018). A stake larger than the default MUST be applied only when the current Pozo Millonario amount exceeds the computed break-even pozo level — the pozo at which the draw's expected value equals the stake — and the Play Plan MUST state that break-even level and the current pozo's distance to it.
- **FR-012**: System MUST apply the documented split-risk heuristic to all recommended Plays: spread across the full Pool, no Play entirely within 1–31, no arithmetic or famous-pattern sequences; and MUST label the heuristic as a heuristic wherever it appears.
- **FR-013**: System MUST make every quantitative claim in a Play Plan rationale traceable to a computed value from the system's own outputs.
- **FR-014**: System MUST let the user record purchased Plays in the Play Log and MUST report realized outcomes and cumulative performance versus both the Play Plan and the theoretical expectation.
- **FR-015**: System MUST NOT include any capability to purchase plays, hold operator credentials, or automate operator account interaction.
- **FR-016**: System MUST produce identical outputs from identical inputs and configuration, including seeded number generation with the seed recorded in outputs.
- **FR-017**: System MUST compute and report Multi-Play (up to 15 numbers) historical analysis, and MUST NOT let it alter Play Plan recommendations in this version.
- **FR-018**: System MUST support bankroll knobs: weekly budget, per-draw stake, stop-loss, and EV-driven skip flags; the default per-draw stake is the cheapest simple Play (single home of the stake default; FR-011 derives the recommendation count from it).

### Key Entities *(include if feature involves data)*

- **Draw**: one official Tinka event: draw number, date, the 6 winning numbers from the Pool, Boliyapa, Sí o Sí result, Pozo Millonario amount, per-tier winners and prize amounts (any of which may be explicitly absent).
- **Play**: a paid entry: one 6-number combination for a specific Draw; Multi-Play is a Play covering more than 6 numbers.
- **Play Plan**: the per-Draw advisory deliverable: recommended Plays with rationale, EV-Timing play/skip flag, and split-risk notes.
- **Play Log**: the record of Plays actually purchased, linked to Draws and Play Plans.
- **Hunch Model**: an algorithm generating number recommendations from history; carries a Gate status (pass/fail, margin, evaluation date).
- **Backtest**: a walk-forward simulation record: strategy or model, baseline comparison, distribution of realized outcomes, theoretical expected value reference.
- **Pool**: the numbers 1 through 53, from which all Plays and Draws are formed.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of spot-checked Draws in a validation run match the officially published results.
- **SC-002**: A Play Plan for any specified Draw is produced in under one minute from a populated store.
- **SC-003**: The statistical report is produced in a single request with zero manual data-gathering steps, in under one minute.
- **SC-004**: A Backtest over the full history is produced in under five minutes, with pass/fail (including the 95%-significance verdict of the margin over the random baseline), margins, and the distribution of outcomes shown with the theoretical expected value as a reference line.
- **SC-005**: 100% of quantitative claims in Play Plan rationales are traceable to computed values.
- **SC-006**: Re-running any analysis or Play Plan on identical inputs and configuration yields identical outputs.

## Assumptions

- The official results source remains publicly accessible and is treated as authoritative; where it conflicts with any other source, it wins.
- Number-popularity (ticket-sales) data does not exist publicly; split-risk avoidance is a documented heuristic, never a measured probability.
- Single-user system: no authentication, multi-tenancy, or concurrent human users are in scope.
- Game structure is assumed stable (6 from a Pool of 53, two draws weekly); an operator-confirmed structure change creates a new regime, not a spec failure.
- The AI interpretation layer consumes only structured computed outputs (per Core Principle I of the constitution); it never originates numbers.
- Output language is English with Spanish domain terms preserved verbatim (Pozo Millonario, Boliyapa, Sí o Sí), as pinned in GLOSSARY.md.
- Sibling games (Kábala, Gana Diario, La Granjita, Kinelo, Ganagol, Video Loterías) are out of scope; the harness is La Tinka (6/53) only in this feature.
- Dependency on existing project documents: docs/specs/spec1.md (draft), docs/adr/0001-gated-hunch-models.md, docs/adr/0002-advisory-only-harness.md, GLOSSARY.md.
