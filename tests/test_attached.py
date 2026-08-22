import json
from pathlib import Path

from git import Actor, Repo
import pytest
from typer.testing import CliRunner
import yaml

from airad.cli import app
from airad.attached import (
    AttachedProjectError,
    INTENT_SECTIONS,
    VALUE_SECTIONS,
    add_baseline_requirement,
    approve_scope,
    attach_project,
    evaluate_attached_gate,
    freeze_attached_spec,
    import_attached_junit,
    list_attached,
    record_attached_acceptance,
    resolve_attached,
    snapshot_attached,
    verify_attached_requirement,
)


def _repository(tmp_path: Path, name: str = "demo") -> Path:
    root = tmp_path / name
    (root / "src/demo").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "src/demo/__init__.py").write_text("VALUE = 1\n")
    (root / "tests/test_demo.py").write_text("def test_value():\n    assert True\n")
    (root / "pyproject.toml").write_text("[project]\nname='demo'\nversion='0.1.0'\n")
    (root / "README.md").write_text("# Demo\n")
    repo = Repo.init(root)
    repo.index.add(["README.md", "pyproject.toml", "src/demo/__init__.py", "tests/test_demo.py"])
    actor = Actor("AI-RAD Test", "airad@example.invalid")
    repo.index.commit("baseline", author=actor, committer=actor)
    repo.create_remote("origin", "https://example.invalid/org/demo.git")
    return root


def _complete_markdown(path: Path, title: str, sections: tuple[str, ...]) -> None:
    content = [f"# {title}", ""]
    for section in sections:
        content.extend([f"## {section}", "Reviewed project-specific content.", ""])
    path.write_text("\n".join(content))


def _prepared(tmp_path: Path) -> tuple[Path, Path, str]:
    root = _repository(tmp_path)
    state = tmp_path / "state"
    control, manifest, created = attach_project(root, "ai-rad", "demo", state)
    assert created is True
    project = manifest["project"]["id"]
    _complete_markdown(control / "intent/INTENT.md", "Intent", INTENT_SECTIONS)
    _complete_markdown(control / "intent/VALUE_HYPOTHESIS.md", "Value", VALUE_SECTIONS)
    add_baseline_requirement(
        project, "The package MUST preserve its tested behavior.", "reliability", "critical",
        "Run the bounded unit test suite.", state,
    )
    verify_attached_requirement(project, "BR-001", state)
    approve_scope(project, state)
    freeze_attached_spec(project, state)
    junit = tmp_path / "pytest.xml"
    junit.write_text("<testsuite tests='2' failures='0' errors='0'/>")
    acceptance = tmp_path / "acceptance.md"
    acceptance.write_text("The bounded behavior was observed.")
    import_attached_junit(project, junit, "conda run -n ai-rad pytest", state)
    record_attached_acceptance(project, "TEST-BR-001", "PASS", acceptance, True, state)
    return root, state, project


def _manifest(state: Path, project: str) -> tuple[Path, dict]:
    control, manifest = resolve_attached(project, state)
    return control, manifest


def test_clean_attached_project_with_bound_evidence_allows(tmp_path: Path) -> None:
    root, state, project = _prepared(tmp_path)
    result = evaluate_attached_gate(project, state)
    assert result["decision"] == "ALLOW", result
    assert all(check["status"] == "PASS" for check in result["checks"])
    assert result["evaluator"]["package_sha256"]
    assert result["evaluator"]["policy_version"] == "M4.1"
    assert Repo(root).is_dirty(untracked_files=True) is False


def test_draft_scope_denies_and_repeated_attach_is_idempotent(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    state = tmp_path / "state"
    first_control, first, created = attach_project(root, "ai-rad", "demo", state)
    second_control, second, created_again = attach_project(root, "ai-rad", "demo", state)
    renamed_control, renamed, renamed_created = attach_project(root, "ai-rad", "different display", state)
    assert created is True and created_again is False
    assert first_control == second_control
    assert renamed_control == first_control and renamed_created is False
    assert renamed["project"]["id"] == first["project"]["id"]
    assert first["project"]["id"] == second["project"]["id"]
    assert len(list_attached(state)) == 1
    result = evaluate_attached_gate(first["project"]["id"], state, write=False)
    assert result["decision"] == "DENY"
    assert next(check for check in result["checks"] if check["name"] == "approved_governed_scope")["status"] == "FAIL"


def test_source_change_after_evidence_denies(tmp_path: Path) -> None:
    root, state, project = _prepared(tmp_path)
    (root / "src/demo/__init__.py").write_text("VALUE = 2\n")
    result = evaluate_attached_gate(project, state, write=False)
    assert result["decision"] == "DENY"
    assert next(check for check in result["checks"] if check["name"] == "evaluated_source_binding")["status"] == "FAIL"


def test_evidence_content_drift_denies(tmp_path: Path) -> None:
    _, state, project = _prepared(tmp_path)
    control, _ = _manifest(state, project)
    evidence = json.loads((control / "evidence/EVIDENCE.json").read_text())
    source = control / evidence["test_results"]["source"]
    source.write_text("<testsuite tests='2' failures='1'/>")
    result = evaluate_attached_gate(project, state, write=False)
    check = next(item for item in result["checks"] if item["name"] == "test_evidence")
    assert result["decision"] == "DENY"
    assert check["status"] == "FAIL"
    assert "content changed" in check["detail"]


def test_dirty_target_tree_denies(tmp_path: Path) -> None:
    root, state, project = _prepared(tmp_path)
    (root / "scratch.txt").write_text("untracked")
    result = evaluate_attached_gate(project, state, write=False)
    check = next(item for item in result["checks"] if item["name"] == "target_git_cleanliness")
    assert result["decision"] == "DENY"
    assert check["status"] == "FAIL"


def test_evaluator_mismatch_never_reuses_allow(tmp_path: Path) -> None:
    _, state, project = _prepared(tmp_path)
    control, manifest = _manifest(state, project)
    manifest["evaluator"]["package_sha256"] = "0" * 64
    (control / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False))
    result = evaluate_attached_gate(project, state, write=False)
    assert result["decision"] == "DENY"
    assert next(check for check in result["checks"] if check["name"] == "evaluator_binding")["status"] == "FAIL"


def test_scope_change_makes_prior_evidence_stale(tmp_path: Path) -> None:
    _, state, project = _prepared(tmp_path)
    control, manifest = _manifest(state, project)
    manifest["source"]["governed_paths"].append("plugins/**")
    (control / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False))
    result = evaluate_attached_gate(project, state, write=False)
    assert result["decision"] == "DENY"
    assert next(check for check in result["checks"] if check["name"] == "approved_governed_scope")["status"] == "FAIL"


def test_new_tracked_file_outside_scope_denies(tmp_path: Path) -> None:
    root, state, project = _prepared(tmp_path)
    (root / "plugin.py").write_text("ENABLED = True\n")
    repo = Repo(root)
    repo.index.add(["plugin.py"])
    actor = Actor("AI-RAD Test", "airad@example.invalid")
    repo.index.commit("add implementation outside scope", author=actor, committer=actor)
    result = evaluate_attached_gate(project, state, write=False)
    check = next(item for item in result["checks"] if item["name"] == "tracked_scope_coverage")
    assert result["decision"] == "DENY"
    assert check["status"] == "FAIL"
    assert "plugin.py" in check["detail"]


def test_missing_target_environment_is_unable_and_denies(tmp_path: Path) -> None:
    _, state, project = _prepared(tmp_path)
    control, manifest = _manifest(state, project)
    manifest["runtime"]["environment"] = "definitely-missing-airad-env"
    (control / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False))
    result = evaluate_attached_gate(project, state, write=False)
    check = next(item for item in result["checks"] if item["name"] == "target_runtime")
    assert result["decision"] == "DENY"
    assert check["status"] == "UNABLE_TO_EVALUATE"


def test_moved_repository_uses_stable_identity_and_requires_relocation(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    state = tmp_path / "state"
    control, manifest, _ = attach_project(root, "ai-rad", "demo", state)
    moved = tmp_path / "moved-demo"
    root.rename(moved)
    with pytest.raises(AttachedProjectError, match="--relocate"):
        attach_project(moved, "ai-rad", "demo", state)
    moved_control, moved_manifest, created = attach_project(moved, "ai-rad", "demo", state, relocate=True)
    assert created is False
    assert moved_control == control
    assert moved_manifest["project"]["id"] == manifest["project"]["id"]
    assert moved_manifest["project"]["root"] == moved.as_posix()
    assert len(list_attached(state)) == 1


def test_attach_snapshot_and_gate_do_not_modify_target(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    before = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file() and ".git" not in path.parts}
    before_status = Repo(root).git.status("--porcelain")
    state = tmp_path / "state"
    _, manifest, _ = attach_project(root, "ai-rad", "demo", state)
    snapshot_attached(manifest)
    evaluate_attached_gate(manifest["project"]["id"], state, write=False)
    after = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file() and ".git" not in path.parts}
    assert after == before
    assert Repo(root).git.status("--porcelain") == before_status


def test_malformed_manifest_and_unavailable_root_fail_closed(tmp_path: Path) -> None:
    root, state, project = _prepared(tmp_path)
    control, manifest = _manifest(state, project)
    valid_text = (control / "manifest.yaml").read_text()
    manifest.pop("runtime")
    (control / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False))
    malformed = evaluate_attached_gate(project, state)
    assert malformed["decision"] == "DENY"
    assert malformed["evaluator"]["package_sha256"]
    (control / "manifest.yaml").write_text(valid_text)
    root.rename(tmp_path / "not-relocated")
    unavailable = evaluate_attached_gate(project, state, write=False)
    assert unavailable["decision"] == "DENY"
    assert next(check for check in unavailable["checks"] if check["name"] == "target_git_cleanliness")["status"] == "FAIL"


def test_attached_cli_complete_workflow(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    state = tmp_path / "state"
    runner = CliRunner()
    common = ["--state-home", str(state)]
    result = runner.invoke(app, [
        "attach", str(root), "--conda-env", "ai-rad", "--name", "demo", *common,
    ])
    assert result.exit_code == 0, result.output
    assert "DRAFT" in result.output
    listed = runner.invoke(app, ["attached", "--json", *common])
    assert listed.exit_code == 0, listed.output
    assert json.loads(listed.output)[0]["name"] == "demo"
    control, _ = resolve_attached("demo", state)
    _complete_markdown(control / "intent/INTENT.md", "Intent", INTENT_SECTIONS)
    _complete_markdown(control / "intent/VALUE_HYPOTHESIS.md", "Value", VALUE_SECTIONS)
    commands = [
        [
            "baseline-requirement", "demo", "The package MUST preserve behavior.",
            "--class", "reliability", "--severity", "critical",
            "--verification", "Run bounded tests.", *common,
        ],
        ["verify-requirement", "BR-001", "--project", "demo", *common],
        ["approve-scope", "demo", *common],
        ["bind-evaluator", "demo", *common],
        ["freeze-spec", "--project", "demo", *common],
    ]
    for command in commands:
        result = runner.invoke(app, command)
        assert result.exit_code == 0, result.output
    junit = tmp_path / "cli-junit.xml"
    junit.write_text("<testsuite tests='1' failures='0'/>")
    acceptance = tmp_path / "cli-acceptance.md"
    acceptance.write_text("Accepted.")
    commands = [
        [
            "import-junit", str(junit), "--command", "conda run -n ai-rad pytest",
            "--project", "demo", *common,
        ],
        [
            "record-evidence", "TEST-BR-001", "--result", "PASS", "--source",
            str(acceptance), "--human-acceptance", "--project", "demo", *common,
        ],
        ["snapshot", "demo", "--json", *common],
        ["status", "demo", "--json", *common],
        ["gate", "demo", "--json", *common],
    ]
    for command in commands:
        result = runner.invoke(app, command)
        assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["decision"] == "ALLOW"


def test_attached_cli_human_deny_and_error_paths(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    state = tmp_path / "state"
    runner = CliRunner()
    common = ["--state-home", str(state)]
    attach = ["attach", str(root), "--conda-env", "ai-rad", "--name", "demo", *common]
    assert runner.invoke(app, attach).exit_code == 0
    repeated = runner.invoke(app, attach)
    assert repeated.exit_code == 0
    assert "Already attached" in repeated.output
    listed = runner.invoke(app, ["attached", *common])
    assert listed.exit_code == 0
    assert "demo" in listed.output
    status = runner.invoke(app, ["status", "demo", *common])
    assert status.exit_code == 0
    assert "PRODUCTION GATE: DENY" in status.output
    snapshot = runner.invoke(app, ["snapshot", "demo", *common])
    assert snapshot.exit_code == 0
    assert "governed" in snapshot.output and "files" in snapshot.output
    gate = runner.invoke(app, ["gate", "demo", *common])
    assert gate.exit_code == 1
    assert "PRODUCTION GATE: DENY" in gate.output
    missing = runner.invoke(app, ["status", "missing", *common])
    assert missing.exit_code == 2
    assert "attached project not found" in missing.output
