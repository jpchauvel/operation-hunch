"""T069: no source module may be silently swallowed by a gitignore rule.

The unanchored `reports/` rule once excluded the whole `src/hunch/reports/`
package from version control — every fresh checkout was broken while local
gates stayed green. This guard fails when any Python source under `src/` or
`tests/` matches a gitignore pattern.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).parents[2] / "scripts" / "check_source_tracking.py"


def test_no_source_file_is_gitignored() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, f"gitignored source files found:\n{result.stdout}{result.stderr}"


def test_guard_detects_an_ignored_source(tmp_path: Path) -> None:
    """Negative control: a deliberately-ignored py file is reported."""
    root = tmp_path / "repo"
    (root / "src" / "pkg").mkdir(parents=True)
    (root / ".gitignore").write_text("reports/\n")
    (root / "src" / "pkg" / "mod.py").write_text("x = 1\n")
    (root / "src" / "pkg" / "reports.py").write_text("x = 2\n")  # tracked, fine
    (root / "src" / "reports" / "hidden.py").parent.mkdir(parents=True)
    (root / "src" / "reports" / "hidden.py").write_text("x = 3\n")  # ignored!
    import subprocess

    proc = subprocess.run(
        ["git", "init", "-q", str(root)], capture_output=True, text=True, timeout=60
    )
    assert proc.returncode == 0
    proc = subprocess.run(
        [sys.executable, str(SCRIPT), "--root", str(root)],
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert proc.returncode == 1
    assert "hidden.py" in proc.stdout
