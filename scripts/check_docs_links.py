"""Check relative markdown links in documentation resolve to real files.

Usage: python scripts/check_docs_links.py [paths...]
Exits 1 if any relative link target is missing. Anchors are ignored.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def iter_markdown(roots: list[Path]) -> list[Path]:
    if roots:
        return [
            p for root in roots for p in ([root] if root.is_file() else sorted(root.rglob("*.md")))
        ]
    return sorted(
        p
        for p in Path().rglob("*.md")
        if not {".venv", "node_modules", ".agents"}.intersection(p.parts)
    )


def main() -> int:
    broken: list[str] = []
    for md in iter_markdown([Path(a) for a in sys.argv[1:]]):
        text = md.read_text(encoding="utf-8")
        for match in LINK_RE.finditer(text):
            target = match.group(1)
            if target.startswith(("http://", "https://", "mailto:", "#")):
                continue
            path_part = target.split("#", 1)[0]
            if not path_part:
                continue
            resolved = (md.parent / path_part).resolve()
            if not resolved.exists():
                broken.append(f"{md}: {target}")
    for line in broken:
        print(f"broken link: {line}")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
