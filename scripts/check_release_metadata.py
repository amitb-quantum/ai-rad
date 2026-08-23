#!/usr/bin/env python3
"""Check release-facing metadata and documented CLI names for consistency."""

from __future__ import annotations

from pathlib import Path
import re
import tomllib

import yaml
from typer.main import get_command

import airad
from airad.cli import app


ROOT = Path(__file__).resolve().parents[1]
POSITIONING = "Evidence-driven development assurance framework for AI-assisted software"
TAGLINE = "The code may be vibe-coded. The release is not."
REQUIRED = (
    "LICENSE",
    "CONTRIBUTING.md",
    "SECURITY.md",
    "CODE_OF_CONDUCT.md",
    "CHANGELOG.md",
    "docs/QUICKSTART.md",
    "docs/THREAT_MODEL.md",
    "docs/V0_1_RELEASE_CRITERIA.md",
    "docs/M7_PUBLIC_REPOSITORY_AUDIT.md",
    "examples/approval-workflow/run_demo.py",
    "examples/approval-workflow/TRANSCRIPT.txt",
    ".github/workflows/ci.yml",
)


def main() -> int:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["version"] == airad.__version__ == "0.1.1"
    assert project["description"] == POSITIONING
    assert project["license"] == "Apache-2.0"
    assert "Apache License" in (ROOT / "LICENSE").read_text(encoding="utf-8")[:200]
    for relative in REQUIRED:
        assert (ROOT / relative).is_file(), f"missing release file: {relative}"

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "evidence-driven development assurance framework" in readme.lower() and TAGLINE in readme
    transcript = (ROOT / "examples/approval-workflow/TRANSCRIPT.txt").read_text(encoding="utf-8")
    assert "PRODUCTION GATE: DENY" in transcript
    assert transcript.count("PRODUCTION GATE: ALLOW") == 2
    assert "2 passed" in transcript

    commands = set(get_command(app).commands)
    documented: set[str] = set()
    for relative in ("README.md", "docs/QUICKSTART.md", "docs/ATTACHED_PROJECTS.md"):
        text = (ROOT / relative).read_text(encoding="utf-8")
        documented.update(re.findall(r"\bairad\s+([a-z][a-z-]+)", text))
    unknown = documented - commands
    assert not unknown, f"documentation names unknown CLI commands: {sorted(unknown)}"

    workflow = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert "on" in workflow and set(workflow["on"]) == {"push", "pull_request"}
    job = workflow["jobs"]["ubuntu-26-04-python-3-12"]
    assert job["runs-on"] == "ubuntu-26.04"
    workflow_text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    for signal in ("pytest -W error", "python -m build", "run_demo.py", "airad --help"):
        assert signal in workflow_text, f"CI is missing: {signal}"

    print(
        f"Release metadata: PASS (version {project['version']}; "
        f"{len(documented)} documented CLI commands; Ubuntu 26.04 CI)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
