"""Check that no Python source under src/ or tests/ is swallowed by gitignore.

An unanchored ignore rule (e.g. `reports/`) can exclude an entire source
package from version control while every local gate stays green — fresh
checkouts then break. This guard fails when any `*.py` file under `src/` or
`tests/` matches a gitignore pattern.

Usage: python scripts/check_source_tracking.py [--root PATH]
Exit codes: 0 clean, 1 ignored source files found.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path


def ignored_source_files(root: Path) -> list[Path]:
    files = sorted(
        p
        for pattern in ("src", "tests")
        for p in (root / pattern).rglob("*.py")
        if "__pycache__" not in p.parts
    )
    if not files:
        return []
    proc = subprocess.run(
        ["git", "-C", str(root), "check-ignore", "--", *(str(f.relative_to(root)) for f in files)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    return [
        root / line.strip() for line in proc.stdout.splitlines() if line.strip()
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    args = parser.parse_args()
    root = args.root.resolve()

    bad = ignored_source_files(root)
    if bad:
        print("ERROR: gitignored source files found (they vanish from checkouts):")
        for f in bad:
            print(f"  {f.relative_to(root)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
