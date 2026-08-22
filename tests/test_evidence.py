from pathlib import Path

import pytest

from airad.evidence import EvidenceError, bind_source, parse_junit, snapshot_sources
from airad.storage import atomic_write_text


def test_junit_import_derives_case_results(tmp_path: Path) -> None:
    report = tmp_path / "junit.xml"
    report.write_text(
        """<testsuite tests="4" failures="1" errors="1" skipped="1">
        <testcase name="pass"/>
        <testcase name="fail"><failure/></testcase>
        <testcase name="error"><error/></testcase>
        <testcase name="skip"><skipped/></testcase>
        </testsuite>"""
    )
    assert parse_junit(report) == {"passed": 1, "failed": 1, "errors": 1, "skipped": 1}


def test_junit_import_rejects_inconsistent_aggregate(tmp_path: Path) -> None:
    report = tmp_path / "junit.xml"
    report.write_text("<testsuite tests='1' failures='2'/>")
    with pytest.raises(EvidenceError, match="internally inconsistent"):
        parse_junit(report)


def test_evidence_source_cannot_escape_project(tmp_path: Path) -> None:
    root = tmp_path / "project"
    root.mkdir()
    outside = tmp_path / "outside.txt"
    outside.write_text("not project evidence")
    with pytest.raises(EvidenceError, match="inside the project"):
        bind_source(root, "../outside.txt")


def test_source_snapshot_is_deterministic_and_content_sensitive(tmp_path: Path) -> None:
    (tmp_path / "04_implementation").mkdir()
    (tmp_path / "05_tests").mkdir()
    source = tmp_path / "04_implementation/app.py"
    source.write_text("VALUE = 1\n")
    (tmp_path / "05_tests/test_app.py").write_text("def test_value(): assert True\n")
    first = snapshot_sources(tmp_path)
    second = snapshot_sources(tmp_path)
    assert first == second
    assert len(first["files"]) == 2
    source.write_text("VALUE = 2\n")
    assert snapshot_sources(tmp_path)["sha256"] != first["sha256"]


def test_atomic_write_replaces_content_without_orphan_temp(tmp_path: Path) -> None:
    target = tmp_path / "state.json"
    target.write_text("old")
    atomic_write_text(target, "new")
    assert target.read_text() == "new"
    assert list(tmp_path.glob(".state.json.*.tmp")) == []
