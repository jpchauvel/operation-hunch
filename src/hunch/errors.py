"""CLI error taxonomy (Principle IV).

Exit codes: HunchError → 1 (runtime), PreconditionError → 3 (unmet precondition);
usage errors exit 2 via argparse.
"""

from __future__ import annotations


class HunchError(RuntimeError):
    """Base class for errors reported to the user (exit 1)."""


class PreconditionError(HunchError):
    """Unmet precondition, e.g. store not initialized (exit 3)."""
