"""Split-risk heuristic (FR-012).

Heuristic, not a measured probability: ticket-popularity data does not exist
publicly. The heuristic spreads plays across the full Pool, rejects plays
entirely within 1-31 (birthdays), and rejects forbidden pattern sequences from
the versioned list in `patterns.py`. Labelled as a heuristic wherever it
appears.
"""

from __future__ import annotations

from hunch.store.store import POOL_SIZE
from hunch.strategy import patterns

HEURISTIC_LABEL = "split-risk heuristic"
LOW_NUMBER_BOUND = 31


def evaluate_play(numbers: tuple[int, ...]) -> list[str]:
    """Return the heuristic violation descriptions for one 6-number play."""
    violations: list[str] = []
    if all(n <= LOW_NUMBER_BOUND for n in numbers):
        violations.append(f"all numbers within 1-{LOW_NUMBER_BOUND} (birthday clustering)")
    if patterns.has_consecutive_run(numbers):
        violations.append(f"contains {patterns.CONSECUTIVE_RUN}+ consecutive numbers")
    if patterns.has_arithmetic_progression(numbers):
        violations.append("contains an arithmetic progression of 4+ numbers (step 2-10)")
    if patterns.matches_famous_pattern(numbers):
        violations.append("matches a documented famous pattern")
    return violations


def is_compliant(numbers: tuple[int, ...]) -> bool:
    return not evaluate_play(numbers)


def split_risk_note(numbers: tuple[int, ...]) -> str:
    """Human-readable note, always labelled as a heuristic (FR-012)."""
    violations = evaluate_play(numbers)
    if not violations:
        return (
            f"{HEURISTIC_LABEL.capitalize()}: play spreads across the full Pool (1-{POOL_SIZE}); "
            "no low-only or pattern-sequence characteristics found (heuristic, not measured probability)."
        )
    return (
        f"{HEURISTIC_LABEL.capitalize()} warnings (heuristic, not measured probability): "
        + "; ".join(violations)
    )
