# Operation Hunch Constitution

Advisory harness for analysing historical La Tinka draw results and turning them into strategic play decisions. This constitution defines the principles, test discipline, tooling, and governance every contribution must honour.

## Core Principles

### I. Deterministic Core, AI at the Front

All statistical computation MUST be deterministic and reproducible: seeded randomness, versioned input datasets, and dated analyses. The AI layer interprets computed outputs, proposes hunches, and writes rationale — it MUST NOT supply numbers, statistics, or data that did not come from deterministic code. Every quantitative claim in AI-generated output MUST be traceable to a computed value.

### II. The Gate Is Non-Negotiable

No Hunch Model's output MAY influence a Play Plan unless the model beats the uniform-random baseline in a walk-forward Backtest over the full draw history, evaluated on realized prize money, with training data strictly preceding each simulated draw. Pass/fail and margins MUST be reported on every Gate run. Every Gate report MUST state that passing on historical noise guarantees no future edge. (See ADR 0001.)

### III. Advisory-Only Boundary

The harness MUST NOT purchase plays, hold operator credentials, or automate account interaction. It advises; the human decides and buys. The Play Log is mandatory: plays actually purchased MUST be recordable so real strategy performance is measurable against reality. (See ADR 0002.)

### IV. CLI Text I/O

Every capability MUST be invocable as a single command operating on text in and out, producing both human-readable and structured output. Errors go to the error stream; results to the standard stream. Text I/O keeps the harness scriptable, debuggable, and AI-friendly.

### V. Simplicity (YAGNI)

The smallest thing that answers the question wins. Complexity MUST be justified at review. New dependencies, layers, or abstractions require stated reasons; speculative generality is rejected. Exploratory analysis lives outside the product until promoted, at which point it is subject to the full discipline.

### VI. Reproducibility

An analysis or Play Plan produced from the same inputs and configuration MUST produce the same outputs. Random number generation MUST be seeded and the seed recorded. Ingestion MUST be idempotent: re-running it against unchanged official data MUST NOT change the canonical store.

## Test Strategy

Four layers, all automated. Every feature change MUST state which layers it touches.

- **Unit**: pure logic with no I/O — metric computations, EV arithmetic, statistical/uniformity tests, Pool validation, Backtest math. Fast (sub-second suite).
- **Integration**: two or more real components in-process, network mocked with recorded fixtures — scraper-to-store round trips, report generation from stored Draws, Gate evaluation over a pinned fixture dataset.
- **System**: the entire pipeline against a pinned snapshot of history, producing a Play Plan end to end.
- **BDD**: Gherkin scenarios in business language for behavior-heavy areas — EV-Timing (play/skip), the Gate, and Play Plan composition. Scenarios ARE the acceptance criteria and execute as automated tests.

### Red/Green Discipline (NON-NEGOTIABLE)

No production code lands without a test that first failed. BDD scenarios for new behavior are written and reviewed before the code satisfying them. Bug fixes start with a failing regression test. Refactoring keeps the suite green throughout. Exploratory notebooks and scratch scripts are exempt until promoted into the product, at which point they require tests.

## Tooling & Workflow Constraints

- **Python**: uv-managed, pinned to 3.15 (floor 3.13 if required dependency wheels lag). The Homebrew system Python MUST NOT be used.
- **Pre-commit hooks** (via the pre-commit framework): lint and auto-format (ruff), type checking (mypy), secret scanning (gitleaks), hygiene (trailing whitespace, EOF newline, YAML/TOML validity, large-file guard), docs-link check.
- **Test suite placement**: fast unit tests on pre-push, not pre-commit; full suite in CI on every push.
- **Version control ignores**: local data stores and scraped datasets (anything under `data/`), generated reports, Python caches (`.venv`, `__pycache__`, `.pytest_cache`, `.mypy_cache`, `.ruff_cache`), coverage output, `.env` and secrets, OS junk. Committed: all source, `docs/` (specs, ADRs), `GLOSSARY.md`, lock files, project tooling configuration, and curated **test fixtures** (deterministic history snapshots live in version control; the ignore rules target live/local data stores, not fixtures).

## Development Workflow & Quality Gates

- Every pull request states which Core Principles it touches. The Gate (II) and Advisory-Only (III) rules are checked explicitly in review and in `/speckit.analyze`.
- Red/green evidence is required in review for changes to product code.
- Continuous integration runs lint, type checks, secret scanning, and the full test suite; a red build blocks merge.
- Documentation (README, GLOSSARY.md, ADRs, specs) is updated in the same change as the behaviour it describes.

## Governance

- This constitution supersedes all other project practices and documentation where they conflict.
- Amendments require a dated ADR-style note recording the change and its rationale, plus a semantic version bump: principle changes are MAJOR, procedural additions are MINOR, wording fixes are PATCH.
- Non-negotiables are non-negotiable only as written here; proposed exceptions must go through amendment, not ad-hoc review discretion.

**Version**: 1.0.0 | **Ratified**: 2026-12-15 | **Last Amended**: 2026-12-15
