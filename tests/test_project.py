from pathlib import Path

import yaml

from airad.project import initialize_project, markdown_state, project_status


def test_init_creates_manifest_and_full_lifecycle(tmp_path: Path) -> None:
    root = initialize_project(tmp_path / "demo", "demo")
    manifest = yaml.safe_load((root / "AIRAD_MANIFEST.yaml").read_text())
    assert manifest["project"] == "demo"
    assert manifest["lifecycle"][-1] == "release_gate"
    assert (root / "06_evidence").is_dir()
    assert (root / "03_spec/ACCEPTANCE_CRITERIA.yaml").read_text().startswith("schema_version")


def test_init_refuses_nonempty_destination(tmp_path: Path) -> None:
    target = tmp_path / "existing"
    target.mkdir()
    (target / "user-data.txt").write_text("preserve me")
    try:
        initialize_project(target, "existing")
    except FileExistsError:
        pass
    else:
        raise AssertionError("expected refusal")
    assert (target / "user-data.txt").read_text() == "preserve me"


def test_markdown_requires_meaningful_content_for_every_section(tmp_path: Path) -> None:
    artifact = tmp_path / "INTENT.md"
    artifact.write_text("# Intent\n## Problem\nReal pain\n## Users\n[TODO]\n")
    assert markdown_state(artifact, ("Problem", "Users"))[0] == "PARTIAL"
    artifact.write_text("# Intent\n## Problem\nReal pain\n## Users\nOperators\n")
    assert markdown_state(artifact, ("Problem", "Users"))[0] == "PASS"


def test_new_project_fails_closed(tmp_path: Path) -> None:
    root = initialize_project(tmp_path / "demo", "demo")
    items, decision = project_status(root)
    states = {item.name: item.state for item in items}
    assert states["Intent"] == "INCOMPLETE"
    assert states["Acceptance criteria"] == "INCOMPLETE"
    assert states["Evidence"] == "INCOMPLETE"
    assert decision == "DENY"

