#!/usr/bin/env python3
"""Perform deterministic high-confidence checks on the public tracked surface."""

from __future__ import annotations

from pathlib import Path
import re
import subprocess


ROOT = Path(__file__).resolve().parents[1]
SELF = Path(__file__).resolve()
MAX_FILE_BYTES = 1_000_000
SECRET_PATTERNS = {
    "private key": re.compile(rb"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY"),
    "AWS access key": re.compile(rb"AKIA[0-9A-Z]{16}"),
    "GitHub token": re.compile(rb"gh[pousr]_[A-Za-z0-9_]{30,}"),
    "Slack token": re.compile(rb"xox[baprs]-[A-Za-z0-9-]{20,}"),
    "assigned credential": re.compile(
        rb"(?im)^\s*(?:password|passwd|api[_-]?key|secret|token)\s*[:=]\s*['\"][^'\"\r\n]{8,}['\"]"
    ),
}
LOCAL_PATH = re.compile(rb"(?:/home/[^/\s]+|[A-Za-z]:\\\\Users\\\\[^\\\s]+)")


def tracked_files() -> list[Path]:
    result = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True,
    )
    return [ROOT / value.decode("utf-8") for value in result.stdout.split(b"\0") if value]


def historical_path_allowed(relative: Path) -> bool:
    name = relative.name
    return (
        relative in {
            Path("docs/README.md"),
            Path("docs/M7_PUBLIC_RELEASE_CANDIDATE.md"),
            Path("docs/M7_PUBLIC_REPOSITORY_AUDIT.md"),
        }
        or relative == Path("scripts/check_public_repo.py")
        or relative.parts[0] == "provenance"
        or (relative.parts[0] == "docs" and (name.startswith("M") or name == "SELF_DOGFOOD_ASSESSMENT.md"))
        or (relative.parts[0] == "scripts" and name.startswith(("m4_", "m5_", "m6_", "m7_")))
    )


def main() -> int:
    failures: list[str] = []
    local_metadata_files = 0
    files = tracked_files()
    for path in files:
        relative = path.relative_to(ROOT)
        if path.is_symlink():
            try:
                resolved = path.resolve(strict=True)
                resolved.relative_to(ROOT)
            except (FileNotFoundError, ValueError):
                failures.append(f"unsafe or broken symlink: {relative}")
            continue
        if not path.is_file():
            failures.append(f"tracked path is not a regular file: {relative}")
            continue
        size = path.stat().st_size
        if size > MAX_FILE_BYTES:
            failures.append(f"oversized tracked file ({size} bytes): {relative}")
        if path.name in {".env", ".env.local"} or path.suffix.lower() in {".pem", ".p12", ".key"}:
            failures.append(f"sensitive filename: {relative}")
        data = path.read_bytes()
        if path.resolve() != SELF:
            for label, pattern in SECRET_PATTERNS.items():
                if pattern.search(data):
                    failures.append(f"{label} signature: {relative}")
        if LOCAL_PATH.search(data):
            if historical_path_allowed(relative):
                local_metadata_files += 1
            else:
                failures.append(f"machine-specific path outside historical evidence: {relative}")
    if failures:
        print("Public repository audit: FAIL")
        print("\n".join(failures))
        return 1
    print(
        f"Public repository audit: PASS ({len(files)} tracked paths; "
        f"{local_metadata_files} historical files contain reproducibility paths)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
