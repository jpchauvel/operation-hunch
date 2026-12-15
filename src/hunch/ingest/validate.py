"""Validation spot-check (FR-004): re-normalize a configurable sample of rows
and require a 100% match against the store. Deterministic sample — no RNG.
"""

from __future__ import annotations

from hunch.ingest.normalize import PartialDrawError, normalize_draw
from hunch.store.store import Draw, Store

DEFAULT_SAMPLE_SIZE = 10


def validate_spot_check(
    store: Store,
    rows: list[dict[str, str]],
    sample_size: int = DEFAULT_SAMPLE_SIZE,
) -> dict:
    """Compare a deterministic sample of parsed rows with stored draws.

    Returns {"sampled": int, "matched": int}; a match rate below 100% fails
    FR-004 and the CLI exits 3.
    """
    if not rows:
        return {"sampled": 0, "matched": 0}
    stride = max(1, len(rows) // max(1, sample_size))
    sampled_rows = rows[::stride][:sample_size]
    matched = 0
    for row in sampled_rows:
        try:
            candidate = normalize_draw(row)
        except (PartialDrawError, ValueError):
            continue  # rejected rows are disclosed separately, never count as matches
        stored = store.get_draw(candidate.draw_number)
        if stored is not None and _equivalent(candidate, stored):
            matched += 1
    return {"sampled": len(sampled_rows), "matched": matched}


def _equivalent(candidate: Draw, stored: Draw) -> bool:
    return (
        candidate.draw_number == stored.draw_number
        and candidate.draw_date == stored.draw_date
        and candidate.numbers == stored.numbers
        and candidate.boliyapa == stored.boliyapa
        and candidate.si_o_si == stored.si_o_si
        and candidate.pozo_amount == stored.pozo_amount
    )
