import hashlib
import json
import os
from pathlib import Path
import shutil
from typing import Callable, Iterator

from git import Actor, Repo
import pytest
from typer.testing import CliRunner
import yaml

import airad.attached
from airad.cli import app
from airad.execution import (
    ExecutionAttestationError,
    capture_execution,
    load_execution_receipt,
    review_untracked_exception,
)
from airad.attached import (
    AttachedCheck,
    AttachedProjectError,
    INTENT_SECTIONS,
    VALUE_SECTIONS,
    _evidence_bindings,
    add_baseline_requirement,
    approve_scope,
    attach_project,
    attached_status,
    bind_evaluator,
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


def _prepared(tmp_path: Path, pre_capture=None) -> tuple[Path, Path, str]:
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
    if pre_capture is not None:
        pre_capture(root, state, project, control)
    junit = control / "evidence/pytest.xml"
    junit_text = "<testsuite tests='2' failures='0' errors='0'/>"
    command = [
        "python", "-c",
        f"from pathlib import Path; Path({str(junit)!r}).write_text({junit_text!r})",
    ]
    receipt = capture_execution(project, command, [("junit", junit)], state)
    acceptance = tmp_path / "acceptance.md"
    acceptance.write_text("The bounded behavior was observed.")
    import_attached_junit(project, junit, " ".join(command), state, Path(receipt["source"]))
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
    assert result["evaluator"]["policy_version"] == "M5.1"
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


@pytest.fixture(scope="module")
def shared_project(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, str, Path]:
    """One allowed project for many tests, because preparing it is slow. Each test must restore what it changes."""
    _, state, project = _prepared(tmp_path_factory.mktemp("shared"))
    control, _ = _manifest(state, project)
    return state, project, control


@pytest.fixture
def without_conda(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip the two slow checks that start conda. Other tests cover them."""
    monkeypatch.setattr("airad.attached._runtime_check", lambda manifest: AttachedCheck("target_runtime", "PASS", "stub"))
    monkeypatch.setattr("airad.execution.validate_bound_execution", lambda *arguments: ("PASS", "stub"))


def _decisions(control: Path) -> tuple[str, bool]:
    result = json.loads((control / "adjudications/GATE_RESULT.json").read_text(encoding="utf-8"))
    report = (control / "adjudications/RELEASE_REPORT.md").read_text(encoding="utf-8")
    return result["decision"], f"## Production Gate: {result['decision']}" in report


@pytest.mark.parametrize(
    ("relative", "old", "new", "check"),
    [
        ("requirements/ACCEPTANCE_CRITERIA.yaml", b"requirement_ids:", b"requirement_ids: null\n  other:", "requirements_validity"),
        ("requirements/ACCEPTANCE_CRITERIA.yaml", b"id: TEST-BR-001", b"id: [TEST-BR-001]", "requirements_validity"),
        ("requirements/ACCEPTANCE_CRITERIA.yaml", b"id: TEST-BR-001", b"id: 2026-13-45", "requirements_validity"),
        ("requirements/ACCEPTANCE_CRITERIA.yaml", b"id: TEST-BR-001", b'id: "\\ud800"', "requirements_validity"),
        ("requirements/ACCEPTANCE_CRITERIA.yaml", b"criteria:", b"criteria: [junk]\nother:", "acceptance_evidence"),
        ("requirements/REQUIREMENTS.yaml", b"requirements:", b"requirements: [junk]\nother:", "unresolved_critical_requirements"),
        ("requirements/REQUIREMENTS.yaml", b"requirements:", b"requirements: null\nother:", "unresolved_critical_requirements"),
        ("intent/INTENT.md", b"#", b"\xff#", "intent_completeness"),
        ("evidence/EVIDENCE.json", b"{", b"\xff{", "evidence_validity"),
        ("evidence/EVIDENCE.json", b"{", b"[" * 200_000, "evidence_validity"),
        ("evidence/EVIDENCE.json", None, b"[]", "evidence_validity"),
        ("evidence/EVIDENCE.json", b'"source": "evidence/', b'"source": "\\u0000evidence/', "test_evidence"),
        ("evidence/EVIDENCE.json", b'"criterion_id": "TEST-BR-001"', b'"criterion_id": []', "acceptance_evidence"),
        ("evidence/EVIDENCE.json", b'"acceptance_results": [', b'"acceptance_results": null, "other": [', "acceptance_evidence"),
        ("manifest.yaml", b"governed_paths:\n", b"governed_paths:\n  - 2026-01-01\n", "approved_governed_scope"),
        ("manifest.yaml", b"approved_scope_sha256: ", b"approved_scope_sha256: 2026-01-01\n  other: ", "approved_governed_scope"),
        ("manifest.yaml", b"runtime:", b"runtime: null\nother:", "manifest_validity"),
        ("manifest.yaml", b"project:", b"project: null\nother:", "manifest_validity"),
        ("manifest.yaml", b"name: demo", b"name: [demo]", "manifest_validity"),
        ("manifest.yaml", b"source:", b"source: null\nother:", "manifest_validity"),
    ],
    ids=[
        "blank-field", "list-as-id", "impossible-date", "broken-unicode", "criterion-not-a-mapping", "requirement-not-a-mapping",
        "no-requirement-list", "intent-not-utf-8", "evidence-not-utf-8", "nested-too-deeply", "evidence-is-a-list",
        "null-byte-in-path", "list-as-criterion", "no-acceptance-list", "date-in-scope", "date-as-hash",
        "no-runtime", "no-project", "name-is-a-list", "no-source",
    ],
)
def test_malformed_attached_state_denies_and_replaces_an_earlier_allow(
    shared_project: tuple[Path, str, Path], without_conda: None,
    relative: str, old: bytes | None, new: bytes, check: str,
) -> None:
    state, project, control = shared_project
    assert evaluate_attached_gate(project, state)["decision"] == "ALLOW"
    assert _decisions(control) == ("ALLOW", True)
    path = control / relative
    content = path.read_bytes()
    try:
        if old is not None:
            assert old in content
        path.write_bytes(new if old is None else content.replace(old, new, 1))
        result = evaluate_attached_gate(project, state)
        assert attached_status(project, state)["decision"] == "DENY"
    finally:
        path.write_bytes(content)
    assert result["decision"] == "DENY"
    assert check in [item["name"] for item in result["checks"] if item["status"] != "PASS"]
    assert _decisions(control) == ("DENY", True)


def _second_requirement(requirements: dict, acceptance: dict) -> None:
    requirements["requirements"].append({**requirements["requirements"][0], "id": "BR-002"})


def _second_requirement_that_is_listed(requirements: dict, acceptance: dict) -> None:
    _second_requirement(requirements, acceptance)
    acceptance["criteria"][0]["requirement_ids"].append("BR-002")


def _second_criterion(**links: object) -> Callable[[dict, dict], None]:
    def change(requirements: dict, acceptance: dict) -> None:
        first = {key: value for key, value in acceptance["criteria"][0].items() if key != "requirement_ids"}
        acceptance["criteria"].append({**first, "id": "TEST-BR-002", **links})
    return change


def _links_as_a_mapping(requirements: dict, acceptance: dict) -> None:
    acceptance["criteria"][0]["requirement_ids"] = {"BR-001": "x"}


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (_second_requirement, "BR-002 names TEST-BR-001, which does not list it"),
        (_second_criterion(requirement_ids=[]), "TEST-BR-002 lists no requirements"),
        (_second_criterion(requirement_ids=None), "TEST-BR-002 lists no requirements"),
        (_second_criterion(), "TEST-BR-002 lists no requirements"),
        (_links_as_a_mapping, "TEST-BR-001 lists no requirements"),
        (_second_requirement_that_is_listed, None),
    ],
    ids=["requirement-not-listed", "empty", "blank", "missing", "not-a-list", "both-listed-is-allowed"],
)
def test_requirements_must_be_listed_by_their_acceptance_test(
    shared_project: tuple[Path, str, Path], without_conda: None, tmp_path: Path,
    change: Callable[[dict, dict], None], problem: str | None,
) -> None:
    state, project, control = shared_project
    names = ("requirements/REQUIREMENTS.yaml", "requirements/ACCEPTANCE_CRITERIA.yaml", "freezes/SPEC_FREEZE.json", "evidence/EVIDENCE.json")
    original = {name: (control / name).read_bytes() for name in names}
    documents = [yaml.safe_load(original[name]) for name in names[:2]]
    try:
        change(*documents)
        for name, document in zip(names[:2], documents):
            (control / name).write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
        freeze_attached_spec(project, state)
        # Repeat the evidence for the new freeze. The execution receipt is not repeated, because its check is a stub.
        evidence = json.loads(original["evidence/EVIDENCE.json"])
        evidence["test_results"]["spec_freeze_sha256"] = hashlib.sha256((control / "freezes/SPEC_FREEZE.json").read_bytes()).hexdigest()
        (control / "evidence/EVIDENCE.json").write_text(json.dumps(evidence), encoding="utf-8")
        note = tmp_path / "acceptance.md"
        note.write_text("The bounded behavior was observed.")
        for criterion in documents[1]["criteria"]:
            record_attached_acceptance(project, criterion["id"], "PASS", note, True, state)
        result = evaluate_attached_gate(project, state, write=False)
    finally:
        for name, content in original.items():
            (control / name).write_bytes(content)
    failed = {item["name"]: item["detail"] for item in result["checks"] if item["status"] != "PASS"}
    assert failed == ({"requirements_validity": problem} if problem else {})
    assert result["decision"] == ("DENY" if problem else "ALLOW")


def test_malformed_runtime_name_denies(shared_project: tuple[Path, str, Path]) -> None:
    state, project, control = shared_project
    path = control / "manifest.yaml"
    content = path.read_bytes()
    try:
        manifest = yaml.safe_load(content)
        manifest["runtime"]["environment"] = ["ai-rad"]
        path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")
        result = evaluate_attached_gate(project, state)
    finally:
        path.write_bytes(content)
    assert result["decision"] == "DENY"
    assert next(item for item in result["checks"] if item["name"] == "target_runtime")["status"] != "PASS"


@pytest.mark.skipif(not hasattr(os, "geteuid") or os.geteuid() == 0, reason="needs file permissions that apply")
def test_an_unreadable_attached_freeze_denies(shared_project: tuple[Path, str, Path], without_conda: None) -> None:
    state, project, control = shared_project
    assert evaluate_attached_gate(project, state)["decision"] == "ALLOW"
    freeze_path = control / "freezes/SPEC_FREEZE.json"
    mode = freeze_path.stat().st_mode
    freeze_path.chmod(0)
    try:
        result = evaluate_attached_gate(project, state)
    finally:
        freeze_path.chmod(mode)
    assert result["decision"] == "DENY"
    assert result["spec_freeze_sha256"] is None
    assert _decisions(control) == ("DENY", True)


@pytest.mark.parametrize(
    ("function", "check"),
    [("markdown_state", "intent_completeness"), ("snapshot_attached", "evaluated_source_binding")],
)
def test_an_attached_check_that_fails_unexpectedly_denies(
    shared_project: tuple[Path, str, Path], without_conda: None, monkeypatch: pytest.MonkeyPatch, function: str, check: str,
) -> None:
    state, project, _ = shared_project

    def fail(*arguments: object) -> None:
        raise RuntimeError("unexpected")

    monkeypatch.setattr(f"airad.attached.{function}", fail)
    result = evaluate_attached_gate(project, state, write=False)
    assert result["decision"] == "DENY"
    failed = {item["name"]: item["detail"] for item in result["checks"] if item["status"] != "PASS"}
    assert "RuntimeError: unexpected" in failed[check]


def test_one_malformed_manifest_does_not_block_other_attached_projects(
    shared_project: tuple[Path, str, Path], without_conda: None,
) -> None:
    state, project, control = shared_project
    other = control.parent / "aaa-malformed"
    other.mkdir()
    try:
        (other / "manifest.yaml").write_text("project: {name: [demo]}\nsource: null\n", encoding="utf-8")
        assert evaluate_attached_gate(project, state, write=False)["decision"] == "ALLOW"
        assert "aaa-malformed" in {item["id"] for item in list_attached(state)}
    finally:
        (other / "manifest.yaml").unlink()
        other.rmdir()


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
    upgraded = runner.invoke(app, ["upgrade-assurance", "demo", *common])
    assert upgraded.exit_code == 0, upgraded.output
    attested = runner.invoke(app, ["attest-environment", "demo", "--json", *common])
    assert attested.exit_code == 0, attested.output
    assert json.loads(attested.output)["package_inventory"]["package_count"] > 0
    reviewed = runner.invoke(app, [
        "review-untracked", "demo", "local.generated", "--classification", "generated",
        "--reason", "Reviewed fixture output.", "--reviewer", "CLI test reviewer",
        "--not-release-relevant", "--approve", *common,
    ])
    assert reviewed.exit_code == 0, reviewed.output
    assert "exception" in reviewed.output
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
    junit = control / "evidence/cli-junit.xml"
    junit_text = "<testsuite tests='1' failures='0'/>"
    execution_command = [
        "python", "-c",
        f"from pathlib import Path; Path({str(junit)!r}).write_text({junit_text!r})",
    ]
    captured = runner.invoke(app, [
        "capture-execution", "demo", "--junit", str(junit), *common, "--json", "--",
        *execution_command,
    ])
    assert captured.exit_code == 0, captured.output
    receipt = json.loads(captured.output)["source"]
    acceptance = tmp_path / "cli-acceptance.md"
    acceptance.write_text("Accepted.")
    commands = [
        [
            "import-junit", str(junit), "--command", "conda run -n ai-rad pytest",
            "--project", "demo", "--receipt", receipt, *common,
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


def _receipt_for(state: Path, project: str) -> tuple[Path, dict]:
    control, _ = resolve_attached(project, state)
    evidence = json.loads((control / "evidence/EVIDENCE.json").read_text())
    binding = evidence["test_results"]["execution_receipt"]
    return load_execution_receipt(control, binding["source"])


def test_execution_receipt_records_exact_machine_context(tmp_path: Path) -> None:
    _, state, project = _prepared(tmp_path)
    path, receipt = _receipt_for(state, project)
    assert path.is_file()
    assert receipt["command"][0:2] == ["python", "-c"]
    assert receipt["exit_code"] == 0
    assert receipt["source_snapshot_before"] == receipt["source_snapshot_after"]
    assert receipt["environment_attestation_before"]["attestation_sha256"]
    assert receipt["environment_attestation_before"] == receipt["environment_attestation_after"]
    assert receipt["produced_artifacts"][0]["kind"] == "junit"
    assert receipt["produced_artifacts"][0]["produced_during_execution"] is True
    assert receipt["receipt_sha256"]
    assert receipt["execution_inputs_sha256"]
    assert receipt["execution_context_sha256"]


def test_simulated_environment_change_after_receipt_denies(tmp_path: Path, monkeypatch) -> None:
    _, state, project = _prepared(tmp_path)
    import airad.execution as execution
    original = execution.capture_environment_attestation

    def changed(control, manifest, write=True):
        value = original(control, manifest, write)
        if not write:
            value = dict(value)
            value["attestation_sha256"] = "f" * 64
        return value

    monkeypatch.setattr(execution, "capture_environment_attestation", changed)
    result = evaluate_attached_gate(project, state, write=False)
    check = next(item for item in result["checks"] if item["name"] == "execution_receipt")
    assert result["decision"] == "DENY"
    assert check["status"] == "FAIL"
    assert "current target environment differs" in check["detail"]


def test_receipt_produced_artifact_substitution_denies(tmp_path: Path) -> None:
    _, state, project = _prepared(tmp_path)
    control, _ = resolve_attached(project, state)
    _, receipt = _receipt_for(state, project)
    artifact = control / receipt["produced_artifacts"][0]["source"]
    artifact.write_text("<testsuite tests='2' failures='2'/>")
    result = evaluate_attached_gate(project, state, write=False)
    check = next(item for item in result["checks"] if item["name"] == "execution_receipt")
    assert result["decision"] == "DENY"
    assert "produced artifact is missing, changed, or unproven" in check["detail"]


def test_receipt_file_mutation_denies(tmp_path: Path) -> None:
    _, state, project = _prepared(tmp_path)
    path, _ = _receipt_for(state, project)
    path.write_text(path.read_text() + "\n")
    result = evaluate_attached_gate(project, state, write=False)
    check = next(item for item in result["checks"] if item["name"] == "execution_receipt")
    assert result["decision"] == "DENY"
    assert "content changed" in check["detail"]


def test_refrozen_spec_after_receipt_denies(tmp_path: Path) -> None:
    _, state, project = _prepared(tmp_path)
    control, _ = resolve_attached(project, state)
    requirements = control / "requirements/REQUIREMENTS.yaml"
    document = yaml.safe_load(requirements.read_text())
    document["requirements"][0]["statement"] += " Updated specification."
    requirements.write_text(yaml.safe_dump(document, sort_keys=False))
    freeze_attached_spec(project, state)
    result = evaluate_attached_gate(project, state, write=False)
    check = next(item for item in result["checks"] if item["name"] == "execution_receipt")
    assert result["decision"] == "DENY"
    assert "specification freeze differs" in check["detail"]


def test_reviewed_nonrelease_untracked_file_can_allow(tmp_path: Path) -> None:
    def setup(root, state, project, _control):
        (root / "generated.log").write_text("local generated output\n")
        review_untracked_exception(
            project, "generated.log", "generated", "Bounded test-generated local output.",
            False, "test reviewer", True, state,
        )

    _, state, project = _prepared(tmp_path, setup)
    result = evaluate_attached_gate(project, state, write=False)
    cleanliness = next(item for item in result["checks"] if item["name"] == "target_git_cleanliness")
    assert result["decision"] == "ALLOW", result
    assert cleanliness["status"] == "PASS"
    assert "1 reviewed untracked exception" in cleanliness["detail"]


def test_blanket_untracked_exception_is_rejected(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    state = tmp_path / "state"
    _, manifest, _ = attach_project(root, "ai-rad", "demo", state)
    with pytest.raises(ExecutionAttestationError, match="blanket"):
        review_untracked_exception(
            manifest["project"]["id"], "**", "generated", "Everything is ignored.",
            False, "reviewer", True, state,
        )


def test_governed_symlink_escape_denies_without_following(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    link = root / "src/demo/escape.py"
    link.symlink_to("/etc/passwd")
    repo = Repo(root)
    repo.index.add(["src/demo/escape.py"])
    actor = Actor("AI-RAD Test", "airad@example.invalid")
    repo.index.commit("add unsafe symlink", author=actor, committer=actor)
    state = tmp_path / "state"
    _, manifest, _ = attach_project(root, "ai-rad", "demo", state)
    approve_scope(manifest["project"]["id"], state)
    snapshot = snapshot_attached(manifest)
    link_record = next(item for item in snapshot["files"] if item["path"] == "src/demo/escape.py")
    assert link_record["kind"] == "symlink"
    assert link_record["target"] == "/etc/passwd"
    assert link_record["bytes"] == len("/etc/passwd")
    result = evaluate_attached_gate(manifest["project"]["id"], state, write=False)
    check = next(item for item in result["checks"] if item["name"] == "repository_link_submodule_semantics")
    assert result["decision"] == "DENY"
    assert "absolute governed symlink is unsafe" in check["detail"]


def test_missing_governed_submodule_fails_closed(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    repo = Repo(root)
    pointer = repo.head.commit.hexsha
    repo.git.update_index("--add", "--cacheinfo", f"160000,{pointer},src/vendor")
    actor = Actor("AI-RAD Test", "airad@example.invalid")
    repo.index.commit("add missing submodule", author=actor, committer=actor)
    state = tmp_path / "state"
    _, manifest, _ = attach_project(root, "ai-rad", "demo", state)
    approve_scope(manifest["project"]["id"], state)
    snapshot = snapshot_attached(manifest)
    submodule = next(item for item in snapshot["files"] if item["path"] == "src/vendor")
    assert submodule["kind"] == "submodule"
    assert submodule["gitlink_commit"] == pointer
    result = evaluate_attached_gate(manifest["project"]["id"], state, write=False)
    check = next(item for item in result["checks"] if item["name"] == "repository_link_submodule_semantics")
    assert result["decision"] == "DENY"
    assert "missing or uninitialized" in check["detail"]


def test_repeated_receipt_capture_has_stable_context_identity(tmp_path: Path) -> None:
    _, state, project = _prepared(tmp_path)
    control, _ = resolve_attached(project, state)
    _, first = _receipt_for(state, project)
    junit = control / "evidence/pytest.xml"
    second = capture_execution(project, first["command"], [("junit", junit)], state)
    assert second["receipt_sha256"] != first["receipt_sha256"]
    assert second["execution_inputs_sha256"] == first["execution_inputs_sha256"]
    assert second["started_at"] != first["started_at"]


def test_failed_execution_receipt_cannot_be_imported(tmp_path: Path) -> None:
    root = _repository(tmp_path)
    state = tmp_path / "state"
    control, manifest, _ = attach_project(root, "ai-rad", "demo", state)
    project = manifest["project"]["id"]
    _complete_markdown(control / "intent/INTENT.md", "Intent", INTENT_SECTIONS)
    _complete_markdown(control / "intent/VALUE_HYPOTHESIS.md", "Value", VALUE_SECTIONS)
    add_baseline_requirement(project, "The command MUST pass.", "reliability", "critical", "Run it.", state)
    verify_attached_requirement(project, "BR-001", state)
    approve_scope(project, state)
    freeze_attached_spec(project, state)
    junit = control / "evidence/failed.xml"
    text = "<testsuite tests='1' failures='1'/>"
    command = [
        "python", "-c",
        f"from pathlib import Path; Path({str(junit)!r}).write_text({text!r}); raise SystemExit(7)",
    ]
    receipt = capture_execution(project, command, [("junit", junit)], state)
    assert receipt["exit_code"] == 7
    with pytest.raises(ExecutionAttestationError, match="exited with 7"):
        import_attached_junit(project, junit, " ".join(command), state, Path(receipt["source"]))


# --- One thing wrong at a time -------------------------------------------------------------------------------------
# Each test starts from an allowed release, changes one thing, and requires exactly one check to deny.

@pytest.fixture
def allowed_project(shared_project: tuple[Path, str, Path], without_conda: None) -> Iterator[tuple[Path, str, Path]]:
    """The shared project, which the gate allows. Puts its control files back afterwards."""
    state, project, control = shared_project
    before = {path: path.read_bytes() for path in control.rglob("*") if path.is_file()}
    assert evaluate_attached_gate(project, state, write=False)["decision"] == "ALLOW"
    yield shared_project
    for path in control.rglob("*"):
        if path.is_file() and path not in before:
            path.unlink()
    for path, content in before.items():
        path.write_bytes(content)


def _denied_by(project: str, state: Path) -> dict[str, str]:
    result = evaluate_attached_gate(project, state, write=False)
    failed = {item["name"]: item["detail"] for item in result["checks"] if item["status"] != "PASS"}
    assert result["decision"] == ("DENY" if failed else "ALLOW")
    return failed


def _change_evidence(control: Path, record: str, **values: object) -> None:
    path = control / "evidence/EVIDENCE.json"
    evidence = json.loads(path.read_text(encoding="utf-8"))
    (evidence["test_results"] if record == "test" else evidence["acceptance_results"][-1]).update(values)
    path.write_text(json.dumps(evidence), encoding="utf-8")


def _change_yaml(path: Path, change: Callable[[dict], object]) -> None:
    document = yaml.safe_load(path.read_text(encoding="utf-8"))
    change(document)
    path.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")


@pytest.mark.parametrize(
    ("field", "value", "problem"),
    [
        ("approved_scope_sha256", "0" * 64, "different governed scope"),
        ("target_commit", "0" * 40, "target Git commit changed"),
        ("runtime", {}, "target runtime declaration changed"),
        ("repository_policy_sha256", "0" * 64, "repository policy changed"),
        ("source_snapshot", {}, "governed source changed"),
        ("evaluator", None, "evaluator identity does not match"),
        ("spec_freeze_sha256", "0" * 64, "different specification freeze"),
        ("source", None, "source path is missing"),
        ("source", "evidence/none.md", "evidence source is missing"),
        ("source_sha256", "0" * 64, "evidence source content changed"),
        ("source_bytes", 1, "evidence source content changed"),
        ("result", "FAIL", "has no passing evidence"),
    ],
    ids=[
        "scope", "commit", "runtime", "repository-policy", "source", "evaluator", "freeze",
        "no-file-named", "file-missing", "file-hash", "file-size", "rejected",
    ],
)
def test_acceptance_evidence_that_does_not_match_alone_denies(
    allowed_project: tuple[Path, str, Path], field: str, value: object, problem: str,
) -> None:
    state, project, control = allowed_project
    _change_evidence(control, "acceptance", **{field: value})
    failed = _denied_by(project, state)
    assert list(failed) == ["acceptance_evidence"]
    assert problem in failed["acceptance_evidence"]


def test_acceptance_evidence_outside_the_control_folder_alone_denies(
    allowed_project: tuple[Path, str, Path], tmp_path: Path,
) -> None:
    state, project, control = allowed_project
    outside = tmp_path / "outside.md"
    outside.write_text("The bounded behavior was observed.")
    _change_evidence(
        control, "acceptance", source=os.path.relpath(outside, control.resolve()),
        source_sha256=hashlib.sha256(outside.read_bytes()).hexdigest(), source_bytes=outside.stat().st_size,
    )
    failed = _denied_by(project, state)
    assert list(failed) == ["acceptance_evidence"]
    assert "escapes external control state" in failed["acceptance_evidence"]


@pytest.mark.parametrize(
    ("junit", "totals"),
    [
        ("<testsuite tests='2' failures='1' errors='0'/>", {"passed": 1, "failed": 1}),
        ("<testsuite tests='2' failures='0' errors='1'/>", {"passed": 1, "errors": 1}),
        ("<testsuite tests='2' failures='0' errors='0' skipped='2'/>", {"passed": 0, "skipped": 2}),
        ("<testsuite tests='2' failures='1' errors='0'/>", {}),
        ("not a JUnit file", {}),
    ],
    ids=["failure", "error", "every-test-skipped", "failure-hidden-by-the-totals", "unreadable"],
)
def test_test_results_that_are_not_a_pass_alone_deny(
    allowed_project: tuple[Path, str, Path], junit: str, totals: dict[str, int],
) -> None:
    state, project, control = allowed_project
    source = control / "evidence/other.xml"
    source.write_text(junit)
    _change_evidence(
        control, "test", source="evidence/other.xml", source_bytes=source.stat().st_size,
        source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(), **totals,
    )
    assert list(_denied_by(project, state)) == ["test_evidence"]


def test_test_totals_not_imported_from_junit_alone_deny(allowed_project: tuple[Path, str, Path]) -> None:
    state, project, control = allowed_project
    _change_evidence(control, "test", importer="manual")
    assert _denied_by(project, state) == {"test_evidence": "gate-eligible JUnit test evidence is missing"}


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (lambda manifest: manifest.pop("schema_version"), "manifest is missing required top-level fields"),
        (lambda manifest: manifest["git"].update(repository_required=False), "manifest Git policy is malformed"),
    ],
    ids=["field-missing", "repository-not-required"],
)
def test_an_incomplete_manifest_alone_denies(
    allowed_project: tuple[Path, str, Path], change: Callable[[dict], object], problem: str,
) -> None:
    state, project, control = allowed_project
    _change_yaml(control / "manifest.yaml", change)
    assert _denied_by(project, state) == {"manifest_validity": problem}


def _repeat_evidence(control: Path, project: str, state: Path, *records: str) -> None:
    """Freeze again and make these records agree with it. The receipt is not repeated, because its check is a stub."""
    freeze_attached_spec(project, state)
    for record in records:
        _change_evidence(control, record, **_evidence_bindings(control, resolve_attached(project, state)[1]))


@pytest.mark.parametrize(
    ("name", "change", "check", "problem"),
    [
        ("REQUIREMENTS", {"class": "other"}, "requirements_validity", "BR-001 has invalid class or severity"),
        ("REQUIREMENTS", {"severity": "Critical", "status": "active"}, "requirements_validity", "BR-001 has invalid class or severity"),
        ("REQUIREMENTS", {"status": "active"}, "unresolved_critical_requirements", "unresolved: BR-001"),
        ("ACCEPTANCE_CRITERIA", {"verification": ""}, "requirements_validity", "TEST-BR-001 has invalid verification or requirement links"),
        ("ACCEPTANCE_CRITERIA", {"requirement_ids": ["BR-001", "BR-404"]}, "requirements_validity", "TEST-BR-001 has invalid verification or requirement links"),
    ],
    ids=["unknown-class", "misspelt-severity-hides-unverified", "critical-not-verified", "no-verification", "unknown-requirement"],
)
def test_one_invalid_requirement_field_alone_denies(
    allowed_project: tuple[Path, str, Path], name: str, change: dict[str, object], check: str, problem: str,
) -> None:
    state, project, control = allowed_project
    key = "requirements" if name == "REQUIREMENTS" else "criteria"
    _change_yaml(control / f"requirements/{name}.yaml", lambda document: document[key][0].update(change))
    _repeat_evidence(control, project, state, "test", "acceptance")
    assert _denied_by(project, state) == {check: problem}


def test_a_damaged_freeze_alone_denies_even_if_the_evidence_names_it(allowed_project: tuple[Path, str, Path]) -> None:
    state, project, control = allowed_project
    (control / "freezes/SPEC_FREEZE.json").write_text("{")
    bindings = _evidence_bindings(control, resolve_attached(project, state)[1])
    for record in ("test", "acceptance"):
        _change_evidence(control, record, **bindings)
    failed = _denied_by(project, state)
    assert list(failed) == ["specification_freeze"]
    assert "specification freeze is unavailable" in failed["specification_freeze"]


def test_acceptance_from_before_airad_changed_alone_denies(
    allowed_project: tuple[Path, str, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    state, project, control = allowed_project
    package = tmp_path / "airad"
    shutil.copytree(Path(airad.attached.__file__).parent, package, ignore=shutil.ignore_patterns("__pycache__"))
    monkeypatch.setattr("airad.attached.__file__", str(package / "attached.py"))
    assert _denied_by(project, state) == {}  # An identical copy is the same evaluator.
    with (package / "spec.py").open("a", encoding="utf-8") as file:
        file.write("\n# changed\n")
    assert "evaluator_binding" in _denied_by(project, state)
    bind_evaluator(project, state)
    _repeat_evidence(control, project, state, "test")
    failed = _denied_by(project, state)
    assert list(failed) == ["acceptance_evidence"]
    assert "evaluator identity does not match" in failed["acceptance_evidence"]


@pytest.mark.parametrize(("statement", "verification"), [(" ", "Run the tests."), ("It MUST work.", " ")], ids=["statement", "verification"])
def test_a_requirement_needs_a_statement_and_a_verification(
    allowed_project: tuple[Path, str, Path], statement: str, verification: str,
) -> None:
    state, project, _ = allowed_project
    with pytest.raises(AttachedProjectError, match="must not be empty"):
        add_baseline_requirement(project, statement, "security", "critical", verification, state)
