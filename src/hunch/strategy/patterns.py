"""Explicit versioned list of forbidden play patterns (FR-012).

The split-risk heuristic rejects obvious pattern sequences people play; this
list is versioned so changes to it are reviewable.
"""

from __future__ import annotations

import itertools

PATTERN_LIST_VERSION = "1.0"

# Documented famous sequences (normalized ascending).
FAMOUS_PATTERNS: tuple[tuple[int, ...], ...] = (
    (1, 2, 3, 4, 5, 6),
    (7, 14, 21, 28, 35, 42),
    (5, 10, 15, 20, 25, 30),
    (1, 2, 4, 8, 16, 32),
)

CONSECUTIVE_RUN = 3  # >= 3 consecutive numbers
PROGRESSION_MIN_LENGTH = 4  # arithmetic progressions of >= 4 numbers
PROGRESSION_STEPS = range(2, 11)  # with step 2-10 (step 1 is the consecutive rule)


def has_consecutive_run(numbers: tuple[int, ...], length: int = CONSECUTIVE_RUN) -> bool:
    ordered = sorted(numbers)
    run = 1
    for prev, cur in itertools.pairwise(ordered):
        run = run + 1 if cur == prev + 1 else 1
        if run >= length:
            return True
    return False


def has_arithmetic_progression(
    numbers: tuple[int, ...],
    min_length: int = PROGRESSION_MIN_LENGTH,
    steps: range = PROGRESSION_STEPS,
) -> bool:
    values = set(numbers)
    for step in steps:
        run = 1
        for n in sorted(values):
            if n - step in values:
                run += 1
                if run >= min_length:
                    return True
            else:
                run = 1
    return False


def matches_famous_pattern(numbers: tuple[int, ...]) -> bool:
    return tuple(sorted(numbers)) in FAMOUS_PATTERNS
