# Research: Hunch Operation

**Feature**: 001-hunch-operation | **Date**: 2026-12-15 | **Status**: Complete (all NEEDS CLARIFICATION resolved)

## R-1: Python 3.15 feasibility under uv

**Decision**: Python 3.15, uv-managed, pinned via `.python-version`. No floor downgrade required.

**Rationale**: Verified empirically this session — `uv venv --python 3.15` provisions uv-managed CPython 3.15, and the full dependency set resolves to wheels: pandas 3.1.2, numpy, scipy 1.18.1, scikit-learn 1.10.0, requests 2.34.2, beautifulsoup4, openai, pytest 9.2.0, pytest-bdd 9.0.1, mypy, ruff 0.17.7. The constitution's 3.13 floor is therefore unnecessary for this feature. Homebrew Python is not used, per the constitution.

**Alternatives considered**: Python 3.14 floor (rejected — unnecessary now that 3.15 wheels exist); uv-managed 3.15.2 already on disk (rejected in favor of the pinned latest 3.15 line, which uv downloads).

## R-2: LLM integration — Kilo/Globant (OpenAI-compatible)

**Decision**: Use the `openai` Python SDK configured as an OpenAI-compatible client: `base_url = https://api.clients.globant.com/chat/completions`, API key read exclusively from the `KILO_API_KEY` environment variable, model ID `globant_dgx/GLM-5.3-Flash`, `temperature=0` for reproducibility-friendliness. The LLM module receives only the deterministic metrics/report JSON as input and returns rationale text; a post-generation validator scans the rationale for numeric tokens and requires each to match a value present in the input JSON (FR-013 / Principle I). Unmatched numbers cause a regeneration attempt and then a hard error.

**Rationale**: The endpoint is OpenAI-compatible, so the standard SDK with a `base_url` override is the least-code integration (YAGNI — no custom HTTP client, no new SDK). Environment-variable auth keeps the secret out of the repo; gitleaks (pre-commit) plus the constitution's `.env` ignore rule enforce this mechanically. **Security note**: a bearer token was pasted into the planning conversation; it is intentionally absent from every artifact here, must be provided at runtime via `KILO_API_KEY`, and should be rotated.

**Alternatives considered**: raw `httpx` calls (rejected — reinvents retries/auth the SDK provides); a local model (rejected — conflicts with the user-specified Kilo endpoint); putting model config in a committed TOML file *without* the key — chosen: model/base URL may be committed as defaults, the key may not.

## R-3: CLI framework

**Decision**: stdlib `argparse` with subparsers; one subcommand per capability (`ingest`, `report`, `plan`, `backtest`, `log`, `metrics`), `--json` for structured output.

**Rationale**: Six commands with simple argument shapes don't justify a framework dependency (Principle V). Text I/O and exit-code semantics are fully controllable, satisfying Principle IV.

**Alternatives considered**: Typer/Click (richer UX, extra dependency + plugin layers — rejected as speculative); a REPL (rejected — not scriptable).

## R-4: BDD tooling

**Decision**: pytest-bdd 9.0.1 with Gherkin feature files under `tests/bdd/features/`.

**Rationale**: Constitution mandates Gherkin scenarios as executable acceptance criteria for EV-Timing, the Gate, and Play Plan composition; pytest-bdd keeps BDD in the same runner as the other layers (single CI command).

**Alternatives considered**: behave (separate runner, duplicates CI plumbing — rejected); hand-rolled scenario tables (not Gherkin, fails constitution wording — rejected).

## R-5: Statistics and the random baseline

**Decision**: Uniformity tests via `scipy.stats.chisquare` (multinomial goodness-of-fit on per-number frequencies); bootstrap significance for the Gate via numpy PCG64 with recorded seed; uniform-random baseline = uniform sampling of 6-of-53 combinations per simulated play, same stake as the strategy under test.

**Rationale**: chi-square is the standard multinomial uniformity test; bootstrap over walk-forward results implements the clarified 95% significance criterion (Clarifications, 2026-12-15). PCG64 + recorded seed satisfies Principle VI.

**Alternatives considered**: Bayesian multinomial estimation (more machinery, no added decision value for a binary gate — rejected); Kolmogorov–Smirnov on gaps as the primary test (tests a different hypothesis; kept as a report metric, not the Gate statistic).

## R-6: Scraping strategy

**Decision**: `requests` + `beautifulsoup4` against the official results pages (authoritative source per spec Assumptions); recorded HTML fixtures in `tests/fixtures/` drive all offline tests; incremental ingestion keyed on draw number/date; structure discontinuities (pool-size changes) detected and stored as regime markers.

**Rationale**: The official pages publish per-draw numbers, extra balls, pozo, and per-tier winners/prizes (verified during specification; consistent with the Algoritmo-Tinka project's approach). Fixtures keep integration/system tests deterministic and CI network-free.

**Alternatives considered**: third-party aggregators (non-authoritative — rejected); manual dataset maintenance (fragile, error-prone — kept as import fallback only); Selenium/browser automation (unnecessary for static result pages, ToS risk — rejected).

## R-7: First Hunch Model candidate

**Decision**: Random Forest classifier (scikit-learn) over the feature set identified in the specification's draft (date parts, per-number frequency, recency, prize impact), wrapped in the Hunch Model interface; expected outcome is a Gate **fail** (draws are IID), and the system must handle that gracefully — fallback selection is uniform + split-risk heuristic.

**Rationale**: Honors the user-selected Algoritmo-Tinka concept while the Gate (Principle II) prevents unverified influence. The interface admits frequency-weighting and future models without new plumbing.

**Alternatives considered**: frequency-weighting-only model (trivial, also gated); adopting the Algoritmo-Tinka code directly (wrong shape: Flask/xlsx cache, ungated predictions — rejected per ADR-adjacent interview decision to reimplement).

## R-8: Secrets and LLM configuration

**Decision**: `KILO_API_KEY` from the environment (or a gitignored `.env`); base URL and model ID (`globant_dgx/GLM-5.3-Flash`) may be committed as defaults. gitleaks in pre-commit plus the constitution's ignore policy protect against token leakage. The token pasted during planning was never written to any tracked file and should be rotated.

**Alternatives considered**: committing the key (rejected — constitution + gitleaks would block it); interactive key entry per run (rejected — friction with no security gain for a single-user CLI).
