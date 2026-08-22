from pathlib import Path

from airad.evidence import record_acceptance_result, record_test_results, verify_requirement
from airad.gate import evaluate_gate, freeze_spec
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
    return root


def _add_passing_evidence(root: Path) -> None:
    (root / "06_evidence/pytest.xml").write_text("<testsuite tests='5' failures='0'/>")
    (root / "06_evidence/TEST-BR-001.md").write_text("Observed expected behavior.")
    record_test_results(root, 5, 0, 0, 0, "pytest", "06_evidence/pytest.xml")
    record_acceptance_result(root, "TEST-BR-001", "PASS", "06_evidence/TEST-BR-001.md", True)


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
    (root / "06_evidence/TEST-BR-001.md").unlink()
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
    record_test_results(root, 4, 1, 0, 0, "pytest", "06_evidence/pytest.xml")
    record_acceptance_result(root, "TEST-BR-001", "PASS", "06_evidence/TEST-BR-001.md")
    freeze_spec(root)
    result = evaluate_gate(root)
    assert result["decision"] == "DENY"
    assert next(item for item in result["checks"] if item["name"] == "test_results")["passed"] is False


def test_missing_evidence_source_denies(tmp_path: Path) -> None:
    root = _project_with_requirement(tmp_path, severity="high")
    record_test_results(root, 5, 0, 0, 0, "pytest", "06_evidence/missing.xml")
    record_acceptance_result(root, "TEST-BR-001", "PASS", "06_evidence/missing.md")
    freeze_spec(root)
    result = evaluate_gate(root)
    assert result["decision"] == "DENY"
    assert "source_exists=False" in next(item for item in result["checks"] if item["name"] == "test_results")["detail"]


def test_malformed_structured_input_denies_without_exception(tmp_path: Path) -> None:
    root = initialize_project(tmp_path / "demo", "demo")
    (root / "03_spec/ACCEPTANCE_CRITERIA.yaml").write_text("criteria:\n  - malformed\n")
    result = evaluate_gate(root)
    assert result["decision"] == "DENY"
    assert next(item for item in result["checks"] if item["name"] == "schema_validity")["passed"] is False
