"""Play Log storage (US5, T047).

Records plays the human already purchased — `hunch log add` never contacts the
operator (Principle III). Entries link to Draws and optionally to Play Plans
(`plan_ref`); `source` records `plan` | `human`.
"""

from __future__ import annotations

import json
import uuid
from datetime import date
from typing import Any

from hunch.errors import HunchError, PreconditionError
from hunch.playlog.performance import matches_to_tier, prize_for_matches
from hunch.store.store import Store, utcnow

VALID_SOURCES = ("plan", "human")


class PlayLogStore:
    """Play Log CRUD on top of the shared store (schema `play_log`)."""

    def __init__(self, store: Store) -> None:
        self._store = store

    def add(
        self,
        draw_number: int,
        numbers: tuple[int, ...],
        stake: float,
        purchased_at: date | None = None,
        plan_ref: str | None = None,
        source: str = "human",
    ) -> str:
        if source not in VALID_SOURCES:
            raise HunchError(f"invalid play source: {source!r} (must be 'plan' or 'human')")
        if len(numbers) != 6 or len(set(numbers)) != 6:
            raise HunchError("a Play is exactly 6 distinct pool numbers")
        if not (min(numbers) >= 1 and max(numbers) <= 53):
            raise HunchError("play numbers must be within the Pool")
        if stake <= 0:
            raise HunchError("stake must be positive")
        entry_id = f"PL-{uuid.uuid4().hex[:12]}"
        self._store._conn.execute(
            "INSERT INTO play_log (entry_id, draw_number, numbers, stake, purchased_at,"
            " plan_ref, source, realized_json, settled_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL)",
            (
                entry_id,
                draw_number,
                ",".join(str(n) for n in sorted(numbers)),
                stake,
                (purchased_at or date.today()).isoformat(),
                plan_ref,
                source,
            ),
        )
        self._store._conn.commit()
        return entry_id

    def list_entries(self, draw_number: int | None = None) -> list[dict]:
        query = "SELECT * FROM play_log"
        params: tuple = ()
        if draw_number is not None:
            query += " WHERE draw_number = ?"
            params = (draw_number,)
        query += " ORDER BY purchased_at, entry_id"
        rows = self._store._conn.execute(query, params).fetchall()
        return [self._row_to_entry(row) for row in rows]

    def settle(self, draw_number: int) -> int:
        """Populate `realized` for all recorded entries of a settled Draw.

        Exits 3 (PreconditionError) when the official result is not ingested.
        """
        draw = self._store.get_draw(draw_number)
        if draw is None:
            raise PreconditionError(
                f"official result for draw {draw_number} is not in the store — "
                "run `hunch ingest` first"
            )
        settled = 0
        for entry in self.list_entries(draw_number=draw_number):
            if entry["realized"] is not None:
                continue  # idempotent: already settled
            matches = len(set(entry["numbers"]) & set(draw.numbers))
            tier = matches_to_tier(matches)
            prize = prize_for_matches(draw.prize_tiers, matches)
            self._store._conn.execute(
                "UPDATE play_log SET realized_json = ?, settled_at = ? WHERE entry_id = ?",
                (
                    json.dumps({"matches": matches, "tier": tier, "prize": prize}),
                    utcnow(),
                    entry["entry_id"],
                ),
            )
            settled += 1
        self._store._conn.commit()
        return settled

    @staticmethod
    def _row_to_entry(row: Any) -> dict:
        realized = None
        if row["realized_json"] is not None:
            realized = json.loads(str(row["realized_json"]))
        return {
            "entry_id": str(row["entry_id"]),
            "draw_number": int(row["draw_number"]),
            "numbers": [int(n) for n in str(row["numbers"]).split(",")],
            "stake": float(row["stake"]),
            "purchased_at": str(row["purchased_at"]),
            "plan_ref": row["plan_ref"],
            "source": str(row["source"]),
            "realized": realized,
            "status": "settled" if realized is not None else "recorded",
        }
