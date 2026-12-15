"""Seeded RNG utility (constitution Principle VI).

Every random draw in the harness flows through numpy PCG64 here so the seed can
be recorded in outputs and identical inputs reproduce identical results.
"""

from __future__ import annotations

import numpy as np


def make_rng(seed: int | None = None) -> tuple[np.random.Generator, int]:
    """Return (generator, seed_used).

    An explicit seed is honoured verbatim; when omitted, a fresh OS-seeded seed
    is generated and returned so callers can record it in their outputs.
    """
    if seed is None:
        seed = int(np.random.SeedSequence().generate_state(1)[0])
    return np.random.Generator(np.random.PCG64(seed)), seed


def sample_numbers(rng: np.random.Generator, pool_size: int = 53, count: int = 6) -> list[int]:
    """Draw `count` distinct numbers uniformly from the pool 1..pool_size."""
    return sorted(
        int(n) for n in rng.choice(np.arange(1, pool_size + 1), size=count, replace=False)
    )
