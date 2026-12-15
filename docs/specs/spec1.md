# Draft Specification 1 — AI Front-First Tinka Strategy Harness

> **Status**: Draft (interview outcome). This is *not* the Spec-Kit specification itself;
> it is the raw material for the future `/speckit.specify` pass. Feed this to spec-kit
> when the feature branch is created.
>
> **Created**: 2026-12-15
> **Source**: Grilling interview (3 rounds) between the owner and the AI harness.
> **Companion documents**: [GLOSSARY.md](../../GLOSSARY.md) (locked terms),
> [ADR 0001](../adr/0001-gated-hunch-models.md), [ADR 0002](../adr/0002-advisory-only-harness.md)

## 1. Problem statement

La Tinka (Peru, [latinka.com.pe](https://www.latinka.com.pe)) is a lottery: 6 numbers
drawn from a pool of 53, twice a week (Wednesday and Sunday, ~22:50). The probability
of matching all 6 is 1 in C(53,6) = 22,957,480, and the operator's house edge is
substantial. The owner wants an **AI front-first harness** that:

1. Ingests and analyses the complete history of past Tinka draws.
2. Rigorously tests the hunch that draws deviate from uniform randomness (i.e. that
   some numbers are "inclined" to appear), instead of assuming it.
3. Uses every defensible lever — draw timing, prize-splitting avoidance, bankroll
   policy, and (only if proven) statistical biases — to produce strategic play
   recommendations that **reduce/limit the effective house edge**.

**Honest framing (non-negotiable premise of the spec)**: no number-picking scheme can
change the probability of matching a physical lottery draw. The levers that can move
*expected value* are: (a) *when* to play (Pozo Millonario rollovers raise the jackpot
component of EV), (b) *which* numbers to pick (unpopular combinations reduce
prize-splitting, raising conditional EV), and (c) *how much* to play (budget policy).
Number-selection schemes only earn influence over plays through the Gate (§5).

## 2. Scope

- **In scope (v1)**: La Tinka only (6/53). Advisory only — the harness never purchases
  plays. CLI tool, local canonical store, statistical reports, Play Plans, backtests.
- **Out of scope (v1)**: sibling games (Kábala, Gana Diario, La Granjita, Kinelo,
  Ganagol, Video Loterías), automated purchasing / account integration, web UI,
  LLM-in-the-loop generation of new analyses (AI is the *interpretation* layer;
  all number-crunching is deterministic code).

## 3. Roles and deliverables

- **Role**: advisory analyst. The human decides whether to buy what the Play Plan
  proposes and records actual plays in the Play Log.
- **Per-draw deliverable — Play Plan**: for a specified Draw, a ranked set of
  recommended 6-number combinations (count derived from the configured budget),
  each with rationale; the draw's EV assessment with a play/skip flag based on the
  current Pozo Millonario state; and split-risk notes.
- **Standing deliverable — statistical report**: generated in one command; includes
  all must-have metrics (§4) and uniformity test results (§6).

## 4. Metrics catalogue

**Must-have (P1)**:

- Per-number frequency over the full history and over trailing windows.
- Last-seen gap per number ("due" analysis) — reported, never recommended from alone.
- Sum / odd-even / low-high (1–31 vs 32–53) spread distributions of winning draws.
- Rollover and Pozo Millonario growth history.
- Implied payout ratio per draw → measured House Edge over time.
- **Backtest harness**: walk-forward simulation of any strategy or Hunch Model vs.
  the random baseline (§7).

**Nice-to-have (P2/P3)**: co-occurrence matrix of numbers within draws; consecutive-
number occurrence rates; prize-tier hit frequencies reconciled against theoretical
odds.

## 5. Hunch Models and the Gate

- A **Hunch Model** is any algorithm that generates number recommendations from
  history. The first candidate is an RF-style model inspired by
  [Algoritmo-Tinka](https://github.com/Sunndess/Algoritmo-Tinka) (features: date parts,
  winners & prizes per draw, global number frequency, recency, big-prize impact);
  we reimplement the concept rather than vendor the code (see ADR 0001).
- **Gate rule**: a Hunch Model's output may influence a Play Plan only if it beats the
  random baseline in a walk-forward Backtest over the full history, evaluated on
  realized prize money, with no data peeking (training data strictly precedes each
  simulated draw). Pass/fail and margins are reported every time.
- The Gate report must state what a pass cannot guarantee (historical noise ≠ future edge).
- If the uniformity tests find *no* significant deviation (the expected outcome),
  the system falls back to uniform selection + split-risk avoidance, and reports that
  finding as a first-class result — not as a failure.

## 6. Data

- **Source**: scraping the official La Tinka results pages (validated by the
  Algoritmo-Tinka project's approach); official pages expose, per draw, winners and
  prize amounts per tier.
- **Canonical store**: local SQLite; the scraper is idempotent and safe to re-run.
- **Draw record fields**: draw number, date, the 6 winning numbers, Boliyapa ball,
  "Sí o Sí" result, Pozo Millonario amount, winners and prize amount per tier (soles).
  Fields the operator does not publish are stored as explicitly null — never imputed.
- **Depth & integrity**: target is the complete history since inception (two draws
  per week since the 1990s, ~2,700+ draws). Gaps are recorded with a reason.
  A validation pass spot-checks a sample of draws against the official results pages.

## 7. Strategy levers (v1)

1. **EV-per-draw timing**: compute each draw's EV from the current Pozo Millonario +
   rollover state; flag play/skip.
2. **Split-risk heuristic**: spread picks across 1–53; avoid all-≤31 (birthday)
   combinations and arithmetic/famous patterns. Documented as a heuristic — no sales
   data exists to measure popularity. *(NEEDS CLARIFICATION for spec-kit: any source
   of number-popularity data, if one ever appears.)*
3. **Bankroll policy**: configurable weekly budget, per-draw stake (default: cheapest
   simple play — negative EV means volume only amplifies the edge), stop-loss, and
   EV-driven skip flags. Only a sufficiently large Pozo Millonario justifies more
   than the minimum stake.
4. Multiple-play (Multi-Play) optimization is computed and reported in v1, but does
   not drive recommendations (P2).

## 8. Tooling constraints

- **Python 3.15, uv-managed** — pinned via uv (`.python-version`); never the
  Homebrew-installed system Python. Floor: 3.13 if a required dependency (e.g.
  scikit-learn wheels) lags on 3.15.
- CLI + SQLite + reports (Markdown/JSON). Libraries: pandas/numpy/scipy (stats),
  scikit-learn (RF candidate), requests/beautifulsoup4 (scraping).
- Language: English with Spanish domain terms preserved verbatim (Pozo Millonario,
  Boliyapa, Sí o Sí) — spellings pinned in GLOSSARY.md.

## 9. Success criteria (measurable)

- SC-1: Complete Tinka draw history ingested and validated (sampled spot-checks
  against official results pass).
- SC-2: Statistical report generated by a single command.
- SC-3: Play Plan generated for any specified draw in under one minute.
- SC-4: Backtest comparing strategy vs. random baseline over the full history,
  reported as a distribution with theoretical EV as reference line.

## 10. Open items for the spec-kit pass

- Exact CLI command names and flags (proposed: `ingest`, `report`, `plan --draw`,
  `backtest --model`, `log`, `metrics`).
- Gate threshold formalization (significance level, margin over baseline).
- Whether "no effect" fallback selection should be seeded deterministically for
  reproducibility (recommended: yes, configurable seed).
- Legal/regulatory note: advisory-only stance is also a ToS-risk containment decision
  (see ADR 0002).
