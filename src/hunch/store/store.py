"""SQLite canonical store: schema and access layer.

Canonical entity definitions live in specs/001-hunch-operation/data-model.md.
Optional fields are `None` = explicitly absent (FR-002), never imputed.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
POOL_SIZE = 53


def utcnow() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def validate_numbers(numbers: tuple[int, ...], pool_size: int = POOL_SIZE) -> None:
    """Enforce Draw.numbers rules: exactly 6 distinct values within the pool."""
    if len(numbers) != 6:
        raise ValueError(f"a draw/play needs exactly 6 numbers, got {len(numbers)}")
    if len(set(numbers)) != 6:
        raise ValueError("draw numbers must be distinct")
    for n in numbers:
        if not 1 <= n <= pool_size:
            raise ValueError(f"number {n} outside pool 1-{pool_size}")


@dataclass(frozen=True)
class PrizeTier:
    tier_name: str
    winners: int | None
    prize_amount: float | None


@dataclass(frozen=True)
class Draw:
    draw_number: int
    draw_date: date
    numbers: tuple[int, ...]  # sorted, 6 distinct pool values
    boliyapa: int | None = None
    si_o_si: int | None = None
    pozo_amount: float | None = None
    prize_tiers: tuple[PrizeTier, ...] = ()
    regime_id: int | None = None
    ingested_at: str | None = None


@dataclass(frozen=True)
class Regime:
    regime_id: int
    name: str
    pool_size: int
    draws_per_week: int
    effective_from: date
    effective_to: date | None


@dataclass(frozen=True)
class Gap:
    draw_number: int
    reason: str
    recorded_at: str


def _iso(d: date) -> str:
    return d.isoformat()


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


class Store:
    """Access layer over the SQLite canonical store."""

    def __init__(self, path: str | Path = "data/hunch.sqlite3") -> None:
        self.path = Path(path)
        if self.path != Path(":memory:"):
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(self.path))
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))

    # -- transactions ------------------------------------------------------

    def transaction(self) -> sqlite3.Connection:
        """Each draw is committed in a single transaction (ordering-independent races)."""
        return self._conn

    def commit(self) -> None:
        self._conn.commit()

    def close(self) -> None:
        self._conn.close()

    # -- regimes -----------------------------------------------------------

    def upsert_regime(
        self,
        name: str,
        pool_size: int,
        draws_per_week: int,
        effective_from: date,
        effective_to: date | None = None,
    ) -> int:
        self._conn.execute(
            "INSERT INTO regimes (name, pool_size, draws_per_week, effective_from, effective_to, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(name) DO UPDATE SET pool_size=excluded.pool_size, "
            "draws_per_week=excluded.draws_per_week, effective_from=excluded.effective_from, "
            "effective_to=excluded.effective_to",
            (
                name,
                pool_size,
                draws_per_week,
                _iso(effective_from),
                _iso(effective_to) if effective_to else None,
                utcnow(),
            ),
        )
        self.commit()
        row = self._conn.execute("SELECT regime_id FROM regimes WHERE name = ?", (name,)).fetchone()
        assert row is not None
        return int(row["regime_id"])

    def regimes(self) -> list[Regime]:
        rows = self._conn.execute("SELECT * FROM regimes ORDER BY effective_from").fetchall()
        return [
            Regime(
                regime_id=int(r["regime_id"]),
                name=str(r["name"]),
                pool_size=int(r["pool_size"]),
                draws_per_week=int(r["draws_per_week"]),
                effective_from=_parse_date(str(r["effective_from"])),
                effective_to=_parse_date(str(r["effective_to"])) if r["effective_to"] else None,
            )
            for r in rows
        ]

    # -- draws -------------------------------------------------------------

    def insert_draw(self, draw: Draw) -> None:
        """Plain insert; raises sqlite3.IntegrityError on a duplicate draw_number."""
        validate_numbers(draw.numbers, self.pool_size_for(draw))
        with self._conn:
            self._conn.execute(
                "INSERT INTO draws (draw_number, draw_date, numbers, boliyapa, si_o_si, pozo_amount, regime_id, ingested_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    draw.draw_number,
                    _iso(draw.draw_date),
                    ",".join(str(n) for n in draw.numbers),
                    draw.boliyapa,
                    draw.si_o_si,
                    draw.pozo_amount,
                    draw.regime_id,
                    draw.ingested_at or utcnow(),
                ),
            )
            for idx, tier in enumerate(draw.prize_tiers):
                self._conn.execute(
                    "INSERT INTO prize_tiers (draw_number, tier_index, tier_name, winners, prize_amount) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (draw.draw_number, idx, tier.tier_name, tier.winners, tier.prize_amount),
                )

    def insert_draw_if_absent(self, draw: Draw) -> bool:
        """Idempotent insert; returns True when the draw was newly stored."""
        try:
            self.insert_draw(draw)
        except sqlite3.IntegrityError:
            self._conn.rollback()
            return False
        return True

    def pool_size_for(self, draw: Draw) -> int:
        if draw.regime_id is None:
            return POOL_SIZE
        row = self._conn.execute(
            "SELECT pool_size FROM regimes WHERE regime_id = ?", (draw.regime_id,)
        ).fetchone()
        return int(row["pool_size"]) if row else POOL_SIZE

    def get_draw(self, draw_number: int) -> Draw | None:
        row = self._conn.execute(
            "SELECT * FROM draws WHERE draw_number = ?", (draw_number,)
        ).fetchone()
        if row is None:
            return None
        return self._draw_from_row(row)

    def list_draws(
        self,
        from_date: date | None = None,
        to_date: date | None = None,
        regime_id: int | None = None,
    ) -> list[Draw]:
        query = "SELECT * FROM draws WHERE 1=1"
        params: list[Any] = []
        if from_date is not None:
            query += " AND draw_date >= ?"
            params.append(_iso(from_date))
        if to_date is not None:
            query += " AND draw_date <= ?"
            params.append(_iso(to_date))
        if regime_id is not None:
            query += " AND regime_id = ?"
            params.append(regime_id)
        query += " ORDER BY draw_number"
        return [self._draw_from_row(r) for r in self._conn.execute(query, params).fetchall()]

    def count_draws(self) -> int:
        return int(self._conn.execute("SELECT COUNT(*) FROM draws").fetchone()[0])

    def _draw_from_row(self, row: sqlite3.Row) -> Draw:
        tier_rows = self._conn.execute(
            "SELECT tier_name, winners, prize_amount FROM prize_tiers "
            "WHERE draw_number = ? ORDER BY tier_index",
            (row["draw_number"],),
        ).fetchall()
        return Draw(
            draw_number=int(row["draw_number"]),
            draw_date=_parse_date(str(row["draw_date"])),
            numbers=tuple(int(n) for n in str(row["numbers"]).split(",")),
            boliyapa=row["boliyapa"],
            si_o_si=row["si_o_si"],
            pozo_amount=row["pozo_amount"],
            prize_tiers=tuple(
                PrizeTier(
                    tier_name=str(t["tier_name"]),
                    winners=t["winners"],
                    prize_amount=t["prize_amount"],
                )
                for t in tier_rows
            ),
            regime_id=row["regime_id"],
            ingested_at=str(row["ingested_at"]),
        )

    # -- gaps (FR-003) ------------------------------------------------------

    def record_gap(self, draw_number: int, reason: str) -> None:
        with self._conn:
            self._conn.execute(
                "INSERT INTO gaps (draw_number, reason, recorded_at) VALUES (?, ?, ?) "
                "ON CONFLICT(draw_number) DO UPDATE SET reason=excluded.reason",
                (draw_number, reason, utcnow()),
            )

    def gaps(self) -> list[Gap]:
        rows = self._conn.execute("SELECT * FROM gaps ORDER BY draw_number").fetchall()
        return [Gap(int(r["draw_number"]), str(r["reason"]), str(r["recorded_at"])) for r in rows]

    def wipe_draws(self) -> None:
        """--from-scratch support: remove all draws, tiers and gaps."""
        with self._conn:
            self._conn.execute("DELETE FROM prize_tiers")
            self._conn.execute("DELETE FROM draws")
            self._conn.execute("DELETE FROM gaps")

    # -- gate status (only gate/ writes) ------------------------------------

    def save_gate_evaluation(self, evaluation: dict[str, Any]) -> int:
        with self._conn:
            cur = self._conn.execute(
                "INSERT INTO gate_evaluations (model_id, evaluated_at, mean_model_return, "
                "mean_baseline_return, margin, significance_json, verdict, noise_disclaimer_included, "
                "low_confidence) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    evaluation["model_id"],
                    evaluation["evaluated_at"],
                    evaluation["mean_model_return"],
                    evaluation["mean_baseline_return"],
                    evaluation["margin"],
                    json.dumps(evaluation["significance"]),
                    evaluation["verdict"],
                    1 if evaluation["noise_disclaimer_included"] else 0,
                    1 if evaluation["low_confidence"] else 0,
                ),
            )
        assert cur.lastrowid is not None
        return cur.lastrowid

    def latest_gate_evaluation(self, model_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM gate_evaluations WHERE model_id = ? ORDER BY id DESC LIMIT 1",
            (model_id,),
        ).fetchone()
        if row is None:
            return None
        return {
            "model_id": str(row["model_id"]),
            "evaluated_at": str(row["evaluated_at"]),
            "mean_model_return": float(row["mean_model_return"]),
            "mean_baseline_return": float(row["mean_baseline_return"]),
            "margin": float(row["margin"]),
            "significance": json.loads(str(row["significance_json"])),
            "verdict": str(row["verdict"]),
            "noise_disclaimer_included": bool(row["noise_disclaimer_included"]),
            "low_confidence": bool(row["low_confidence"]),
        }

    def list_model_ids(self) -> list[str]:
        """All models that have at least one Gate evaluation."""
        rows = self._conn.execute("SELECT DISTINCT model_id FROM gate_evaluations").fetchall()
        return sorted(str(r["model_id"]) for r in rows)

    def passed_model_ids(self) -> list[str]:
        """Models whose latest Gate evaluation verdict is `passed`."""
        return [
            model_id
            for model_id in self.list_model_ids()
            if (self.latest_gate_evaluation(model_id) or {}).get("verdict") == "passed"
        ]

    # -- play plans ----------------------------------------------------------

    def save_play_plan(self, plan: dict[str, Any]) -> None:
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO play_plans (plan_id, draw_number, created_at, ev_flag, "
                "ev_assessment_json, seed, recommendations_json, models_consulted_json, retrospective) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    plan["plan_id"],
                    plan["draw_number"],
                    plan["created_at"],
                    plan["ev_flag"],
                    json.dumps(plan["ev_assessment"]),
                    plan["seed"],
                    json.dumps(plan["recommendations"]),
                    json.dumps(plan["models_consulted"]),
                    1 if plan.get("retrospective") else 0,
                ),
            )

    def get_play_plan(self, plan_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM play_plans WHERE plan_id = ?", (plan_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "plan_id": str(row["plan_id"]),
            "draw_number": int(row["draw_number"]),
            "created_at": str(row["created_at"]),
            "ev_flag": str(row["ev_flag"]),
            "ev_assessment": json.loads(str(row["ev_assessment_json"])),
            "seed": int(row["seed"]),
            "recommendations": json.loads(str(row["recommendations_json"])),
            "models_consulted": json.loads(str(row["models_consulted_json"])),
            "retrospective": bool(row["retrospective"]),
        }

    # -- play log -------------------------------------------------------------

    def add_play_log_entry(self, entry: dict[str, Any]) -> None:
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO play_log (entry_id, draw_number, numbers, stake, purchased_at, "
                "plan_ref, source, realized_json, settled_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    entry["entry_id"],
                    entry["draw_number"],
                    ",".join(str(n) for n in entry["numbers"]),
                    entry["stake"],
                    entry["purchased_at"],
                    entry.get("plan_ref"),
                    entry["source"],
                    json.dumps(entry["realized"]) if entry.get("realized") is not None else None,
                    entry.get("settled_at"),
                ),
            )

    def list_play_log_entries(self, draw_number: int | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM play_log"
        params: list[Any] = []
        if draw_number is not None:
            query += " WHERE draw_number = ?"
            params.append(draw_number)
        query += " ORDER BY purchased_at, entry_id"
        return [self._play_log_from_row(r) for r in self._conn.execute(query, params).fetchall()]

    def get_play_log_entry(self, entry_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM play_log WHERE entry_id = ?", (entry_id,)
        ).fetchone()
        return self._play_log_from_row(row) if row else None

    def update_play_log_realized(self, entry_id: str, realized: dict[str, Any]) -> None:
        with self._conn:
            self._conn.execute(
                "UPDATE play_log SET realized_json = ?, settled_at = ? WHERE entry_id = ?",
                (json.dumps(realized), utcnow(), entry_id),
            )

    def _play_log_from_row(self, row: sqlite3.Row) -> dict[str, Any]:
        realized = json.loads(str(row["realized_json"])) if row["realized_json"] else None
        return {
            "entry_id": str(row["entry_id"]),
            "draw_number": int(row["draw_number"]),
            "numbers": tuple(int(n) for n in str(row["numbers"]).split(",")),
            "stake": float(row["stake"]),
            "purchased_at": str(row["purchased_at"]),
            "plan_ref": row["plan_ref"],
            "source": str(row["source"]),
            "realized": realized,
            "settled_at": row["settled_at"],
        }
