"""Shared fixtures for BDD scenarios: a synthetic store with a controlled
pozo state and prize tier averages."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from hunch.store.store import Draw, PrizeTier, Store

TIER_PRIZES = {6: 1_000_000.0, 5: 20_000.0, 4: 800.0, 3: 40.0}
TIER_NAMES = {6: "Sena", 5: "Cinco", 4: "Cuatro", 3: "Tres"}


def make_synthetic_store(
    tmp_path: Path, n_draws: int = 30, pozo: float | None = 100_000_000.0
) -> Store:
    """Deterministic synthetic history: uniform numbers, fixed tier prizes.

    Default pozo sits comfortably above the break-even level at the cheapest
    simple play (S/ 5.00 → break-even ≈ S/ 83.2M), so default scenarios get a
    "play" verdict."""
    rng = np.random.Generator(np.random.PCG64(99))
    store = Store(tmp_path / "synthetic.sqlite3")
    store.upsert_regime("classic", 53, 2, date(2024, 1, 3))
    day = date(2024, 1, 3)
    tiers = tuple(PrizeTier(TIER_NAMES[m], 1, TIER_PRIZES[m]) for m in (6, 5, 4, 3))
    for i in range(n_draws):
        numbers = sorted(int(x) for x in rng.choice(np.arange(1, 54), size=6, replace=False))
        store.insert_draw(
            Draw(
                draw_number=2000 + i,
                draw_date=day,
                numbers=tuple(numbers),
                boliyapa=None,
                si_o_si=None,
                pozo_amount=pozo,
                prize_tiers=tiers,
                regime_id=1,
            )
        )
        day += timedelta(days=3 if i % 2 == 0 else 4)
    return store


@pytest.fixture()
def store(tmp_path: Path) -> Store:
    return make_synthetic_store(tmp_path)
