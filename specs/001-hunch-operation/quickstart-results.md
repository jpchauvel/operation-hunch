# Quickstart Validation Results — 001-hunch-operation

Executed 2026-12-15 against the committed fixtures, `HUNCH_DB` pointed at a throwaway store.
All five scenarios **PASS**; all four test suites **PASS** (131 tests).

## Scenario 1 — Ingestion is idempotent and validated (SC-001, FR-004/005) — PASS

- First run: `Ingested 59 new draws, 1 gaps recorded, 10/10 draws validated (spot-check)`, exit 0.
  Gap `draw 1040` and regime changes `regime-2024-01-03`, `regime-2024-02-28` reported.
- Second run: `Ingested 0 new draws`, exit 0 → idempotent; validation still 10/10.

## Scenario 2 — Statistical report incl. uniformity verdict (SC-003) — PASS

- Single command, 0.64 s (target < 1 min, SC-003).
- Metrics present: frequencies, gaps, spreads, rollover, payout, uniformity, multiplay.
- `uniformity.verdict: no_significant_deviation` on the uniform fixture history.

## Scenario 3 — Play Plan with EV-Timing and traceable rationale (SC-002/SC-005/006) — PASS

- `ev_flag: skip` computed from the fixture pozo state; exit 0.
- EV-driven skip (FR-018, `skip_on_low_ev` default): a genuine low-EV verdict
  suppresses recommendations while the full assessment (break-even pozo,
  distance) is still delivered; the missing-pozo skip (FR-010) still delivers
  the rest of the plan, including recommendations.
- No recommendation consists entirely of 1–31; split-risk notes label the heuristic.
- `KILO_API_KEY` unset → `rationale: "llm_unavailable"`; plan still succeeds (FR-013).
- Two runs with `--seed 42` → **byte-identical** JSON (SC-006).

## Scenario 4 — Gate decides model influence (FR-008/009, SC-004) — PASS

- `hunch backtest --model random_forest --seed 7 --json`: 1.3 s (target < 5 min, SC-004).
- `significance: bootstrap @ 0.95 → not_significant`; `verdict: failed` for the toy RF model.
- `noise_disclaimer` present; failed model → `models_consulted: []` in subsequent plans (FR-008).

## Scenario 5 — Play Log measures reality (FR-014) — PASS

- `log add` (human purchase), `log settle` (exit 0 with the official result ingested;
  PreconditionError → exit 3 verified for a date not in the store), `log performance`
  reports cumulative staked S/ 5.00, realized return, net and variance vs theoretical EV.
- Nothing in this path contacts the operator (Principle III).

## Automated suites — ALL GREEN

| Suite | Result |
|-------|--------|
| `pytest tests/unit` | pass (sub-second) |
| `pytest tests/integration` | pass |
| `pytest tests/system` | pass |
| `pytest tests/bdd` | pass (EV-Timing, Gate, Play Plan, Retrospective) |
| full `pytest` | **131 passed in 1.7 s** |
| `ruff check .` | clean |
| `scripts/check_docs_links.py` | exit 0 |

## Performance verification (SC-002/SC-003/SC-004) — PASS

| Target | Measured | Limit |
|--------|----------|-------|
| `hunch plan` (SC-002) | 0.21 s | < 1 min |
| `hunch report` (SC-003) | 0.64 s | < 1 min |
| full-history backtest (SC-004) | 1.30 s | < 5 min |

## Security pass (T055) — PASS

- `gitleaks detect` (git mode): **no leaks found**; the `--no-git` scan's single finding is the
  local gitignored `.env` (by design: `KILO_API_KEY` lives only in the environment/gitignored file,
  never committed, never logged).
- `KILO_API_KEY` is read exclusively via `os.environ` in `src/hunch/llm/client.py`.
- No operator purchase code paths in `src/` — `hunch log add` only records plays the human
  already bought (Principle III); the only outbound HTTP is read-only result scraping.

## Cleanup (T057) — PASS

- `ruff check .`: clean. `mypy src`: `Success: no issues found in 43 source files`.
- Seed audit (Principle VI): Play Plan output carries `seed` and encodes it in `plan_id`
  (`PP-<date>-<seed>`); Backtest output carries `seed` and `significance.seed`. Statistics-only
  reports consume no RNG and need no seed.
- Commit history organized per story checkpoints (US1+US2, US3, US4, US5, US6).
