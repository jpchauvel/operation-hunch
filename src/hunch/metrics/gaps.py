"""Last-seen gap metrics: draws since each number last appeared (FR-006)."""

from __future__ import annotations

from typing import Any

from hunch.store.store import Draw, POOL_SIZE


def last_seen_gaps(draws: list[Draw]) -> dict[str, Any]:
    ordered = sorted(draws, key=lambda d: d.draw_number)
    last_seen: dict[int, int] = {}
    for index, draw in enumerate(ordered):
        for number in draw.numbers:
            last_seen[number] = index
    total = len(ordered)
    return {
        "gaps": {
            str(n): (total - 1 - last_seen[n]) if n in last_seen else total
            for n in range(1, POOL_SIZE + 1)
        },
        "draws_considered": total,
    }
