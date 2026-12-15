-- Canonical store schema for Operation Hunch (specs/001-hunch-operation/data-model.md).
-- Optional operator-published fields are NULL = explicitly absent (never imputed).

CREATE TABLE IF NOT EXISTS regimes (
    regime_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    name           TEXT NOT NULL UNIQUE,
    pool_size      INTEGER NOT NULL,
    draws_per_week INTEGER NOT NULL,
    effective_from TEXT NOT NULL, -- ISO date, inclusive
    effective_to   TEXT,          -- ISO date, inclusive; NULL = regime still open
    created_at     TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS draws (
    draw_number  INTEGER PRIMARY KEY,  -- unique operator identifier
    draw_date    TEXT NOT NULL,
    numbers      TEXT NOT NULL,        -- canonical comma-separated sorted 6-of-pool
    boliyapa     INTEGER,              -- NULL when unpublished
    si_o_si      INTEGER,              -- NULL when unpublished
    pozo_amount  REAL,                 -- NULL when unpublished
    regime_id    INTEGER NOT NULL REFERENCES regimes(regime_id),
    ingested_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS prize_tiers (
    draw_number  INTEGER NOT NULL REFERENCES draws(draw_number),
    tier_index   INTEGER NOT NULL,
    tier_name    TEXT NOT NULL,
    winners      INTEGER,              -- NULL when unpublished
    prize_amount REAL,                 -- NULL when unpublished
    PRIMARY KEY (draw_number, tier_index),
    CHECK (winners IS NULL OR winners >= 0),
    CHECK (prize_amount IS NULL OR prize_amount >= 0)
);

-- FR-003: history gaps recorded explicitly with a reason.
CREATE TABLE IF NOT EXISTS gaps (
    draw_number INTEGER PRIMARY KEY,
    reason      TEXT NOT NULL,
    recorded_at TEXT NOT NULL
);

-- Gate status: only src/hunch/gate/ writes to this table.
CREATE TABLE IF NOT EXISTS gate_evaluations (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    model_id                  TEXT NOT NULL,
    evaluated_at              TEXT NOT NULL,
    mean_model_return         REAL NOT NULL,
    mean_baseline_return      REAL NOT NULL,
    margin                    REAL NOT NULL,
    significance_json         TEXT NOT NULL,
    verdict                   TEXT NOT NULL CHECK (verdict IN ('passed', 'failed')),
    noise_disclaimer_included INTEGER NOT NULL,
    low_confidence            INTEGER NOT NULL
);

-- Play Plans (immutable once produced; same inputs + seed => identical plan).
CREATE TABLE IF NOT EXISTS play_plans (
    plan_id                TEXT PRIMARY KEY,
    draw_number            INTEGER NOT NULL REFERENCES draws(draw_number),
    created_at             TEXT NOT NULL,
    ev_flag                TEXT NOT NULL CHECK (ev_flag IN ('play', 'skip')),
    ev_assessment_json     TEXT NOT NULL,
    seed                   INTEGER NOT NULL,
    recommendations_json   TEXT NOT NULL,
    models_consulted_json  TEXT NOT NULL,
    retrospective          INTEGER NOT NULL DEFAULT 0
);

-- Play Log: records plays the human already purchased (Principle III).
CREATE TABLE IF NOT EXISTS play_log (
    entry_id     TEXT PRIMARY KEY,
    draw_number  INTEGER NOT NULL,
    numbers      TEXT NOT NULL,
    stake        REAL NOT NULL CHECK (stake > 0),
    purchased_at TEXT NOT NULL,
    plan_ref     TEXT,
    source       TEXT NOT NULL CHECK (source IN ('plan', 'human')),
    realized_json TEXT,                -- NULL until settled
    settled_at   TEXT
);

CREATE INDEX IF NOT EXISTS idx_draws_date ON draws(draw_date);
CREATE INDEX IF NOT EXISTS idx_play_log_draw ON play_log(draw_number);
