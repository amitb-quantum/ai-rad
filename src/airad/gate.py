"""Specification freezing and fail-closed production gate."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
from typing import Any

from git import InvalidGitRepositoryError, NoSuchPathError, Repo
from jsonschema import Draft202012Validator
import yaml

from .project import MARKDOWN_REQUIREMENTS, acceptance_state, markdown_state, resource_dir


FREEZE_VERSION = "1.0"
GATE_VERSION = "1.0"
BASE_SPEC_PATHS = (
    "03_spec/PRODUCT_SPEC.md",
    "03_spec/SECURITY_SPEC.md",
    "03_spec/ACCEPTANCE_CRITERIA.yaml",
)


class GateError(ValueError):
    """Raised when a freeze cannot be created or a gate input is malformed."""


@dataclass(frozen=True)
class GateCheck:
    name: str
    passed: bool
    detail: str


def _now() -> str:
    return datetime.now(UTC).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _schema(name: str) -> dict[str, Any]:
    return json.loads(resource_dir("schemas").joinpath(name).read_text(encoding="utf-8"))


def _validation_errors(value: Any, schema_name: str) -> list[str]:
    errors = sorted(Draft202012Validator(_schema(schema_name)).iter_errors(value), key=lambda error: list(error.path))
    return [f"{'.'.join(str(part) for part in error.path) or 'document'}: {error.message}" for error in errors]


def _git_commit(root: Path) -> str | None:
    try:
        repo = Repo(root, search_parent_directories=True)
        return repo.head.commit.hexsha if repo.head.is_valid() else None
    except (InvalidGitRepositoryError, NoSuchPathError, ValueError):
        return None


def freeze_spec(root: Path) -> dict[str, Any]:
    artifact_paths = list(BASE_SPEC_PATHS)
    requirements = root / "03_spec/REQUIREMENTS.yaml"
    if requirements.is_file():
        artifact_paths.append("03_spec/REQUIREMENTS.yaml")
    missing = [relative for relative in artifact_paths if not (root / relative).is_file()]
    if missing:
        raise GateError(f"cannot freeze; missing specification artifacts: {', '.join(missing)}")

    artifacts = []
    for relative in artifact_paths:
        path = root / relative
        artifacts.append({"path": relative, "sha256": sha256_file(path), "bytes": path.stat().st_size})
    value = {
        "schema_version": FREEZE_VERSION,
        "algorithm": "SHA-256",
        "frozen_at": _now(),
        "git_commit": _git_commit(root),
        "artifacts": artifacts,
    }
    errors = _validation_errors(value, "spec-freeze.schema.json")
    if errors:
        raise GateError(errors[0])
    target = root / "03_spec/SPEC_FREEZE.json"
    temporary = target.with_name(f".{target.name}.tmp")
    temporary.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    temporary.replace(target)
    return value


def _read_json(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _read_yaml(path: Path) -> Any | None:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return None


def _artifact_check(root: Path, requirements: Any) -> GateCheck:
    failures: list[str] = []
    for relative in (
        "00_intent/INTENT.md", "00_intent/VALUE_HYPOTHESIS.md",
        "03_spec/PRODUCT_SPEC.md", "03_spec/SECURITY_SPEC.md",
    ):
        state, detail = markdown_state(root / relative, MARKDOWN_REQUIREMENTS[relative])
        if state != "PASS":
            failures.append(f"{relative}={state} ({detail})")
    state, detail = acceptance_state(root / "03_spec/ACCEPTANCE_CRITERIA.yaml")
    if state != "PASS":
        failures.append(f"acceptance={state} ({detail})")
    if not isinstance(requirements, dict) or not requirements.get("requirements"):
        failures.append("requirements are missing or empty")
    return GateCheck("required_artifact_completeness", not failures, "; ".join(failures) if failures else "all required artifacts are complete")


def _schema_check(acceptance: Any, requirements: Any, evidence: Any, freeze: Any) -> GateCheck:
    failures: list[str] = []
    for value, schema_name in (
        (acceptance, "acceptance.schema.json"),
        (requirements, "requirements.schema.json"),
        (evidence, "evidence.schema.json"),
        (freeze, "spec-freeze.schema.json"),
    ):
        failures.extend(f"{schema_name}: {error}" for error in _validation_errors(value, schema_name))
    return GateCheck("schema_validity", not failures, "; ".join(failures) if failures else "all structured artifacts validate")


def _acceptance_check(acceptance: Any, requirements: Any) -> GateCheck:
    if not isinstance(acceptance, dict) or not isinstance(requirements, dict):
        return GateCheck("acceptance_criteria_validity", False, "acceptance criteria or requirements are unreadable")
    criteria = acceptance.get("criteria", [])
    requirement_records = requirements.get("requirements", [])
    if not isinstance(criteria, list) or not all(isinstance(item, dict) for item in criteria):
        return GateCheck("acceptance_criteria_validity", False, "acceptance criteria are malformed")
    if not isinstance(requirement_records, list) or not all(isinstance(item, dict) for item in requirement_records):
        return GateCheck("acceptance_criteria_validity", False, "requirements are malformed")
    criterion_ids = [item.get("id") for item in criteria if isinstance(item, dict)]
    requirement_ids = [item.get("id") for item in requirement_records if isinstance(item, dict)]
    failures: list[str] = []
    if len(criterion_ids) != len(set(criterion_ids)):
        failures.append("duplicate acceptance criterion IDs")
    if len(requirement_ids) != len(set(requirement_ids)):
        failures.append("duplicate requirement IDs")
    known_requirements = set(requirement_ids)
    known_criteria = set(criterion_ids)
    for criterion in criteria:
        unknown = set(criterion.get("requirement_ids", [])) - known_requirements
        if unknown:
            failures.append(f"{criterion.get('id')} links unknown requirements {sorted(unknown)}")
    for requirement in requirement_records:
        criterion_id = requirement.get("acceptance_test")
        if criterion_id not in known_criteria:
            failures.append(f"{requirement.get('id')} links unknown criterion {criterion_id}")
    return GateCheck("acceptance_criteria_validity", not failures and bool(criteria), "; ".join(failures) if failures else ("all links are valid" if criteria else "no acceptance criteria"))


def _source_exists(root: Path, source: Any) -> bool:
    if not isinstance(source, str) or not source.strip():
        return False
    candidate = (root / source).resolve()
    try:
        candidate.relative_to(root.resolve())
    except ValueError:
        return False
    return candidate.is_file()


def _test_check(root: Path, evidence: Any) -> GateCheck:
    results = evidence.get("test_results") if isinstance(evidence, dict) else None
    if not isinstance(results, dict):
        return GateCheck("test_results", False, "test results are missing")
    passed = results.get("passed", 0)
    failed = results.get("failed", 0)
    errors = results.get("errors", 0)
    source = results.get("source")
    source_ok = _source_exists(root, source)
    ok = isinstance(passed, int) and passed > 0 and failed == 0 and errors == 0 and source_ok
    return GateCheck("test_results", ok, f"passed={passed}, failed={failed}, errors={errors}, source={source or 'unknown'}, source_exists={source_ok}")


def _critical_check(requirements: Any) -> GateCheck:
    records = requirements.get("requirements", []) if isinstance(requirements, dict) else []
    if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
        return GateCheck("unresolved_critical_requirements", False, "requirements are malformed")
    unresolved = [item.get("id", "unknown") for item in records if item.get("severity") == "critical" and item.get("status") != "verified"]
    return GateCheck("unresolved_critical_requirements", not unresolved, f"unresolved: {', '.join(unresolved)}" if unresolved else "no unresolved critical requirements")


def _evidence_check(root: Path, acceptance: Any, evidence: Any) -> GateCheck:
    criteria = acceptance.get("criteria", []) if isinstance(acceptance, dict) else []
    results = evidence.get("acceptance_results", []) if isinstance(evidence, dict) else []
    if not isinstance(criteria, list) or not all(isinstance(item, dict) for item in criteria):
        return GateCheck("evidence_completeness", False, "acceptance criteria are malformed")
    if not isinstance(results, list) or not all(isinstance(item, dict) for item in results):
        return GateCheck("evidence_completeness", False, "acceptance evidence is malformed")
    latest = {item.get("criterion_id"): item for item in results if isinstance(item, dict)}
    missing = [
        item.get("id") for item in criteria
        if latest.get(item.get("id"), {}).get("result") != "PASS"
        or not _source_exists(root, latest.get(item.get("id"), {}).get("source"))
    ]
    ok = bool(criteria) and not missing
    return GateCheck("evidence_completeness", ok, f"missing passing evidence: {', '.join(str(item) for item in missing)}" if missing else ("all criteria have passing evidence" if criteria else "no acceptance criteria to evidence"))


def _drift_check(root: Path, freeze: Any) -> GateCheck:
    if not isinstance(freeze, dict) or not isinstance(freeze.get("artifacts"), list):
        return GateCheck("spec_drift", False, "valid spec freeze is missing")
    if not all(isinstance(item, dict) for item in freeze["artifacts"]):
        return GateCheck("spec_drift", False, "spec freeze artifacts are malformed")
    drift: list[str] = []
    for artifact in freeze["artifacts"]:
        path = root / artifact.get("path", "")
        if not path.is_file():
            drift.append(f"{artifact.get('path')} missing")
        elif sha256_file(path) != artifact.get("sha256"):
            drift.append(f"{artifact.get('path')} changed")
    return GateCheck("spec_drift", not drift, "; ".join(drift) if drift else "no drift from frozen specification")


def evaluate_gate(root: Path, write: bool = True) -> dict[str, Any]:
    acceptance = _read_yaml(root / "03_spec/ACCEPTANCE_CRITERIA.yaml")
    requirements = _read_yaml(root / "03_spec/REQUIREMENTS.yaml")
    evidence = _read_json(root / "06_evidence/EVIDENCE.json")
    freeze = _read_json(root / "03_spec/SPEC_FREEZE.json")

    checks = [
        _artifact_check(root, requirements),
        _schema_check(acceptance, requirements, evidence, freeze),
        _acceptance_check(acceptance, requirements),
        _test_check(root, evidence),
        _critical_check(requirements),
        _evidence_check(root, acceptance, evidence),
        _drift_check(root, freeze),
    ]
    decision = "ALLOW" if all(check.passed for check in checks) else "DENY"
    result = {
        "schema_version": GATE_VERSION,
        "evaluated_at": _now(),
        "decision": decision,
        "fail_closed": True,
        "git_commit": _git_commit(root),
        "spec_freeze_sha256": sha256_file(root / "03_spec/SPEC_FREEZE.json") if (root / "03_spec/SPEC_FREEZE.json").is_file() else None,
        "checks": [asdict(check) for check in checks],
    }
    schema_errors = _validation_errors(result, "gate-result.schema.json")
    if schema_errors:
        raise GateError(schema_errors[0])
    if write:
        release = root / "07_release"
        release.mkdir(parents=True, exist_ok=True)
        (release / "GATE_RESULT.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        lines = [
            "# AI-RAD Release Gate Report", "", f"- Evaluated: `{result['evaluated_at']}`",
            f"- Decision: **{decision}**", "- Policy: fail closed", "", "## Checks", "",
        ]
        for check in checks:
            lines.append(f"- **{'PASS' if check.passed else 'FAIL'} — {check.name}:** {check.detail}")
        lines.extend(["", f"## Production Gate: {decision}", ""])
        (release / "RELEASE_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
    return result
