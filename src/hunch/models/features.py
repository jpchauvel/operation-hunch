"""Feature construction for Hunch Models (research.md R-7).

Features per (draw context, pool number): date parts of the most recent draw,
the number's trailing frequency, recency (draws since last seen), and prize
impact (the number of prize-bearing draws it appeared in).
"""

from __future__ import annotations

from hunch.store.store import POOL_SIZE, Draw

FEATURE_NAMES = ["frequency_30", "frequency_all", "recency", "weekday", "month", "prize_draws"]


def draw_features(prior_draws: list[Draw]) -> list[list[float]]:
    """One feature row per pool number, computed from strictly-preceding draws."""
    ordered = sorted(prior_draws, key=lambda d: d.draw_number)
    last = ordered[-1] if ordered else None
    window = ordered[-30:]
    freq_all = [0] * (POOL_SIZE + 1)
    freq_30 = [0] * (POOL_SIZE + 1)
    recency = [len(ordered)] * (POOL_SIZE + 1)
    prize_draws = [0] * (POOL_SIZE + 1)
    for index, draw in enumerate(ordered):
        for n in draw.numbers:
            freq_all[n] += 1
            recency[n] = len(ordered) - 1 - index
            if draw.prize_tiers:
                prize_draws[n] += 1
    for draw in window:
        for n in draw.numbers:
            freq_30[n] += 1
    weekday = last.draw_date.weekday() if last else 0
    month = last.draw_date.month if last else 0
    return [
        [
            float(freq_30[n]),
            float(freq_all[n]),
            float(recency[n]),
            float(weekday),
            float(month),
            float(prize_draws[n]),
        ]
        for n in range(1, POOL_SIZE + 1)
    ]


def training_matrix(history: list[Draw]) -> tuple[list[list[float]], list[int]]:
    """Build (X, y) pairs: for each historical draw, features from strictly
    preceding draws; label = whether the pool number appeared (no peeking)."""
    xs: list[list[float]] = []
    ys: list[int] = []
    ordered = sorted(history, key=lambda d: d.draw_number)
    for i, draw in enumerate(ordered):
        prior = ordered[:i]
        if len(prior) < 10:
            continue
        rows = draw_features(prior)
        appeared = set(draw.numbers)
        for n in range(1, POOL_SIZE + 1):
            xs.append(rows[n - 1])
            ys.append(1 if n in appeared else 0)
    return xs, ys
