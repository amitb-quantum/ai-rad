import json
from pathlib import Path

from typer.testing import CliRunner

from airad.cli import app
from airad.project import MARKDOWN_REQUIREMENTS


runner = CliRunner()


def test_cli_init_and_json_status(tmp_path: Path) -> None:
    result = runner.invoke(app, ["init", "sample", "--parent", str(tmp_path)])
    assert result.exit_code == 0, result.output
    result = runner.invoke(app, ["status", "--path", str(tmp_path / "sample"), "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["production_gate"] == "DENY"


def test_cli_init_does_not_overwrite(tmp_path: Path) -> None:
    target = tmp_path / "sample"
    target.mkdir()
    (target / "important.txt").write_text("safe")
    result = runner.invoke(app, ["init", "sample", "--parent", str(tmp_path)])
    assert result.exit_code == 2
    assert (target / "important.txt").read_text() == "safe"


def test_cli_discover_and_promote(tmp_path: Path) -> None:
    assert runner.invoke(app, ["init", "sample", "--parent", str(tmp_path)]).exit_code == 0
    root = tmp_path / "sample"
    result = runner.invoke(app, [
        "discover", "Users must not approve their own requests", "--class", "authorization",
        "--severity", "critical", "--path", str(root),
    ])
    assert result.exit_code == 0, result.output
    assert "DISC-001" in result.output
    result = runner.invoke(app, [
        "promote", "DISC-001", "--verification", "Self-approval returns forbidden",
        "--path", str(root),
    ])
    assert result.exit_code == 0, result.output
    assert "DISC-001 -> BR-001 -> TEST-BR-001" in result.output


def test_cli_gate_denial_has_ci_exit_code_and_reports(tmp_path: Path) -> None:
    assert runner.invoke(app, ["init", "sample", "--parent", str(tmp_path)]).exit_code == 0
    root = tmp_path / "sample"
    result = runner.invoke(app, ["gate", "--path", str(root)])
    assert result.exit_code == 1
    assert "PRODUCTION GATE: DENY" in result.output
    assert (root / "07_release/GATE_RESULT.json").is_file()


def test_cli_complete_workflow_allows_release(tmp_path: Path) -> None:
    assert runner.invoke(app, ["init", "sample", "--parent", str(tmp_path)]).exit_code == 0
    root = tmp_path / "sample"
    for relative, sections in MARKDOWN_REQUIREMENTS.items():
        content = ["# Completed Artifact", ""]
        for section in sections:
            content.extend([f"## {section}", "Reviewed content.", ""])
        (root / relative).write_text("\n".join(content))
    commands = [
        ["discover", "The behavior MUST be enforced", "--class", "behavior", "--severity", "critical", "--path", str(root)],
        ["promote", "DISC-001", "--verification", "Assert the behavior", "--path", str(root)],
        ["verify-requirement", "BR-001", "--path", str(root)],
    ]
    for command in commands:
        result = runner.invoke(app, command)
        assert result.exit_code == 0, result.output
    (root / "04_implementation/example.py").write_text("VALUE = 1\n")
    (root / "05_tests/test_example.py").write_text("def test_value():\n    assert True\n")
    (root / "06_evidence/tests.xml").write_text("<testsuite tests='1' failures='0'/>")
    (root / "06_evidence/acceptance.md").write_text("Accepted.")
    (root / "dist").mkdir()
    (root / "dist/sample.whl").write_bytes(b"release artifact\n")
    commands = [
        ["freeze-spec", "--path", str(root)],
        ["import-junit", "06_evidence/tests.xml", "--command", "pytest", "--path", str(root)],
        ["record-evidence", "TEST-BR-001", "--result", "PASS", "--source", "06_evidence/acceptance.md", "--human-acceptance", "--path", str(root)],
        ["bind-release-artifact", "dist/sample.whl", "--path", str(root)],
        ["gate", "--path", str(root)],
    ]
    for command in commands:
        result = runner.invoke(app, command)
        assert result.exit_code == 0, result.output
        if command[0] == "bind-release-artifact":
            assert "Bound release artifact dist/sample.whl SHA-256" in result.output
    assert "PRODUCTION GATE: ALLOW" in result.output
