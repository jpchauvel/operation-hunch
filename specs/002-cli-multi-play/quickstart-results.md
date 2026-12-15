# Quickstart Validation Results: `hunch multiplay`

**Feature**: 002-cli-multi-play | **Date**: 2026-12-15 | **Store**: deterministic
fixture history (`tests/fixtures/results-page.html`, 59 draws 2024-01-03 → 2024-08-28)

| Scenario (quickstart.md) | Result | Evidence |
|---|---|---|
| Setup — fixture ingest | PASS | 59 draws, 10/10 spot-check validated |
| S1 — own selection (md) | PASS | exit 0; Cost S/ 21.00, returns + comparison rendered, advisory line present |
| S2 — JSON carries the figures | PASS | `cost 21.0, draws_analyzed 59` + `advisory_notice` in JSON |
| S3 — seeded reproducibility | PASS | `--strategy random --seed 42` twice → `cmp` byte-identical; `seed: 42` recorded |
| S3b — seedless random | PASS | generated seed recorded in JSON output |
| S4 — seed on deterministic strategy | PASS | exit 2, "not valid for strategy 'frequency' (no randomness involved)" |
| S5 — model source | PASS | `source: model`, seed 7 honoured, `gate_verdict` reflected (None before any evaluation; `passed` shown when an evaluation is stored) |
| S6 — error paths | PASS | duplicates / out-of-pool / size 6 → exit 2 with FR-003 wording; empty store → exit 3 |
| SC-004 discoverability | PASS | `--help` lists `{frequency,random}` strategies and `{random,random_forest}` models |
| Advisory boundary (FR-009) | PASS | `test_plan_output_unchanged_by_multiplay` + `test_store_untouched_by_analysis` green |
| SC-002 byte-identical re-runs | PASS | `cmp` clean (seeded) and identical unseeded runs |
| SC-003 performance | PASS | full-history, 7-number analysis renders in well under 5 s (suite wall time ~3 s for 186 tests) |

Also verified live: the same command set runs against the real per-draw archive
(`https://www.tinkaresultados.com/sorteos-historicos`) — the analysis covers the
30 live-ingested draws with real prize tiers.

**Gates at validation time**: `ruff check .` clean · `ruff format --check .` clean ·
`mypy` clean · `pytest -q` 186 passed · `check_source_tracking.py` OK · docs-links OK.
