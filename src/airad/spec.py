"""Structured discovery and specification promotion."""

from __future__ import annotations

from datetime import UTC, datetime
import json
from pathlib import Path
import re
from typing import Any

from jsonschema import Draft202012Validator
import yaml

from .project import resource_dir


CLASSES = {
    "behavior", "authorization", "security", "data", "performance",
    "usability", "reliability", "operations", "value",
}
SEVERITIES = {"low", "medium", "high", "critical"}


class SpecificationError(ValueError):
    """Raised when a discovery or promotion would violate the specification model."""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _load_yaml(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return default
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise SpecificationError(f"invalid YAML in {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise SpecificationError(f"expected a YAML mapping in {path}")
    return value


def _schema(name: str) -> dict[str, Any]:
    return json.loads(resource_dir("schemas").joinpath(name).read_text(encoding="utf-8"))


def _validate(value: dict[str, Any], schema_name: str) -> None:
    errors = sorted(Draft202012Validator(_schema(schema_name)).iter_errors(value), key=lambda error: list(error.path))
    if errors:
        location = ".".join(str(part) for part in errors[0].path) or "document"
        raise SpecificationError(f"{schema_name} validation failed at {location}: {errors[0].message}")


def _write_yaml(path: Path, value: dict[str, Any], schema_name: str) -> None:
    _validate(value, schema_name)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.tmp")
    temporary.write_text(yaml.safe_dump(value, sort_keys=False, width=100), encoding="utf-8")
    temporary.replace(path)


def _next_id(records: list[dict[str, Any]], prefix: str) -> str:
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d{{3}})$")
    numbers = [int(match.group(1)) for record in records if (match := pattern.match(str(record.get("id", ""))))]
    return f"{prefix}-{max(numbers, default=0) + 1:03d}"


def record_discovery(
    root: Path,
    statement: str,
    discovery_class: str,
    severity: str,
    discovered_during: str = "prototype",
) -> dict[str, Any]:
    """Append a schema-valid discovery and return the durable record."""
    statement = " ".join(statement.split())
    if not statement:
        raise SpecificationError("discovery statement must not be empty")
    if discovery_class not in CLASSES:
        raise SpecificationError(f"class must be one of: {', '.join(sorted(CLASSES))}")
    if severity not in SEVERITIES:
        raise SpecificationError(f"severity must be one of: {', '.join(sorted(SEVERITIES))}")
    if not discovered_during.strip():
        raise SpecificationError("discovered-during must not be empty")

    path = root / "02_discovery/DISCOVERIES.yaml"
    document = _load_yaml(path, {"schema_version": "1.0", "discoveries": []})
    _validate(document, "discovery.schema.json")
    record = {
        "id": _next_id(document["discoveries"], "DISC"),
        "discovered_during": discovered_during.strip(),
        "statement": statement,
        "class": discovery_class,
        "severity": severity,
        "recorded_at": _now(),
        "status": "open",
        "promoted_to": None,
    }
    document["discoveries"].append(record)
    _write_yaml(path, document, "discovery.schema.json")
    return record


def promote_discovery(root: Path, discovery_id: str, verification: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Promote one discovery into a requirement and linked acceptance criterion."""
    verification = " ".join(verification.split())
    if not verification:
        raise SpecificationError("verification must not be empty")

    discovery_path = root / "02_discovery/DISCOVERIES.yaml"
    discoveries = _load_yaml(discovery_path, {"schema_version": "1.0", "discoveries": []})
    _validate(discoveries, "discovery.schema.json")
    discovery = next((item for item in discoveries["discoveries"] if item["id"] == discovery_id), None)
    if discovery is None:
        raise SpecificationError(f"unknown discovery: {discovery_id}")
    if discovery["promoted_to"] is not None:
        raise SpecificationError(f"{discovery_id} is already promoted to {discovery['promoted_to']}")

    requirement_path = root / "03_spec/REQUIREMENTS.yaml"
    requirements = _load_yaml(requirement_path, {"schema_version": "1.0", "requirements": []})
    _validate(requirements, "requirements.schema.json")
    requirement_id = _next_id(requirements["requirements"], "BR")
    acceptance_id = f"TEST-{requirement_id}"
    requirement = {
        "id": requirement_id,
        "discovered_during": discovery["discovered_during"],
        "statement": discovery["statement"],
        "class": discovery["class"],
        "severity": discovery["severity"],
        "acceptance_test": acceptance_id,
        "status": "active",
        "provenance": {
            "discovery_id": discovery_id,
            "source_artifact": "02_discovery/DISCOVERIES.yaml",
            "promoted_at": _now(),
        },
    }

    acceptance_path = root / "03_spec/ACCEPTANCE_CRITERIA.yaml"
    acceptance = _load_yaml(acceptance_path, {"schema_version": "1.0", "criteria": []})
    _validate(acceptance, "acceptance.schema.json")
    if any(item["id"] == acceptance_id for item in acceptance["criteria"]):
        raise SpecificationError(f"acceptance criterion already exists: {acceptance_id}")
    criterion = {
        "id": acceptance_id,
        "requirement_ids": [requirement_id],
        "statement": f"Verify requirement {requirement_id}: {discovery['statement']}",
        "verification": verification,
    }

    requirements["requirements"].append(requirement)
    acceptance["criteria"].append(criterion)
    discovery["status"] = "promoted"
    discovery["promoted_to"] = requirement_id

    # Validate the complete transaction before replacing any files.
    _validate(requirements, "requirements.schema.json")
    _validate(acceptance, "acceptance.schema.json")
    _validate(discoveries, "discovery.schema.json")
    _write_yaml(requirement_path, requirements, "requirements.schema.json")
    _write_yaml(acceptance_path, acceptance, "acceptance.schema.json")
    _write_yaml(discovery_path, discoveries, "discovery.schema.json")
    return requirement, criterion

