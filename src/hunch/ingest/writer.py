"""Idempotent incremental writer for the canonical store.

Every draw is committed in a single transaction so concurrent runs serialize
and the final store state is ordering-independent (spec race edge case).
History gaps are recorded explicitly with a reason (FR-003).
"""

from __future__ import annotations

from hunch.ingest.regimes import RegimeSpec
from hunch.store.store import Draw, Store


def ensure_regimes(store: Store, specs: list[RegimeSpec]) -> list[dict]:
    """Persist detected regimes; report the ones newly created."""
    existing = {r.name for r in store.regimes()}
    changes: list[dict] = []
    for spec in specs:
        store.upsert_regime(
            name=spec.name,
            pool_size=spec.pool_size,
            draws_per_week=spec.draws_per_week,
            effective_from=spec.effective_from,
            effective_to=spec.effective_to,
        )
        if spec.name not in existing:
            changes.append(
                {
                    "name": spec.name,
                    "pool_size": spec.pool_size,
                    "draws_per_week": spec.draws_per_week,
                    "effective_from": spec.effective_from.isoformat(),
                    "effective_to": spec.effective_to.isoformat() if spec.effective_to else None,
                }
            )
    return changes


def assign_regime_ids(store: Store, draws: list[Draw]) -> list[Draw]:
    """Attach the regime in force on each draw's date."""
    regimes = store.regimes()
    result: list[Draw] = []
    for draw in draws:
        regime_id = None
        for regime in regimes:
            if draw.draw_date < regime.effective_from:
                continue
            if regime.effective_to is not None and draw.draw_date > regime.effective_to:
                continue
            regime_id = regime.regime_id
            break
        if regime_id is None:
            raise ValueError(f"no regime in force for draw {draw.draw_number} on {draw.draw_date}")
        result.append(Draw(**{**draw.__dict__, "regime_id": regime_id}))
    return result


def write_draws(store: Store, draws: list[Draw]) -> int:
    """Insert draws idempotently, one transaction per draw. Returns new-draw count."""
    inserted = 0
    for draw in draws:
        if store.insert_draw_if_absent(draw):  # commits in a single transaction
            inserted += 1
    return inserted


def record_source_gaps(store: Store, draw_numbers: list[int]) -> list[dict]:
    """Record missing draw numbers across the source range as explicit gaps."""
    if not draw_numbers:
        return []
    present = set(draw_numbers)
    gaps: list[dict] = []
    for number in range(min(present), max(present) + 1):
        if number not in present:
            store.record_gap(number, f"draw number {number} not present in official source")
            gaps.append(
                {
                    "draw_number": number,
                    "reason": f"draw number {number} not present in official source",
                }
            )
    return gaps
