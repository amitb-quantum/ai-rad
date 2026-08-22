"""Project creation and deterministic status inspection."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from importlib.resources import files
from pathlib import Path
import re
import shutil
from typing import Iterable

import yaml
from jsonschema import Draft202012Validator

from .storage import atomic_write_text


MANIFEST_VERSION = "1.0"
PLACEHOLDERS = ("[TODO]", "TBD", "TODO")


@dataclass(frozen=True)
class StatusItem:
    name: str
    state: str
    detail: str


PROJECT_LAYOUT = {
    "00_intent/INTENT.md": "INTENT.md",
    "00_intent/VALUE_HYPOTHESIS.md": "VALUE_HYPOTHESIS.md",
    "02_discovery/DISCOVERY_LOG.md": "DISCOVERY_LOG.md",
    "03_spec/PRODUCT_SPEC.md": "PRODUCT_SPEC.md",
    "03_spec/SECURITY_SPEC.md": "SECURITY_SPEC.md",
    "03_spec/ACCEPTANCE_CRITERIA.yaml": "ACCEPTANCE_CRITERIA.yaml",
    "07_release/RELEASE_GATE.md": "RELEASE_GATE.md",
}

DIRECTORIES = (
    "01_prototype",
    "04_implementation",
    "05_tests",
    "06_evidence",
)

MARKDOWN_REQUIREMENTS = {
    "00_intent/INTENT.md": ("Problem", "Users", "Desired outcome", "Constraints", "Non-goals"),
    "00_intent/VALUE_HYPOTHESIS.md": (
        "Problem", "Target user or customer", "Current pain or cost", "Proposed advantage",
        "Measurable value", "Differentiation", "Value or monetization routes",
        "Strategic value", "Kill condition",
    ),
    "03_spec/PRODUCT_SPEC.md": ("Scope", "Functional requirements", "Quality attributes", "Out of scope"),
    "03_spec/SECURITY_SPEC.md": ("Assets", "Threats", "Authorization", "Data handling", "Residual risk"),
}


def resource_dir(kind: str):
    return files("airad").joinpath("resources", kind)


def initialize_project(destination: Path, project_name: str) -> Path:
    destination = destination.resolve()
    if destination.exists():
        if any(destination.iterdir()):
            raise FileExistsError(f"destination is not empty: {destination}")
    else:
        destination.mkdir(parents=True)

    for directory in DIRECTORIES:
        (destination / directory).mkdir(parents=True, exist_ok=True)
    templates = resource_dir("templates")
    for relative, template_name in PROJECT_LAYOUT.items():
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        with templates.joinpath(template_name).open("rb") as source, target.open("wb") as output:
            shutil.copyfileobj(source, output)

    manifest = {
        "schema_version": MANIFEST_VERSION,
        "project": project_name,
        "lifecycle": [
            "intent", "value_hypothesis", "prototype", "discovery", "specification",
            "acceptance_tests", "implementation", "evidence", "release_gate",
        ],
        "authoritative_artifacts": [
            "03_spec/PRODUCT_SPEC.md",
            "03_spec/SECURITY_SPEC.md",
            "03_spec/ACCEPTANCE_CRITERIA.yaml",
        ],
    }
    atomic_write_text(destination / "AIRAD_MANIFEST.yaml", yaml.safe_dump(manifest, sort_keys=False))
    return destination


def find_project(start: Path) -> Path:
    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / "AIRAD_MANIFEST.yaml").is_file():
            return candidate
    raise FileNotFoundError("AIRAD_MANIFEST.yaml not found in this directory or any parent")


def _section_bodies(text: str) -> dict[str, str]:
    matches = list(re.finditer(r"(?m)^#{1,6}\s+(.+?)\s*$", text))
    bodies: dict[str, str] = {}
    for index, match in enumerate(matches):
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        bodies[match.group(1).strip().casefold()] = text[match.end():end].strip()
    return bodies


def _meaningful(body: str) -> bool:
    if not body:
        return False
    upper = body.upper()
    return not any(marker.upper() in upper for marker in PLACEHOLDERS)


def markdown_state(path: Path, required_sections: Iterable[str]) -> tuple[str, str]:
    if not path.is_file():
        return "INCOMPLETE", "missing"
    bodies = _section_bodies(path.read_text(encoding="utf-8"))
    results = [_meaningful(bodies.get(section.casefold(), "")) for section in required_sections]
    completed = sum(results)
    if completed == len(results):
        return "PASS", f"{completed}/{len(results)} required sections complete"
    if completed:
        return "PARTIAL", f"{completed}/{len(results)} required sections complete"
    return "INCOMPLETE", f"0/{len(results)} required sections complete"


def _load_schema(name: str) -> dict:
    import json
    return json.loads(resource_dir("schemas").joinpath(name).read_text(encoding="utf-8"))


def acceptance_state(path: Path) -> tuple[str, str]:
    if not path.is_file():
        return "INCOMPLETE", "missing"
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
        errors = sorted(Draft202012Validator(_load_schema("acceptance.schema.json")).iter_errors(value), key=lambda e: list(e.path))
    except (OSError, yaml.YAMLError, ValueError) as exc:
        return "INCOMPLETE", f"unreadable or invalid: {exc}"
    if errors:
        return "INCOMPLETE", errors[0].message
    count = len(value["criteria"])
    if count == 0:
        return "INCOMPLETE", "no acceptance criteria"
    return "PASS", f"{count} schema-valid acceptance criteria"


def _has_files(path: Path, ignored: set[str] | None = None) -> bool:
    ignored = ignored or set()
    return path.is_dir() and any(p.is_file() and p.name not in ignored for p in path.rglob("*"))


def project_status(root: Path) -> tuple[list[StatusItem], str]:
    items: list[StatusItem] = []
    labels = {
        "00_intent/INTENT.md": "Intent",
        "00_intent/VALUE_HYPOTHESIS.md": "Value hypothesis",
        "03_spec/PRODUCT_SPEC.md": "Product spec",
        "03_spec/SECURITY_SPEC.md": "Security spec",
    }
    for relative, sections in MARKDOWN_REQUIREMENTS.items():
        state, detail = markdown_state(root / relative, sections)
        items.append(StatusItem(labels[relative], state, detail))

    prototype = _has_files(root / "01_prototype")
    items.insert(2, StatusItem("Prototype", "PRESENT" if prototype else "INCOMPLETE", "prototype material found" if prototype else "no prototype material"))

    discoveries = _has_files(root / "02_discovery", {"DISCOVERY_LOG.md"})
    items.insert(3, StatusItem("Discovery capture", "PRESENT" if discoveries else "INCOMPLETE", "structured discovery records found" if discoveries else "no structured discoveries"))

    state, detail = acceptance_state(root / "03_spec/ACCEPTANCE_CRITERIA.yaml")
    items.append(StatusItem("Acceptance criteria", state, detail))

    evidence = _has_files(root / "06_evidence")
    evidence_item = StatusItem("Evidence", "PARTIAL" if evidence else "INCOMPLETE", "evidence exists but is not complete" if evidence else "no evidence")
    decision = "DENY"
    try:
        # A fresh, non-writing evaluation prevents stale ALLOW status after evidence or source changes.
        from .gate import evaluate_gate
        gate = evaluate_gate(root, write=False)
        decision = gate["decision"]
        checks = {check["name"]: check["passed"] for check in gate["checks"]}
        if checks.get("evidence_completeness") and checks.get("test_results"):
            evidence_item = StatusItem("Evidence", "PASS", "test and acceptance evidence are complete")
    except Exception:
        # Status is an assurance surface: unexpected evaluator failures deny rather than allow.
        decision = "DENY"
    items.append(evidence_item)
    return items, decision


def status_as_dict(items: list[StatusItem], decision: str) -> dict:
    return {"artifacts": [asdict(item) for item in items], "production_gate": decision}
