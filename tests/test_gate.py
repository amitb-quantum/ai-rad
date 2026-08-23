import json
from pathlib import Path

from airad.evidence import import_junit_results, record_acceptance_result, record_test_results, verify_requirement
from airad.gate import bind_release_artifact, evaluate_gate, freeze_spec
from airad.project import MARKDOWN_REQUIREMENTS, initialize_project, project_status
from airad.spec import promote_discovery, record_discovery


def _complete_markdown(root: Path) -> None:
    for relative, sections in MARKDOWN_REQUIREMENTS.items():
        title = Path(relative).stem.replace("_", " ").title()
        text = [f"# {title}", ""]
        for section in sections:
            text.extend([f"## {section}", "Meaningful, reviewed project content.", ""])
        (root / relative).write_text("\n".join(text), encoding="utf-8")


def _project_with_requirement(tmp_path: Path, severity: str = "critical") -> Path:
    root = initialize_project(tmp_path / "demo", "demo")
    _complete_markdown(root)
    record_discovery(root, "The system MUST enforce the promoted behavior.", "behavior", severity)
    promote_discovery(root, "DISC-001", "Exercise the behavior and assert the expected result.")
    (root / "04_implementation/example.py").write_text("def behavior():\n    return True\n")
    (root / "05_tests/test_example.py").write_text("def test_behavior():\n    assert True\n")
    return root


def _add_passing_evidence(root: Path) -> None:
    freeze_spec(root)
    (root / "06_evidence/pytest.xml").write_text("<testsuite tests='5' failures='0'/>")
    (root / "06_evidence/TEST-BR-001.md").write_text("Observed expected behavior.")
    import_junit_results(root, "06_evidence/pytest.xml", "pytest")
    record_acceptance_result(root, "TEST-BR-001", "PASS", "06_evidence/TEST-BR-001.md", True)
    (root / "dist").mkdir()
    (root / "dist/demo.whl").write_bytes(b"deterministic release artifact\n")
    bind_release_artifact(root, "dist/demo.whl")


def test_gate_denies_new_project_and_writes_both_reports(tmp_path: Path) -> None:
    root = initialize_project(tmp_path / "demo", "demo")
    result = evaluate_gate(root)
    assert result["decision"] == "DENY"
    assert result["fail_closed"] is True
    assert (root / "07_release/GATE_RESULT.json").is_file()
    assert "Production Gate: DENY" in (root / "07_release/RELEASE_REPORT.md").read_text()


def test_complete_frozen_project_is_allowed(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path)
    verify_requirement(root, "BR-001")
    _add_passing_evidence(root)
    freeze = freeze_spec(root)
    assert len(freeze["artifacts"]) == 4
    assert all(len(item["sha256"]) == 64 for item in freeze["artifacts"])
    result = evaluate_gate(root)
    assert result["decision"] == "ALLOW", result
    binding = next(item for item in result["checks"] if item["name"] == "release_artifact_binding")
    assert binding["passed"] is True
    assert "dist/demo.whl SHA-256" in binding["detail"]
    _, status_decision = project_status(root)
    assert status_decision == "ALLOW"


def test_spec_drift_denies_and_invalidates_status_allow(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path)
    verify_requirement(root, "BR-001")
    _add_passing_evidence(root)
    freeze_spec(root)
    assert evaluate_gate(root)["decision"] == "ALLOW"
    product = root / "03_spec/PRODUCT_SPEC.md"
    product.write_text(product.read_text() + "\nChanged after freeze.\n")
    drifted = evaluate_gate(root)
    assert drifted["decision"] == "DENY"
    check = next(item for item in drifted["checks"] if item["name"] == "spec_drift")
    assert check["passed"] is False
    _, status_decision = project_status(root)
    assert status_decision == "DENY"


def test_evidence_change_invalidates_status_allow(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path)
    verify_requirement(root, "BR-001")
    _add_passing_evidence(root)
    freeze_spec(root)
    assert evaluate_gate(root)["decision"] == "ALLOW"
    (root / "06_evidence/TEST-BR-001.md").write_text("Changed after capture.")
    _, status_decision = project_status(root)
    assert status_decision == "DENY"


def test_unresolved_critical_requirement_denies(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path)
    _add_passing_evidence(root)
    freeze_spec(root)
    result = evaluate_gate(root)
    check = next(item for item in result["checks"] if item["name"] == "unresolved_critical_requirements")
    assert result["decision"] == "DENY"
    assert "BR-001" in check["detail"]


def test_failed_test_evidence_denies(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    (root / "06_evidence/pytest.xml").write_text("<testsuite tests='5' failures='1'/>")
    (root / "06_evidence/TEST-BR-001.md").write_text("Observed expected behavior.")
    freeze_spec(root)
    import_junit_results(root, "06_evidence/pytest.xml", "pytest")
    record_acceptance_result(root, "TEST-BR-001", "PASS", "06_evidence/TEST-BR-001.md")
    freeze_spec(root)
    result = evaluate_gate(root)
    assert result["decision"] == "DENY"
    assert next(item for item in result["checks"] if item["name"] == "test_results")["passed"] is False


def test_missing_evidence_source_denies(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    freeze_spec(root)
    (root / "06_evidence/pytest.xml").unlink()
    result = evaluate_gate(root)
    assert result["decision"] == "DENY"
    assert "not an existing file" in next(item for item in result["checks"] if item["name"] == "test_results")["detail"]


def test_malformed_structured_input_denies_without_exception(tmp_path: Path) -> None:
    root = initialize_project(tmp_path / "demo", "demo")
    (root / "03_spec/ACCEPTANCE_CRITERIA.yaml").write_text("criteria:\n  - malformed\n")
    result = evaluate_gate(root)
    assert result["decision"] == "DENY"
    assert next(item for item in result["checks"] if item["name"] == "schema_validity")["passed"] is False


def test_manual_totals_cannot_produce_allow(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    (root / "06_evidence/pytest.xml").write_text("<testsuite tests='5' failures='1'/>")
    (root / "06_evidence/TEST-BR-001.md").write_text("Observed expected behavior.")
    freeze_spec(root)
    record_test_results(root, 5, 0, 0, 0, "pytest", "06_evidence/pytest.xml")
    record_acceptance_result(root, "TEST-BR-001", "PASS", "06_evidence/TEST-BR-001.md")
    freeze_spec(root)
    result = evaluate_gate(root)
    assert result["decision"] == "DENY"
    assert "not derived by the JUnit importer" in next(
        item for item in result["checks"] if item["name"] == "test_results"
    )["detail"]


def test_governed_source_change_after_capture_denies(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    freeze_spec(root)
    assert evaluate_gate(root)["decision"] == "ALLOW"
    (root / "04_implementation/example.py").write_text("def behavior():\n    return False\n")
    result = evaluate_gate(root)
    assert result["decision"] == "DENY"
    assert next(item for item in result["checks"] if item["name"] == "evaluated_source_binding")["passed"] is False
    assert next(item for item in result["checks"] if item["name"] == "release_artifact_binding")["passed"] is False


def test_refreezing_changed_spec_does_not_reuse_old_evidence(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    assert evaluate_gate(root)["decision"] == "ALLOW"
    acceptance = root / "03_spec/ACCEPTANCE_CRITERIA.yaml"
    acceptance.write_text(acceptance.read_text().replace("Verify requirement", "New meaning for requirement"))
    freeze_spec(root)
    result = evaluate_gate(root)
    assert result["decision"] == "DENY"
    assert "different specification freeze" in next(
        item for item in result["checks"] if item["name"] == "test_results"
    )["detail"]
    assert next(item for item in result["checks"] if item["name"] == "release_artifact_binding")["passed"] is False


def test_identical_evidence_and_freeze_operations_are_idempotent(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    evidence_path = root / "06_evidence/EVIDENCE.json"
    before = evidence_path.read_bytes()
    record_acceptance_result(root, "TEST-BR-001", "PASS", "06_evidence/TEST-BR-001.md", True)
    assert evidence_path.read_bytes() == before
    first_freeze = freeze_spec(root)
    freeze_bytes = (root / "03_spec/SPEC_FREEZE.json").read_bytes()
    second_freeze = freeze_spec(root)
    assert second_freeze == first_freeze
    assert (root / "03_spec/SPEC_FREEZE.json").read_bytes() == freeze_bytes


def test_repeated_release_artifact_binding_is_idempotent(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    binding_path = root / "07_release/RELEASE_ARTIFACT_BINDING.json"
    first = bind_release_artifact(root, "dist/demo.whl")
    before = binding_path.read_bytes()
    second = bind_release_artifact(root, "dist/demo.whl")
    assert second == first
    assert binding_path.read_bytes() == before


def test_changed_release_artifact_denies(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    (root / "dist/demo.whl").write_bytes(b"changed release artifact\n")
    result = evaluate_gate(root, write=False)
    check = next(item for item in result["checks"] if item["name"] == "release_artifact_binding")
    assert result["decision"] == "DENY"
    assert check["passed"] is False
    assert "bytes changed" in check["detail"]


def test_deleted_release_artifact_denies(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    (root / "dist/demo.whl").unlink()
    result = evaluate_gate(root, write=False)
    check = next(item for item in result["checks"] if item["name"] == "release_artifact_binding")
    assert result["decision"] == "DENY"
    assert check["passed"] is False
    assert "not an existing file" in check["detail"]


def test_changed_evidence_state_after_release_binding_denies(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    evidence_path = root / "06_evidence/EVIDENCE.json"
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    evidence["acceptance_results"][0]["human_acceptance"] = False
    evidence_path.write_text(json.dumps(evidence, indent=2) + "\n", encoding="utf-8")
    result = evaluate_gate(root, write=False)
    check = next(item for item in result["checks"] if item["name"] == "release_artifact_binding")
    assert result["decision"] == "DENY"
    assert check["passed"] is False
    assert "decision-critical evidence differs" in check["detail"]


def test_malformed_release_artifact_binding_denies(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    (root / "07_release/RELEASE_ARTIFACT_BINDING.json").write_text("{\"schema_version\": \"1.0\"}\n")
    result = evaluate_gate(root, write=False)
    check = next(item for item in result["checks"] if item["name"] == "release_artifact_binding")
    assert result["decision"] == "DENY"
    assert check["passed"] is False
    assert "malformed" in check["detail"]


def test_repeated_gate_is_semantically_deterministic_and_explainable(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    freeze_spec(root)
    first = evaluate_gate(root, write=False)
    second = evaluate_gate(root, write=False)
    for result in (first, second):
        result.pop("evaluated_at")
    assert first == second
    assert first["decision"] == "ALLOW"
    assert all(check["passed"] and check["detail"] for check in first["checks"])


def test_deny_has_named_nonempty_blocking_reason(tmp_path: Path) -> None:
    root = initialize_project(tmp_path / "demo", "demo")
    result = evaluate_gate(root, write=False)
    blockers = [check for check in result["checks"] if not check["passed"]]
    assert result["decision"] == "DENY"
    assert blockers
    assert all(check["name"] and check["detail"] for check in blockers)


def test_status_is_pure_and_does_not_mutate_project(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    freeze_spec(root)
    before = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}
    first = project_status(root)
    second = project_status(root)
    after = {path.relative_to(root): path.read_bytes() for path in root.rglob("*") if path.is_file()}
    assert first == second
    assert after == before


def test_partial_canonical_state_denies_and_valid_restore_recovers(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    _add_passing_evidence(root)
    freeze_spec(root)
    requirements = root / "03_spec/REQUIREMENTS.yaml"
    valid = requirements.read_text()
    (root / "03_spec/.REQUIREMENTS.yaml.interrupted.tmp").write_text("requirements:")
    assert evaluate_gate(root, write=False)["decision"] == "ALLOW"
    requirements.write_text("schema_version: '1.0'\nrequirements:")
    assert evaluate_gate(root, write=False)["decision"] == "DENY"
    requirements.write_text(valid)
    assert evaluate_gate(root, write=False)["decision"] == "ALLOW"
