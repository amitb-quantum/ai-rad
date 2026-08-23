#!/usr/bin/env python3
"""Fail when a repository-local Markdown link points to a missing path."""

from __future__ import annotations

from pathlib import Path
import re
from urllib.parse import unquote


ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def main() -> int:
    failures: list[str] = []
    checked = 0
    for document in sorted(ROOT.rglob("*.md")):
        if any(part in {".git", ".venv", "build", "dist"} for part in document.parts):
            continue
        for line_number, line in enumerate(document.read_text(encoding="utf-8").splitlines(), 1):
            for match in LINK.finditer(line):
                raw = match.group(1).strip().strip("<>")
                if raw.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target_text = unquote(raw.split("#", 1)[0])
                if not target_text:
                    continue
                checked += 1
                target = (document.parent / target_text).resolve()
                if not target.exists():
                    failures.append(f"{document.relative_to(ROOT)}:{line_number}: missing {raw}")
    if failures:
        print("Broken local Markdown links:")
        print("\n".join(failures))
        return 1
    print(f"Documentation links: PASS ({checked} local targets checked)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
