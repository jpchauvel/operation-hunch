"""CLI error taxonomy (Principle IV).

Exit codes: HunchError → 1 (runtime), PreconditionError → 3 (unmet precondition),
UsageError → 2 (invalid user input reaching a handler).
"""

from __future__ import annotations


class HunchError(RuntimeError):
    """Base class for errors reported to the user (exit 1)."""


class UsageError(HunchError):
    """Invalid user input (exit 2): bad selection, unknown id, ambiguous flags."""


class PreconditionError(HunchError):
    """Unmet precondition, e.g. store not initialized (exit 3)."""
