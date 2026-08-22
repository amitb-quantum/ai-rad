"""Content-bound test, acceptance, and evaluated-source evidence."""

from __future__ import annotations

from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
from typing import Any
import xml.etree.ElementTree as ET

from jsonschema import Draft202012Validator
import yaml

from .project import resource_dir
from .spec import SpecificationError
from .storage import atomic_write_text


EVIDENCE_VERSION = "1.1"
SNAPSHOT_DIRECTORIES = ("04_implementation", "05_tests")
IGNORED_PARTS = {"__pycache__", ".pytest_cache"}


class EvidenceError(ValueError):
    """Raised when evidence cannot be recorded or verified safely."""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def evidence_path(root: Path) -> Path:
    return root / "06_evidence/EVIDENCE.json"


def _resolve_source(root: Path, source: str) -> tuple[Path, str]:
    if not source.strip() or Path(source).is_absolute():
        raise EvidenceError("evidence source must be a project-relative path")
    resolved_root = root.resolve()
    candidate = (resolved_root / source).resolve()
    try:
        relative = candidate.relative_to(resolved_root).as_posix()
    except ValueError as exc:
        raise EvidenceError("evidence source must remain inside the project") from exc
    if not candidate.is_file():
        raise EvidenceError(f"evidence source is not an existing file: {relative}")
    return candidate, relative


def bind_source(root: Path, source: str) -> dict[str, Any]:
    path, relative = _resolve_source(root, source)
    return {"source": relative, "source_sha256": _sha256(path), "source_bytes": path.stat().st_size}


def bind_spec_freeze(root: Path) -> str:
    freeze = root / "03_spec/SPEC_FREEZE.json"
    if not freeze.is_file():
        raise EvidenceError("specification must be frozen before recording evidence")
    return _sha256(freeze)


def snapshot_sources(root: Path) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    for directory in SNAPSHOT_DIRECTORIES:
        base = root / directory
        if not base.is_dir():
            continue
        for path in base.rglob("*"):
            relative = path.relative_to(root)
            if (
                not path.is_file()
                or any(part in IGNORED_PARTS for part in relative.parts)
                or path.suffix in {".pyc", ".pyo"}
            ):
                continue
            records.append({
                "path": relative.as_posix(),
                "sha256": _sha256(path),
                "bytes": path.stat().st_size,
            })
    records.sort(key=lambda item: item["path"])
    digest = hashlib.sha256()
    for record in records:
        digest.update(record["path"].encode("utf-8"))
        digest.update(b"\0")
        digest.update(bytes.fromhex(record["sha256"]))
        digest.update(b"\0")
    return {"algorithm": "SHA-256", "sha256": digest.hexdigest(), "files": records}


def _tag(element: ET.Element) -> str:
    return element.tag.rsplit("}", 1)[-1]


def _integer(value: str | None, field: str) -> int:
    try:
        parsed = int(value or "0")
    except ValueError as exc:
        raise EvidenceError(f"JUnit {field} must be an integer") from exc
    if parsed < 0:
        raise EvidenceError(f"JUnit {field} must be non-negative")
    return parsed


def parse_junit(path: Path) -> dict[str, int]:
    if path.stat().st_size > 10 * 1024 * 1024:
        raise EvidenceError("JUnit source exceeds the 10 MiB limit")
    try:
        root = ET.parse(path).getroot()
    except (ET.ParseError, OSError) as exc:
        raise EvidenceError(f"invalid JUnit XML: {exc}") from exc
    if _tag(root) not in {"testsuite", "testsuites"}:
        raise EvidenceError("JUnit root must be testsuite or testsuites")

    cases = [element for element in root.iter() if _tag(element) == "testcase"]
    if cases:
        failed = sum(any(_tag(child) == "failure" for child in case) for case in cases)
        errors = sum(any(_tag(child) == "error" for child in case) for case in cases)
        skipped = sum(any(_tag(child) == "skipped" for child in case) for case in cases)
        passed = len(cases) - failed - errors - skipped
    else:
        suites = [root] if _tag(root) == "testsuite" else [child for child in root if _tag(child) == "testsuite"]
        if not suites:
            raise EvidenceError("JUnit contains no test suites")
        total = sum(_integer(suite.get("tests"), "tests") for suite in suites)
        failed = sum(_integer(suite.get("failures"), "failures") for suite in suites)
        errors = sum(_integer(suite.get("errors"), "errors") for suite in suites)
        skipped = sum(_integer(suite.get("skipped"), "skipped") for suite in suites)
        passed = total - failed - errors - skipped
    if passed < 0:
        raise EvidenceError("JUnit totals are internally inconsistent")
    return {"passed": passed, "failed": failed, "errors": errors, "skipped": skipped}


def load_evidence(root: Path) -> dict[str, Any]:
    path = evidence_path(root)
    if not path.exists():
        return {"schema_version": EVIDENCE_VERSION, "acceptance_results": [], "test_results": None}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise EvidenceError(f"invalid evidence file: {exc}") from exc
    validate_evidence(value)
    return value


def validate_evidence(value: dict[str, Any]) -> None:
    schema = json.loads(resource_dir("schemas").joinpath("evidence.schema.json").read_text(encoding="utf-8"))
    errors = sorted(Draft202012Validator(schema).iter_errors(value), key=lambda error: list(error.path))
    if errors:
        location = ".".join(str(part) for part in errors[0].path) or "document"
        raise EvidenceError(f"evidence validation failed at {location}: {errors[0].message}")


def _write(root: Path, value: dict[str, Any]) -> None:
    value["schema_version"] = EVIDENCE_VERSION
    validate_evidence(value)
    atomic_write_text(evidence_path(root), json.dumps(value, indent=2) + "\n")


def _same_without_timestamp(left: dict[str, Any] | None, right: dict[str, Any]) -> bool:
    if left is None:
        return False
    return {key: value for key, value in left.items() if key != "recorded_at"} == {
        key: value for key, value in right.items() if key != "recorded_at"
    }


def _record_tests(
    root: Path,
    counts: dict[str, int],
    command: str,
    source: str,
    importer: str,
) -> dict[str, Any]:
    if min(counts.values()) < 0:
        raise EvidenceError("test counts must be non-negative")
    if not command.strip():
        raise EvidenceError("test command must not be empty")
    value = load_evidence(root)
    result = {
        **counts,
        "command": command.strip(),
        **bind_source(root, source),
        "importer": importer,
        "source_snapshot": snapshot_sources(root),
        "spec_freeze_sha256": bind_spec_freeze(root),
        "recorded_at": _now(),
    }
    if _same_without_timestamp(value.get("test_results"), result):
        return value["test_results"]
    value["test_results"] = result
    _write(root, value)
    return result


def record_test_results(
    root: Path,
    passed: int,
    failed: int,
    errors: int,
    skipped: int,
    command: str,
    source: str,
) -> dict[str, Any]:
    """Record manual totals for diagnostics; manual results are not gate-eligible."""
    return _record_tests(
        root,
        {"passed": passed, "failed": failed, "errors": errors, "skipped": skipped},
        command,
        source,
        "manual",
    )


def import_junit_results(root: Path, source: str, command: str) -> dict[str, Any]:
    path, _ = _resolve_source(root, source)
    return _record_tests(root, parse_junit(path), command, source, "junit")


def record_acceptance_result(
    root: Path,
    criterion_id: str,
    result: str,
    source: str,
    human_acceptance: bool = False,
) -> dict[str, Any]:
    acceptance_path = root / "03_spec/ACCEPTANCE_CRITERIA.yaml"
    try:
        acceptance = yaml.safe_load(acceptance_path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise EvidenceError(f"cannot read acceptance criteria: {exc}") from exc
    criteria = acceptance.get("criteria", []) if isinstance(acceptance, dict) else []
    if not isinstance(criteria, list) or not all(isinstance(item, dict) for item in criteria):
        raise EvidenceError("acceptance criteria are malformed")
    if criterion_id not in {item.get("id") for item in criteria}:
        raise EvidenceError(f"unknown acceptance criterion: {criterion_id}")
    result = result.upper()
    if result not in {"PASS", "FAIL"}:
        raise EvidenceError("acceptance result must be PASS or FAIL")
    value = load_evidence(root)
    record = {
        "criterion_id": criterion_id,
        "result": result,
        **bind_source(root, source),
        "spec_freeze_sha256": bind_spec_freeze(root),
        "human_acceptance": human_acceptance,
        "recorded_at": _now(),
    }
    previous = next(
        (item for item in reversed(value["acceptance_results"]) if item.get("criterion_id") == criterion_id),
        None,
    )
    if _same_without_timestamp(previous, record):
        return previous
    value["acceptance_results"].append(record)
    _write(root, value)
    return record


def verify_requirement(root: Path, requirement_id: str) -> dict[str, Any]:
    path = root / "03_spec/REQUIREMENTS.yaml"
    try:
        document = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise EvidenceError(f"cannot read requirements: {exc}") from exc
    records = document.get("requirements", []) if isinstance(document, dict) else []
    if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
        raise EvidenceError("requirements are malformed")
    requirement = next((item for item in records if item.get("id") == requirement_id), None)
    if requirement is None:
        raise EvidenceError(f"unknown requirement: {requirement_id}")
    if requirement["status"] == "verified":
        return requirement
    requirement["status"] = "verified"
    from .spec import _write_yaml
    try:
        _write_yaml(path, document, "requirements.schema.json")
    except SpecificationError as exc:
        raise EvidenceError(str(exc)) from exc
    return requirement
