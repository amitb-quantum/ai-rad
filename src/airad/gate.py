"""Specification freezing and fail-closed production gate."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
import hashlib
import json
from pathlib import Path
from typing import Any, Callable

from git import InvalidGitRepositoryError, NoSuchPathError, Repo
from jsonschema import Draft202012Validator
import yaml

from .evidence import EvidenceError, bind_source, parse_junit, snapshot_sources
from .project import MARKDOWN_REQUIREMENTS, acceptance_state, markdown_state, resource_dir
from .storage import atomic_write_text


FREEZE_VERSION = "1.0"
GATE_VERSION = "1.2"
RELEASE_ARTIFACT_BINDING_VERSION = "1.0"
RELEASE_ARTIFACT_BINDING_PATH = "07_release/RELEASE_ARTIFACT_BINDING.json"
BASE_SPEC_PATHS = (
    "03_spec/PRODUCT_SPEC.md",
    "03_spec/SECURITY_SPEC.md",
    "03_spec/ACCEPTANCE_CRITERIA.yaml",
)
REQUIREMENTS_PATH = "03_spec/REQUIREMENTS.yaml"


class GateError(ValueError):
    """Raised when a freeze cannot be created or a gate result cannot be emitted."""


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


def _read_json(path: Path) -> Any | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):  # Includes invalid JSON and invalid UTF-8.
        return None


def _read_yaml(path: Path) -> Any | None:
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError, yaml.YAMLError):  # Includes invalid UTF-8 and impossible dates.
        return None


def freeze_spec(root: Path) -> dict[str, Any]:
    artifact_paths = list(BASE_SPEC_PATHS)
    if (root / REQUIREMENTS_PATH).is_file():
        artifact_paths.append(REQUIREMENTS_PATH)
    missing = [relative for relative in artifact_paths if not (root / relative).is_file()]
    if missing:
        raise GateError(f"cannot freeze; missing specification artifacts: {', '.join(missing)}")
    artifacts = [
        {"path": relative, "sha256": sha256_file(root / relative), "bytes": (root / relative).stat().st_size}
        for relative in artifact_paths
    ]
    git_commit = _git_commit(root)
    target = root / "03_spec/SPEC_FREEZE.json"
    existing = _read_json(target)
    if (
        isinstance(existing, dict)
        and not _validation_errors(existing, "spec-freeze.schema.json")
        and existing.get("algorithm") == "SHA-256"
        and existing.get("git_commit") == git_commit
        and existing.get("artifacts") == artifacts
    ):
        return existing
    value = {
        "schema_version": FREEZE_VERSION,
        "algorithm": "SHA-256",
        "frozen_at": _now(),
        "git_commit": git_commit,
        "artifacts": artifacts,
    }
    errors = _validation_errors(value, "spec-freeze.schema.json")
    if errors:
        raise GateError(errors[0])
    atomic_write_text(target, json.dumps(value, indent=2) + "\n")
    return value


def _sha256_value(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(character in "0123456789abcdef" for character in value)


def _release_artifact_binding_error(value: Any) -> str | None:
    if not isinstance(value, dict):
        return "record is not a JSON object"
    required = {
        "schema_version", "algorithm", "recorded_at", "artifact",
        "source_snapshot", "spec_freeze_sha256", "evidence_state_sha256",
    }
    if set(value) != required:
        return "record fields are incomplete or unexpected"
    if value.get("schema_version") != RELEASE_ARTIFACT_BINDING_VERSION:
        return "unsupported schema version"
    if value.get("algorithm") != "SHA-256":
        return "unsupported digest algorithm"
    if not isinstance(value.get("recorded_at"), str) or not value["recorded_at"].strip():
        return "recorded_at is missing"

    artifact = value.get("artifact")
    if not isinstance(artifact, dict) or set(artifact) != {"path", "sha256", "bytes"}:
        return "artifact identity is malformed"
    if not isinstance(artifact.get("path"), str) or not artifact["path"].strip():
        return "artifact path is missing"
    if not _sha256_value(artifact.get("sha256")):
        return "artifact SHA-256 is malformed"
    if isinstance(artifact.get("bytes"), bool) or not isinstance(artifact.get("bytes"), int) or artifact["bytes"] < 0:
        return "artifact byte size is malformed"

    snapshot = value.get("source_snapshot")
    if not isinstance(snapshot, dict) or set(snapshot) != {"algorithm", "sha256", "files"}:
        return "governed source snapshot is malformed"
    if snapshot.get("algorithm") != "SHA-256" or not _sha256_value(snapshot.get("sha256")):
        return "governed source snapshot digest is malformed"
    if not isinstance(snapshot.get("files"), list):
        return "governed source snapshot files are malformed"
    if not _sha256_value(value.get("spec_freeze_sha256")):
        return "specification-freeze SHA-256 is malformed"
    if not _sha256_value(value.get("evidence_state_sha256")):
        return "evidence-state SHA-256 is malformed"
    return None


def bind_release_artifact(root: Path, artifact: str) -> dict[str, Any]:
    """Bind a release artifact to the governed source, specification, and evidence state."""
    try:
        identity = bind_source(root, artifact)
    except EvidenceError as exc:
        raise GateError(str(exc).replace("evidence source", "release artifact")) from exc

    freeze_path = root / "03_spec/SPEC_FREEZE.json"
    evidence_path = root / "06_evidence/EVIDENCE.json"
    if not freeze_path.is_file():
        raise GateError("specification must be frozen before binding a release artifact")
    if not evidence_path.is_file():
        raise GateError("evidence state must exist before binding a release artifact")

    stable = {
        "schema_version": RELEASE_ARTIFACT_BINDING_VERSION,
        "algorithm": "SHA-256",
        "artifact": {
            "path": identity["source"],
            "sha256": identity["source_sha256"],
            "bytes": identity["source_bytes"],
        },
        "source_snapshot": snapshot_sources(root),
        "spec_freeze_sha256": sha256_file(freeze_path),
        "evidence_state_sha256": sha256_file(evidence_path),
    }
    target = root / RELEASE_ARTIFACT_BINDING_PATH
    existing = _read_json(target)
    if isinstance(existing, dict) and _release_artifact_binding_error(existing) is None:
        existing_stable = {key: existing[key] for key in stable}
        if existing_stable == stable:
            return existing

    value = {**stable, "recorded_at": _now()}
    error = _release_artifact_binding_error(value)
    if error:
        raise GateError(f"cannot bind release artifact: {error}")
    atomic_write_text(target, json.dumps(value, indent=2) + "\n")
    return value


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
    return GateCheck(
        "required_artifact_completeness",
        not failures,
        "; ".join(failures) if failures else "all required artifacts are complete",
    )


def _schema_check(acceptance: Any, requirements: Any, evidence: Any, freeze: Any) -> GateCheck:
    failures: list[str] = []
    for value, schema_name in (
        (acceptance, "acceptance.schema.json"),
        (requirements, "requirements.schema.json"),
        (evidence, "evidence.schema.json"),
        (freeze, "spec-freeze.schema.json"),
    ):
        failures.extend(f"{schema_name}: {error}" for error in _validation_errors(value, schema_name))
    return GateCheck(
        "schema_validity",
        not failures,
        "; ".join(failures) if failures else "all structured artifacts validate",
    )


def _acceptance_check(acceptance: Any, requirements: Any) -> GateCheck:
    if not isinstance(acceptance, dict) or not isinstance(requirements, dict):
        return GateCheck("acceptance_criteria_validity", False, "acceptance criteria or requirements are unreadable")
    criteria = acceptance.get("criteria", [])
    requirement_records = requirements.get("requirements", [])
    if not isinstance(criteria, list) or not all(isinstance(item, dict) for item in criteria):
        return GateCheck("acceptance_criteria_validity", False, "acceptance criteria are malformed")
    if not isinstance(requirement_records, list) or not all(isinstance(item, dict) for item in requirement_records):
        return GateCheck("acceptance_criteria_validity", False, "requirements are malformed")
    criterion_ids = [item.get("id") for item in criteria]
    requirement_ids = [item.get("id") for item in requirement_records]
    failures: list[str] = []
    if len(criterion_ids) != len(set(criterion_ids)):
        failures.append("duplicate acceptance criterion IDs")
    if len(requirement_ids) != len(set(requirement_ids)):
        failures.append("duplicate requirement IDs")
    known_requirements = set(requirement_ids)
    known_criteria = set(criterion_ids)
    listed = {item.get("id"): item.get("requirement_ids") or [] for item in criteria}
    for criterion in criteria:
        if not criterion.get("requirement_ids"):
            failures.append(f"{criterion.get('id')} lists no requirements")
            continue
        unknown = set(criterion["requirement_ids"]) - known_requirements
        if unknown:
            failures.append(f"{criterion.get('id')} links unknown requirements {sorted(unknown)}")
    for requirement in requirement_records:
        criterion_id = requirement.get("acceptance_test")
        if criterion_id not in known_criteria:
            failures.append(f"{requirement.get('id')} links unknown criterion {criterion_id}")
        elif requirement.get("id") not in listed[criterion_id]:
            failures.append(f"{requirement.get('id')} names {criterion_id}, which does not list it")
    return GateCheck(
        "acceptance_criteria_validity",
        not failures and bool(criteria),
        "; ".join(failures) if failures else ("all links are valid" if criteria else "no acceptance criteria"),
    )


def _binding_matches(root: Path, record: dict[str, Any]) -> tuple[bool, str]:
    try:
        current = bind_source(root, record.get("source", ""))
    except EvidenceError as exc:
        return False, str(exc)
    expected_hash = record.get("source_sha256")
    expected_bytes = record.get("source_bytes")
    if not expected_hash or expected_bytes is None:
        return False, "source has no recorded SHA-256 binding"
    if current["source_sha256"] != expected_hash or current["source_bytes"] != expected_bytes:
        return False, f"source content changed: {current['source']}"
    return True, f"source bound: {current['source']}"


def _freeze_binding_matches(root: Path, record: dict[str, Any]) -> tuple[bool, str]:
    freeze = root / "03_spec/SPEC_FREEZE.json"
    expected = record.get("spec_freeze_sha256")
    if not expected:
        return False, "evidence has no recorded specification-freeze binding"
    if not freeze.is_file():
        return False, "specification freeze is missing"
    if sha256_file(freeze) != expected:
        return False, "evidence was captured against a different specification freeze"
    return True, "specification freeze binding matches"


def _test_check(root: Path, evidence: Any) -> GateCheck:
    results = evidence.get("test_results") if isinstance(evidence, dict) else None
    if not isinstance(results, dict):
        return GateCheck("test_results", False, "test results are missing")
    if results.get("importer") != "junit":
        return GateCheck("test_results", False, "test results were not derived by the JUnit importer")
    bound, binding_detail = _binding_matches(root, results)
    if not bound:
        return GateCheck("test_results", False, binding_detail)
    freeze_bound, freeze_detail = _freeze_binding_matches(root, results)
    if not freeze_bound:
        return GateCheck("test_results", False, freeze_detail)
    try:
        source_path = (root.resolve() / results["source"]).resolve()
        imported = parse_junit(source_path)
    except (EvidenceError, KeyError) as exc:
        return GateCheck("test_results", False, str(exc))
    recorded = {key: results.get(key) for key in ("passed", "failed", "errors", "skipped")}
    if imported != recorded:
        return GateCheck("test_results", False, f"recorded totals differ from JUnit: recorded={recorded}, imported={imported}")
    ok = imported["passed"] > 0 and imported["failed"] == 0 and imported["errors"] == 0
    return GateCheck(
        "test_results",
        ok,
        f"importer=junit, passed={imported['passed']}, failed={imported['failed']}, errors={imported['errors']}, skipped={imported['skipped']}, {binding_detail}, {freeze_detail}",
    )


def _source_snapshot_check(root: Path, evidence: Any) -> GateCheck:
    results = evidence.get("test_results") if isinstance(evidence, dict) else None
    recorded = results.get("source_snapshot") if isinstance(results, dict) else None
    if not isinstance(recorded, dict) or not recorded.get("files"):
        return GateCheck("evaluated_source_binding", False, "evaluated source snapshot is missing or empty")
    current = snapshot_sources(root)
    if current != recorded:
        return GateCheck("evaluated_source_binding", False, "governed implementation or tests changed after test capture")
    return GateCheck(
        "evaluated_source_binding",
        True,
        f"SHA-256 snapshot matches {len(current['files'])} governed files",
    )


def _release_artifact_check(root: Path) -> GateCheck:
    target = root / RELEASE_ARTIFACT_BINDING_PATH
    if not target.is_file():
        return GateCheck("release_artifact_binding", False, "release artifact binding is missing")
    binding = _read_json(target)
    error = _release_artifact_binding_error(binding)
    if error:
        return GateCheck("release_artifact_binding", False, f"release artifact binding is malformed: {error}")

    artifact = binding["artifact"]
    try:
        current = bind_source(root, artifact["path"])
    except EvidenceError as exc:
        return GateCheck("release_artifact_binding", False, str(exc).replace("evidence source", "release artifact"))
    if current["source_sha256"] != artifact["sha256"] or current["source_bytes"] != artifact["bytes"]:
        return GateCheck("release_artifact_binding", False, f"release artifact bytes changed after binding: {artifact['path']}")
    if snapshot_sources(root) != binding["source_snapshot"]:
        return GateCheck("release_artifact_binding", False, "governed source changed after release artifact binding")

    freeze_path = root / "03_spec/SPEC_FREEZE.json"
    if not freeze_path.is_file():
        return GateCheck("release_artifact_binding", False, "specification freeze bound to release artifact is missing")
    if sha256_file(freeze_path) != binding["spec_freeze_sha256"]:
        return GateCheck("release_artifact_binding", False, "specification freeze differs from release artifact binding")

    evidence_path = root / "06_evidence/EVIDENCE.json"
    if not evidence_path.is_file():
        return GateCheck("release_artifact_binding", False, "evidence state bound to release artifact is missing")
    if sha256_file(evidence_path) != binding["evidence_state_sha256"]:
        return GateCheck("release_artifact_binding", False, "decision-critical evidence differs from release artifact binding")
    return GateCheck(
        "release_artifact_binding",
        True,
        f"bound artifact {artifact['path']} SHA-256 {artifact['sha256']}",
    )


def _critical_check(requirements: Any) -> GateCheck:
    records = requirements.get("requirements", []) if isinstance(requirements, dict) else []
    if not isinstance(records, list) or not all(isinstance(item, dict) for item in records):
        return GateCheck("unresolved_critical_requirements", False, "requirements are malformed")
    unresolved = [
        item.get("id", "unknown")
        for item in records
        if item.get("severity") == "critical" and item.get("status") != "verified"
    ]
    return GateCheck(
        "unresolved_critical_requirements",
        not unresolved,
        f"unresolved: {', '.join(unresolved)}" if unresolved else "no unresolved critical requirements",
    )


def _evidence_check(root: Path, acceptance: Any, evidence: Any) -> GateCheck:
    criteria = acceptance.get("criteria", []) if isinstance(acceptance, dict) else []
    results = evidence.get("acceptance_results", []) if isinstance(evidence, dict) else []
    if not isinstance(criteria, list) or not all(isinstance(item, dict) for item in criteria):
        return GateCheck("evidence_completeness", False, "acceptance criteria are malformed")
    if not isinstance(results, list) or not all(isinstance(item, dict) for item in results):
        return GateCheck("evidence_completeness", False, "acceptance evidence is malformed")
    latest = {item.get("criterion_id"): item for item in results}
    failures: list[str] = []
    for criterion in criteria:
        criterion_id = criterion.get("id")
        record = latest.get(criterion_id)
        if not isinstance(record, dict) or record.get("result") != "PASS":
            failures.append(f"{criterion_id} has no latest PASS result")
            continue
        bound, detail = _binding_matches(root, record)
        if not bound:
            failures.append(f"{criterion_id}: {detail}")
            continue
        freeze_bound, freeze_detail = _freeze_binding_matches(root, record)
        if not freeze_bound:
            failures.append(f"{criterion_id}: {freeze_detail}")
    return GateCheck(
        "evidence_completeness",
        bool(criteria) and not failures,
        "; ".join(failures) if failures else ("all criteria have content-bound passing evidence" if criteria else "no acceptance criteria to evidence"),
    )


def _drift_check(root: Path, freeze: Any) -> GateCheck:
    if not isinstance(freeze, dict) or not isinstance(freeze.get("artifacts"), list):
        return GateCheck("spec_drift", False, "valid spec freeze is missing")
    if not all(isinstance(item, dict) for item in freeze["artifacts"]):
        return GateCheck("spec_drift", False, "spec freeze artifacts are malformed")
    # A release needs all of these, so each must be frozen: a file that the freeze omits could change unnoticed.
    frozen = [item.get("path") for item in freeze["artifacts"]]
    drift = [f"{relative} is not in the freeze" for relative in (*BASE_SPEC_PATHS, REQUIREMENTS_PATH) if relative not in frozen]
    for artifact in freeze["artifacts"]:
        path = root / artifact.get("path", "")
        if not path.is_file():
            drift.append(f"{artifact.get('path')} missing")
        elif sha256_file(path) != artifact.get("sha256"):
            drift.append(f"{artifact.get('path')} changed")
    return GateCheck("spec_drift", not drift, "; ".join(drift) if drift else "no drift from frozen specification")


def _readable_sha256(path: Path) -> str | None:
    try:
        return sha256_file(path) if path.is_file() else None
    except OSError:
        return None


def _run_check(name: str, check: Callable[..., GateCheck], *arguments: Any) -> GateCheck:
    """Run one check. If it cannot be evaluated, it denies the release instead of stopping the gate."""
    try:
        return check(*arguments)
    except Exception as exc:
        return GateCheck(name, False, f"check could not be evaluated: {type(exc).__name__}: {exc}")


def evaluate_gate(root: Path, write: bool = True) -> dict[str, Any]:
    acceptance = _read_yaml(root / "03_spec/ACCEPTANCE_CRITERIA.yaml")
    requirements = _read_yaml(root / REQUIREMENTS_PATH)
    evidence = _read_json(root / "06_evidence/EVIDENCE.json")
    freeze = _read_json(root / "03_spec/SPEC_FREEZE.json")
    checks = [
        _run_check("required_artifact_completeness", _artifact_check, root, requirements),
        _run_check("schema_validity", _schema_check, acceptance, requirements, evidence, freeze),
        _run_check("acceptance_criteria_validity", _acceptance_check, acceptance, requirements),
        _run_check("test_results", _test_check, root, evidence),
        _run_check("evaluated_source_binding", _source_snapshot_check, root, evidence),
        _run_check("release_artifact_binding", _release_artifact_check, root),
        _run_check("unresolved_critical_requirements", _critical_check, requirements),
        _run_check("evidence_completeness", _evidence_check, root, acceptance, evidence),
        _run_check("spec_drift", _drift_check, root, freeze),
    ]
    decision = "ALLOW" if all(check.passed for check in checks) else "DENY"
    result = {
        "schema_version": GATE_VERSION,
        "evaluated_at": _now(),
        "decision": decision,
        "fail_closed": True,
        "git_commit": _git_commit(root),
        "spec_freeze_sha256": _readable_sha256(root / "03_spec/SPEC_FREEZE.json"),
        "checks": [asdict(check) for check in checks],
    }
    schema_errors = _validation_errors(result, "gate-result.schema.json")
    if schema_errors:
        raise GateError(schema_errors[0])
    if write:
        release = root / "07_release"
        release.mkdir(parents=True, exist_ok=True)
        atomic_write_text(release / "GATE_RESULT.json", json.dumps(result, indent=2) + "\n")
        lines = [
            "# AI-RAD Release Gate Report", "", f"- Evaluated: `{result['evaluated_at']}`",
            f"- Decision: **{decision}**", "- Policy: fail closed", "", "## Checks", "",
        ]
        for check in checks:
            lines.append(f"- **{'PASS' if check.passed else 'FAIL'} — {check.name}:** {check.detail}")
        lines.extend(["", f"## Production Gate: {decision}", ""])
        atomic_write_text(release / "RELEASE_REPORT.md", "\n".join(lines), errors="backslashreplace")
    return result
