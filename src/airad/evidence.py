"""Machine-readable test and acceptance evidence."""

from __future__ import annotations

from datetime import UTC, datetime
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator
import yaml

from .project import resource_dir
from .spec import SpecificationError


class EvidenceError(ValueError):
    """Raised when evidence cannot be recorded safely."""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def evidence_path(root: Path) -> Path:
    return root / "06_evidence/EVIDENCE.json"


def load_evidence(root: Path) -> dict[str, Any]:
    path = evidence_path(root)
    if not path.exists():
        return {"schema_version": "1.0", "acceptance_results": [], "test_results": None}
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
    validate_evidence(value)
    path = evidence_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def record_test_results(
    root: Path,
    passed: int,
    failed: int,
    errors: int,
    skipped: int,
    command: str,
    source: str,
) -> dict[str, Any]:
    if min(passed, failed, errors, skipped) < 0:
        raise EvidenceError("test counts must be non-negative")
    if not command.strip() or not source.strip():
        raise EvidenceError("test command and source must not be empty")
    value = load_evidence(root)
    result = {
        "passed": passed,
        "failed": failed,
        "errors": errors,
        "skipped": skipped,
        "command": command.strip(),
        "source": source.strip(),
        "recorded_at": _now(),
    }
    value["test_results"] = result
    _write(root, value)
    return result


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
    known = {item.get("id") for item in criteria}
    if criterion_id not in known:
        raise EvidenceError(f"unknown acceptance criterion: {criterion_id}")
    result = result.upper()
    if result not in {"PASS", "FAIL"}:
        raise EvidenceError("acceptance result must be PASS or FAIL")
    if not source.strip():
        raise EvidenceError("acceptance evidence source must not be empty")
    value = load_evidence(root)
    record = {
        "criterion_id": criterion_id,
        "result": result,
        "source": source.strip(),
        "human_acceptance": human_acceptance,
        "recorded_at": _now(),
    }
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
    requirement["status"] = "verified"
    from .spec import _write_yaml
    try:
        _write_yaml(path, document, "requirements.schema.json")
    except SpecificationError as exc:
        raise EvidenceError(str(exc)) from exc
    return requirement
