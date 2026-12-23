"""External control state and fail-closed gates for attached repositories."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import UTC, datetime
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any, Callable
from urllib.parse import urlsplit, urlunsplit

from git import InvalidGitRepositoryError, Repo
import yaml

from . import __version__
from .evidence import parse_junit
from .project import markdown_state
from .spec import CLASSES, SEVERITIES
from .storage import atomic_write_text


ATTACHED_SCHEMA_VERSION = "1.0"
ATTACHED_POLICY_VERSION = "M5.1"
IDENTITY_COMPATIBILITY_FIELDS = (
    "airad_version", "package_sha256", "schema_version", "policy_version",
)
INTENT_SECTIONS = ("Problem", "Users", "Desired outcome", "Constraints", "Non-goals")
VALUE_SECTIONS = (
    "Problem", "Target user or customer", "Current pain or cost", "Proposed advantage",
    "Measurable value", "Differentiation", "Value or monetization routes",
    "Strategic value", "Kill condition",
)
DEFAULT_EXCLUSIONS = (
    ".git/**", ".pytest_cache/**", "**/__pycache__/**", "**/*.py[cod]",
    "src/*.egg-info/**", "build/**", "dist/**", ".venv/**", "**/*:Zone.Identifier",
)
KNOWN_FILES = (
    ".github/workflows/ci.yml", ".gitignore", "README.md", "pyproject.toml",
    "requirements.txt", "setup.py", "scripts/run_demo.py",
)
KNOWN_DIRECTORIES = ("src", "tests", "benchmarks", "configs")


class AttachedProjectError(ValueError):
    """Raised when attached control state cannot be changed safely."""


@dataclass(frozen=True)
class AttachedCheck:
    name: str
    status: str
    detail: str


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _json_hash(value: Any) -> str:
    data = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def attached_state_home(override: Path | None = None) -> Path:
    if override is not None:
        return override.expanduser().resolve()
    configured = os.environ.get("AIRAD_STATE_HOME")
    if configured:
        return Path(configured).expanduser().resolve()
    return Path.home() / ".local/state/airad"


def _attached_root(state_home: Path | None = None) -> Path:
    return attached_state_home(state_home) / "attached"


def _normalize_remote(remote: str) -> str:
    value = remote.strip()
    match = re.fullmatch(r"git@([^:]+):(.+)", value)
    if match:
        value = f"https://{match.group(1)}/{match.group(2)}"
    parsed = urlsplit(value)
    if parsed.scheme and parsed.netloc:
        path = parsed.path.rstrip("/")
        if path.endswith(".git"):
            path = path[:-4]
        value = urlunsplit((parsed.scheme.lower(), parsed.netloc.lower(), path, "", ""))
    else:
        value = value.rstrip("/")
        if value.endswith(".git"):
            value = value[:-4]
    return value


def _repo(root: Path) -> Repo:
    try:
        repo = Repo(root)
    except (InvalidGitRepositoryError, ValueError) as exc:
        raise AttachedProjectError(f"target is not a Git repository: {root}") from exc
    if Path(repo.working_tree_dir or "").resolve() != root.resolve():
        raise AttachedProjectError("attach path must be the Git working-tree root")
    return repo


def _remote(repo: Repo) -> str | None:
    try:
        return _normalize_remote(repo.remotes.origin.url)
    except (AttributeError, IndexError, ValueError):
        return None


def _slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.casefold()).strip("-")
    return slug or "project"


def project_identity(root: Path, name: str) -> tuple[str, dict[str, str]]:
    root = root.expanduser().resolve()
    repo = _repo(root)
    remote = _remote(repo)
    seed_type = "git-origin" if remote else "resolved-path"
    seed = remote or root.as_posix()
    digest = hashlib.sha256(f"{seed_type}:{seed}".encode("utf-8")).hexdigest()
    identity_name = remote.rsplit("/", 1)[-1] if remote else name
    return f"{_slug(identity_name)}-{digest[:12]}", {
        "strategy": seed_type,
        "normalized_seed": seed,
        "sha256": digest,
    }


def _airad_git_sha() -> str | None:
    try:
        package = Path(__file__).resolve()
        repo = Repo(package, search_parent_directories=True)
        return repo.head.commit.hexsha if repo.head.is_valid() else None
    except (InvalidGitRepositoryError, ValueError):
        return None


def evaluator_identity() -> dict[str, Any]:
    package = Path(__file__).resolve().parent
    records: list[tuple[str, str]] = []
    for path in package.rglob("*"):
        relative = path.relative_to(package)
        if (
            path.is_file()
            and "__pycache__" not in relative.parts
            and path.suffix not in {".pyc", ".pyo"}
        ):
            records.append((relative.as_posix(), _sha256(path)))
    records.sort()
    digest = hashlib.sha256()
    for relative, file_hash in records:
        digest.update(relative.encode("utf-8"))
        digest.update(b"\0")
        digest.update(bytes.fromhex(file_hash))
        digest.update(b"\0")
    return {
        "airad_version": __version__,
        "package_sha256": digest.hexdigest(),
        "git_sha": _airad_git_sha(),
        "schema_version": ATTACHED_SCHEMA_VERSION,
        "policy_version": ATTACHED_POLICY_VERSION,
    }


def _identity_matches(left: Any, right: Any) -> bool:
    return isinstance(left, dict) and isinstance(right, dict) and all(
        left.get(field) == right.get(field) for field in IDENTITY_COMPATIBILITY_FIELDS
    )


def _mapping(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _load_yaml(path: Path) -> dict[str, Any]:
    try:
        value = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError, yaml.YAMLError) as exc:  # Includes invalid UTF-8 and impossible dates.
        raise AttachedProjectError(f"cannot read {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise AttachedProjectError(f"expected a YAML mapping in {path}")
    return value


def _load_json(path: Path, default: Any = None) -> Any:
    if not path.exists() and default is not None:
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:  # Includes invalid JSON and invalid UTF-8.
        raise AttachedProjectError(f"cannot read {path}: {exc}") from exc


def _write_yaml(path: Path, value: dict[str, Any]) -> None:
    atomic_write_text(path, yaml.safe_dump(value, sort_keys=False, width=100))


def _proposal(root: Path) -> tuple[list[str], list[str]]:
    governed = [f"{name}/**" for name in KNOWN_DIRECTORIES if (root / name).is_dir()]
    governed.extend(name for name in KNOWN_FILES if (root / name).is_file())
    return governed, list(DEFAULT_EXCLUSIONS)


def _manifest_valid(manifest: Any) -> tuple[bool, str]:
    required = {
        "schema_version", "project", "runtime", "source", "git", "identity", "evaluator",
    }
    if not isinstance(manifest, dict) or not required <= set(manifest):
        return False, "manifest is missing required top-level fields"
    project = manifest.get("project")
    runtime = manifest.get("runtime")
    source = manifest.get("source")
    git = manifest.get("git")
    if not isinstance(project, dict) or not _text(project.get("name")) or not _text(project.get("root")):
        return False, "manifest project is malformed"
    if not isinstance(runtime, dict) or runtime.get("type") != "conda" or not runtime.get("environment"):
        return False, "manifest runtime must name a conda environment"
    if not isinstance(source, dict) or not all(isinstance(source.get(key), list) for key in ("governed_paths", "excluded_paths")):
        return False, "manifest source scope is malformed"
    if not isinstance(git, dict) or git.get("repository_required") is not True:
        return False, "manifest Git policy is malformed"
    return True, "manifest has all required fields"


def attach_project(
    root: Path,
    conda_env: str,
    name: str | None = None,
    state_home: Path | None = None,
    relocate: bool = False,
) -> tuple[Path, dict[str, Any], bool]:
    root = root.expanduser().resolve()
    if not root.is_dir():
        raise AttachedProjectError(f"target directory does not exist: {root}")
    if not conda_env.strip():
        raise AttachedProjectError("conda environment must not be empty")
    name = (name or root.name).strip()
    project_id, identity = project_identity(root, name)
    control = _attached_root(state_home) / project_id
    manifest_path = control / "manifest.yaml"
    repo = _repo(root)
    if manifest_path.exists():
        manifest = _load_yaml(manifest_path)
        previous_root = Path(manifest.get("project", {}).get("root", "")).resolve()
        if previous_root == root:
            return control, manifest, False
        if not relocate:
            raise AttachedProjectError(
                f"{project_id} is already attached at {previous_root}; use --relocate to bind {root}"
            )
        manifest["project"]["root"] = root.as_posix()
        manifest["project"]["relocated_at"] = _now()
        _write_yaml(manifest_path, manifest)
        return control, manifest, False

    governed, excluded = _proposal(root)
    manifest = {
        "schema_version": ATTACHED_SCHEMA_VERSION,
        "project": {"id": project_id, "name": name, "root": root.as_posix()},
        "runtime": {"type": "conda", "environment": conda_env.strip()},
        "source": {
            "governed_paths": governed,
            "excluded_paths": excluded,
            "approval": "DRAFT",
            "approved_scope_sha256": None,
            "approved_at": None,
        },
        "git": {
            "repository_required": True,
            "baseline_commit": repo.head.commit.hexsha,
            "require_clean_for_gate": True,
            "origin": _remote(repo),
        },
        "identity": identity,
        "evaluator": evaluator_identity(),
        "attached_at": _now(),
    }
    valid, detail = _manifest_valid(manifest)
    if not valid:
        raise AttachedProjectError(detail)
    _write_yaml(manifest_path, manifest)
    _write_intent_templates(control, name)
    _write_yaml(control / "requirements/REQUIREMENTS.yaml", {
        "schema_version": ATTACHED_SCHEMA_VERSION, "requirements": [],
    })
    _write_yaml(control / "requirements/ACCEPTANCE_CRITERIA.yaml", {
        "schema_version": ATTACHED_SCHEMA_VERSION, "criteria": [],
    })
    atomic_write_text(control / "evidence/EVIDENCE.json", json.dumps({
        "schema_version": ATTACHED_SCHEMA_VERSION,
        "test_results": None,
        "acceptance_results": [],
    }, indent=2) + "\n")
    from .execution import initialize_repository_policy
    initialize_repository_policy(control)
    manifest["assurance"] = {
        "policy_version": ATTACHED_POLICY_VERSION,
        "execution_receipts_required": True,
    }
    _write_yaml(manifest_path, manifest)
    return control, manifest, True


def _write_intent_templates(control: Path, name: str) -> None:
    intent = [f"# {name} Intent", ""]
    for section in INTENT_SECTIONS:
        intent.extend([f"## {section}", "[TODO]", ""])
    value = [f"# {name} Value Hypothesis", ""]
    for section in VALUE_SECTIONS:
        value.extend([f"## {section}", "[TODO]", ""])
    atomic_write_text(control / "intent/INTENT.md", "\n".join(intent))
    atomic_write_text(control / "intent/VALUE_HYPOTHESIS.md", "\n".join(value))


def list_attached(state_home: Path | None = None) -> list[dict[str, Any]]:
    root = _attached_root(state_home)
    if not root.is_dir():
        return []
    records = []
    for path in sorted(root.iterdir()):
        manifest_path = path / "manifest.yaml"
        if manifest_path.is_file():
            manifest = _load_yaml(manifest_path)
            record = _mapping(manifest.get("project"))
            records.append({
                "id": _text(record.get("id")) or path.name,
                "name": _text(record.get("name")),
                "root": _text(record.get("root")),
                "scope": _text(_mapping(manifest.get("source")).get("approval")),
            })
    return records


def resolve_attached(project: str, state_home: Path | None = None) -> tuple[Path, dict[str, Any]]:
    matches = [item for item in list_attached(state_home) if project in {item["id"], item["name"]}]
    if not matches:
        raise AttachedProjectError(f"attached project not found: {project}")
    if len(matches) > 1:
        raise AttachedProjectError(f"attached project name is ambiguous; use an ID: {project}")
    control = _attached_root(state_home) / matches[0]["id"]
    return control, _load_yaml(control / "manifest.yaml")


def _matches(path: str, patterns: list[str]) -> bool:
    return any(fnmatch.fnmatchcase(path, pattern) for pattern in patterns)


def _tracked_paths(root: Path) -> list[str]:
    repo = _repo(root)
    output = repo.git.ls_files("-z")
    return sorted(item for item in output.split("\0") if item)


def scope_hash(source: dict[str, Any]) -> str:
    return _json_hash({
        "governed_paths": source.get("governed_paths", []),
        "excluded_paths": source.get("excluded_paths", []),
    })


def _scope_classification(manifest: dict[str, Any]) -> tuple[list[str], list[str], list[str]]:
    root = Path(manifest["project"]["root"])
    source = manifest["source"]
    governed = []
    excluded = []
    unknown = []
    for path in _tracked_paths(root):
        governed_match = _matches(path, source["governed_paths"])
        excluded_match = _matches(path, source["excluded_paths"])
        if governed_match and excluded_match:
            unknown.append(f"{path} (matches governed and excluded)")
        elif governed_match:
            governed.append(path)
        elif excluded_match:
            excluded.append(path)
        else:
            unknown.append(path)
    return governed, excluded, unknown


def approve_scope(project: str, state_home: Path | None = None) -> dict[str, Any]:
    control, manifest = resolve_attached(project, state_home)
    governed, _, unknown = _scope_classification(manifest)
    if unknown:
        raise AttachedProjectError(f"tracked files are unclassified: {', '.join(unknown)}")
    if not governed:
        raise AttachedProjectError("governed scope contains no tracked files")
    manifest["source"]["approval"] = "APPROVED"
    manifest["source"]["approved_scope_sha256"] = scope_hash(manifest["source"])
    manifest["source"]["approved_at"] = _now()
    _write_yaml(control / "manifest.yaml", manifest)
    return manifest


def bind_evaluator(project: str, state_home: Path | None = None) -> dict[str, Any]:
    control, manifest = resolve_attached(project, state_home)
    manifest["evaluator"] = evaluator_identity()
    manifest["evaluator_rebound_at"] = _now()
    _write_yaml(control / "manifest.yaml", manifest)
    return manifest["evaluator"]


def snapshot_attached(manifest: dict[str, Any]) -> dict[str, Any]:
    governed, _, _ = _scope_classification(manifest)
    from .execution import tracked_snapshot_records
    records = tracked_snapshot_records(manifest, governed)
    return {"algorithm": "SHA-256", "sha256": _json_hash(records), "files": records}


def add_baseline_requirement(
    project: str,
    statement: str,
    requirement_class: str,
    severity: str,
    verification: str,
    state_home: Path | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    control, _ = resolve_attached(project, state_home)
    statement = " ".join(statement.split())
    verification = " ".join(verification.split())
    if not statement or not verification:
        raise AttachedProjectError("statement and verification must not be empty")
    if requirement_class not in CLASSES:
        raise AttachedProjectError(f"class must be one of: {', '.join(sorted(CLASSES))}")
    if severity not in SEVERITIES:
        raise AttachedProjectError(f"severity must be one of: {', '.join(sorted(SEVERITIES))}")
    requirements_path = control / "requirements/REQUIREMENTS.yaml"
    acceptance_path = control / "requirements/ACCEPTANCE_CRITERIA.yaml"
    requirements = _load_yaml(requirements_path)
    acceptance = _load_yaml(acceptance_path)
    records = requirements.get("requirements")
    criteria = acceptance.get("criteria")
    if not isinstance(records, list) or not isinstance(criteria, list):
        raise AttachedProjectError("requirements control state is malformed")
    numbers = [int(match.group(1)) for item in records if (match := re.fullmatch(r"BR-(\d{3})", str(item.get("id"))))]
    requirement_id = f"BR-{max(numbers, default=0) + 1:03d}"
    criterion_id = f"TEST-{requirement_id}"
    requirement = {
        "id": requirement_id, "origin": "baseline", "statement": statement,
        "class": requirement_class, "severity": severity, "acceptance_test": criterion_id,
        "status": "active", "recorded_at": _now(),
    }
    criterion = {
        "id": criterion_id, "requirement_ids": [requirement_id],
        "statement": f"Verify baseline requirement {requirement_id}: {statement}",
        "verification": verification,
    }
    records.append(requirement)
    criteria.append(criterion)
    _write_yaml(requirements_path, requirements)
    _write_yaml(acceptance_path, acceptance)
    return requirement, criterion


def verify_attached_requirement(
    project: str, requirement_id: str, state_home: Path | None = None,
) -> dict[str, Any]:
    control, _ = resolve_attached(project, state_home)
    path = control / "requirements/REQUIREMENTS.yaml"
    document = _load_yaml(path)
    records = document.get("requirements", [])
    requirement = next((item for item in records if item.get("id") == requirement_id), None)
    if requirement is None:
        raise AttachedProjectError(f"unknown requirement: {requirement_id}")
    if requirement.get("status") != "verified":
        requirement["status"] = "verified"
        requirement["verified_at"] = _now()
        _write_yaml(path, document)
    return requirement


def _freeze_basis(control: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    paths = (
        "intent/INTENT.md", "intent/VALUE_HYPOTHESIS.md",
        "requirements/REQUIREMENTS.yaml", "requirements/ACCEPTANCE_CRITERIA.yaml",
    )
    missing = [relative for relative in paths if not (control / relative).is_file()]
    if missing:
        raise AttachedProjectError(f"cannot freeze; missing artifacts: {', '.join(missing)}")
    return {
        "algorithm": "SHA-256",
        "project_id": manifest["project"]["id"],
        "approved_scope_sha256": manifest["source"].get("approved_scope_sha256"),
        "evaluator": manifest["evaluator"],
        "artifacts": [
            {"path": relative, "sha256": _sha256(control / relative), "bytes": (control / relative).stat().st_size}
            for relative in paths
        ],
    }


def freeze_attached_spec(project: str, state_home: Path | None = None) -> dict[str, Any]:
    control, manifest = resolve_attached(project, state_home)
    if manifest["source"].get("approval") != "APPROVED":
        raise AttachedProjectError("source scope must be approved before freezing")
    basis = _freeze_basis(control, manifest)
    path = control / "freezes/SPEC_FREEZE.json"
    existing = _load_json(path, {})
    if isinstance(existing, dict) and {key: value for key, value in existing.items() if key != "frozen_at"} == {
        "schema_version": ATTACHED_SCHEMA_VERSION, **basis,
    }:
        return existing
    value = {"schema_version": ATTACHED_SCHEMA_VERSION, "frozen_at": _now(), **basis}
    atomic_write_text(path, json.dumps(value, indent=2) + "\n")
    return value


def _copy_evidence_source(control: Path, source: Path) -> dict[str, Any]:
    source = source.expanduser().resolve()
    if not source.is_file():
        raise AttachedProjectError(f"evidence source is not a file: {source}")
    if source.stat().st_size > 10 * 1024 * 1024:
        raise AttachedProjectError("evidence source exceeds the 10 MiB limit")
    digest = _sha256(source)
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", source.name)
    target = control / "evidence/sources" / f"{digest[:16]}-{safe_name}"
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(f".{target.name}.{os.getpid()}.tmp")
        try:
            with source.open("rb") as input_stream, temporary.open("wb") as output_stream:
                shutil.copyfileobj(input_stream, output_stream)
                output_stream.flush()
                os.fsync(output_stream.fileno())
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    relative = target.relative_to(control).as_posix()
    return {"source": relative, "source_sha256": digest, "source_bytes": source.stat().st_size}


def _target_commit(manifest: dict[str, Any]) -> str:
    return _repo(Path(manifest["project"]["root"])).head.commit.hexsha


def _safe_target_commit(manifest: dict[str, Any]) -> str | None:
    try:
        return _target_commit(manifest)
    except Exception:
        return None


def _evidence_bindings(control: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    freeze = control / "freezes/SPEC_FREEZE.json"
    if not freeze.is_file():
        raise AttachedProjectError("attached specification must be frozen before recording evidence")
    from .execution import repository_policy_sha256
    return {
        "source_snapshot": snapshot_attached(manifest),
        "approved_scope_sha256": manifest["source"].get("approved_scope_sha256"),
        "spec_freeze_sha256": _sha256(freeze),
        "evaluator": evaluator_identity(),
        "target_commit": _target_commit(manifest),
        "runtime": manifest["runtime"],
        "repository_policy_sha256": repository_policy_sha256(control),
    }


def import_attached_junit(
    project: str,
    source: Path,
    command: str,
    state_home: Path | None = None,
    receipt_source: Path | None = None,
) -> dict[str, Any]:
    if not command.strip():
        raise AttachedProjectError("test command must not be empty")
    control, manifest = resolve_attached(project, state_home)
    from .execution import load_repository_policy, receipt_binding_for_junit
    policy = load_repository_policy(control)
    if policy.get("execution_receipts_required") and receipt_source is None:
        raise AttachedProjectError("an execution receipt is required for attached JUnit import")
    receipt_binding = (
        receipt_binding_for_junit(control, manifest, receipt_source, source)
        if receipt_source is not None else None
    )
    copied = _copy_evidence_source(control, source)
    counts = parse_junit(control / copied["source"])
    evidence_path = control / "evidence/EVIDENCE.json"
    evidence = _load_json(evidence_path)
    result = {
        **counts, "command": command.strip(), **copied, "importer": "junit",
        **_evidence_bindings(control, manifest),
        "execution_receipt": receipt_binding,
        "recorded_at": _now(),
    }
    previous = evidence.get("test_results")
    comparable = lambda item: {key: value for key, value in (item or {}).items() if key != "recorded_at"}
    if comparable(previous) == comparable(result):
        return previous
    evidence["test_results"] = result
    atomic_write_text(evidence_path, json.dumps(evidence, indent=2) + "\n")
    return result


def record_attached_acceptance(
    project: str,
    criterion_id: str,
    result: str,
    source: Path,
    human_acceptance: bool = False,
    state_home: Path | None = None,
) -> dict[str, Any]:
    control, manifest = resolve_attached(project, state_home)
    acceptance = _load_yaml(control / "requirements/ACCEPTANCE_CRITERIA.yaml")
    criteria = acceptance.get("criteria", [])
    if criterion_id not in {item.get("id") for item in criteria if isinstance(item, dict)}:
        raise AttachedProjectError(f"unknown acceptance criterion: {criterion_id}")
    result = result.upper()
    if result not in {"PASS", "FAIL"}:
        raise AttachedProjectError("acceptance result must be PASS or FAIL")
    copied = _copy_evidence_source(control, source)
    evidence_path = control / "evidence/EVIDENCE.json"
    evidence = _load_json(evidence_path)
    test_results = evidence.get("test_results") if isinstance(evidence, dict) else None
    record = {
        "criterion_id": criterion_id, "result": result, **copied,
        "human_acceptance": human_acceptance,
        **_evidence_bindings(control, manifest),
        "execution_receipt": test_results.get("execution_receipt") if isinstance(test_results, dict) else None,
        "recorded_at": _now(),
    }
    previous = next((item for item in reversed(evidence["acceptance_results"]) if item.get("criterion_id") == criterion_id), None)
    comparable = lambda item: {key: value for key, value in (item or {}).items() if key != "recorded_at"}
    if comparable(previous) == comparable(record):
        return previous
    evidence["acceptance_results"].append(record)
    atomic_write_text(evidence_path, json.dumps(evidence, indent=2) + "\n")
    return record


def _runtime_check(manifest: dict[str, Any]) -> AttachedCheck:
    environment = manifest["runtime"].get("environment")
    candidates = [
        Path(sys.prefix).parents[1] / "bin/conda" if len(Path(sys.prefix).parents) > 1 else Path("/missing"),
        Path.home() / "miniforge3/bin/conda",
        Path.home() / "miniconda3/bin/conda",
    ]
    executable = next((path for path in candidates if path.is_file()), None)
    if executable is None:
        found = shutil.which("conda")
        executable = Path(found) if found else None
    if executable is None:
        return AttachedCheck("target_runtime", "UNABLE_TO_EVALUATE", "conda executable is unavailable")
    try:
        completed = subprocess.run(
            [str(executable), "env", "list", "--json"], check=False, capture_output=True,
            text=True, timeout=20,
        )
        payload = json.loads(completed.stdout) if completed.returncode == 0 else {}
        names = {Path(path).name for path in payload.get("envs", [])}
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as exc:
        return AttachedCheck("target_runtime", "UNABLE_TO_EVALUATE", f"cannot inspect conda environments: {exc}")
    if environment not in names:
        return AttachedCheck(
            "target_runtime", "UNABLE_TO_EVALUATE", f"conda environment is unavailable: {environment}",
        )
    return AttachedCheck("target_runtime", "PASS", f"conda environment is available: {environment}")


def _source_binding_detail(control: Path, manifest: dict[str, Any], record: dict[str, Any]) -> tuple[bool, str]:
    expected_scope = manifest["source"].get("approved_scope_sha256")
    if record.get("approved_scope_sha256") != expected_scope:
        return False, "evidence was captured under a different governed scope"
    if record.get("target_commit") != _target_commit(manifest):
        return False, "target Git commit changed after evidence capture"
    if record.get("runtime") != manifest.get("runtime"):
        return False, "target runtime declaration changed after evidence capture"
    try:
        from .execution import repository_policy_sha256
        current_policy = repository_policy_sha256(control)
    except AttachedProjectError as exc:
        return False, str(exc)
    if record.get("repository_policy_sha256") != current_policy:
        return False, "repository policy changed after evidence capture"
    if record.get("source_snapshot") != snapshot_attached(manifest):
        return False, "governed source changed after evidence capture"
    if not _identity_matches(record.get("evaluator"), evaluator_identity()):
        return False, "evidence evaluator identity does not match the current evaluator"
    freeze_path = control / "freezes/SPEC_FREEZE.json"
    if not freeze_path.is_file() or record.get("spec_freeze_sha256") != _sha256(freeze_path):
        return False, "evidence was captured against a different specification freeze"
    return True, "source, scope, commit, runtime, specification, and evaluator bindings match"


def _source_file_binding(control: Path, record: dict[str, Any]) -> tuple[bool, str]:
    source = record.get("source")
    if not isinstance(source, str):
        return False, "evidence source path is missing"
    path = (control / source).resolve()
    try:
        path.relative_to(control.resolve())
    except ValueError:
        return False, "evidence source escapes external control state"
    if not path.is_file():
        return False, f"evidence source is missing: {source}"
    if _sha256(path) != record.get("source_sha256") or path.stat().st_size != record.get("source_bytes"):
        return False, f"evidence source content changed: {source}"
    return True, f"evidence source is content-bound: {source}"


def _requirements_state(control: Path) -> tuple[Any, Any, list[str]]:
    failures = []
    try:
        requirements = _load_yaml(control / "requirements/REQUIREMENTS.yaml")
        acceptance = _load_yaml(control / "requirements/ACCEPTANCE_CRITERIA.yaml")
    except AttachedProjectError as exc:
        return None, None, [str(exc)]
    records = requirements.get("requirements")
    criteria = acceptance.get("criteria")
    if not isinstance(records, list) or not records or not all(isinstance(item, dict) for item in records):
        failures.append("requirements are missing or malformed")
    if not isinstance(criteria, list) or not criteria or not all(isinstance(item, dict) for item in criteria):
        failures.append("acceptance criteria are missing or malformed")
    if failures:
        return requirements, acceptance, failures
    requirement_ids = [item.get("id") for item in records]
    criterion_ids = [item.get("id") for item in criteria]
    if len(requirement_ids) != len(set(requirement_ids)):
        failures.append("requirement IDs are not unique")
    if len(criterion_ids) != len(set(criterion_ids)):
        failures.append("acceptance criterion IDs are not unique")
    listed = {item.get("id"): item.get("requirement_ids") or [] for item in criteria}
    for item in records:
        if item.get("origin") not in {"baseline", "discovery"}:
            failures.append(f"{item.get('id')} has unknown origin")
        if item.get("class") not in CLASSES or item.get("severity") not in SEVERITIES:
            failures.append(f"{item.get('id')} has invalid class or severity")
        if item.get("acceptance_test") not in set(criterion_ids):
            failures.append(f"{item.get('id')} links an unknown acceptance criterion")
        elif item.get("id") not in listed[item.get("acceptance_test")]:
            failures.append(f"{item.get('id')} names {item.get('acceptance_test')}, which does not list it")
    for item in criteria:
        if not isinstance(item.get("requirement_ids"), list) or not item["requirement_ids"]:
            failures.append(f"{item.get('id')} lists no requirements")
        elif not item.get("verification") or not set(item["requirement_ids"]) <= set(requirement_ids):
            failures.append(f"{item.get('id')} has invalid verification or requirement links")
    return requirements, acceptance, failures


def _run_check(name: str, check: Callable[..., AttachedCheck], *arguments: Any) -> AttachedCheck:
    """Run one check. If it cannot be evaluated, it denies the release instead of stopping the gate."""
    try:
        return check(*arguments)
    except Exception as exc:
        return AttachedCheck(name, "FAIL", f"check could not be evaluated: {type(exc).__name__}: {exc}")


def _scope_check(source: dict[str, Any]) -> AttachedCheck:
    current_scope_hash = scope_hash(source)
    scope_ok = source.get("approval") == "APPROVED" and source.get("approved_scope_sha256") == current_scope_hash
    return AttachedCheck(
        "approved_governed_scope", "PASS" if scope_ok else "FAIL",
        f"approved scope hash matches: {current_scope_hash}" if scope_ok else "scope is draft, changed, or missing its approval hash",
    )


def _intent_check(control: Path) -> AttachedCheck:
    intent_failures = []
    for relative, sections in (
        ("intent/INTENT.md", INTENT_SECTIONS),
        ("intent/VALUE_HYPOTHESIS.md", VALUE_SECTIONS),
    ):
        state, state_detail = markdown_state(control / relative, sections)
        if state != "PASS":
            intent_failures.append(f"{relative}={state} ({state_detail})")
    return AttachedCheck(
        "intent_completeness", "PASS" if not intent_failures else "FAIL",
        "intent and value hypothesis are complete" if not intent_failures else "; ".join(intent_failures),
    )


def _test_evidence_check(control: Path, manifest: dict[str, Any], test: Any) -> AttachedCheck:
    if not isinstance(test, dict) or test.get("importer") != "junit":
        return AttachedCheck("test_evidence", "FAIL", "gate-eligible JUnit test evidence is missing")
    file_ok, file_detail = _source_file_binding(control, test)
    try:
        binding_ok, binding_detail = _source_binding_detail(control, manifest, test)
    except Exception as exc:
        binding_ok, binding_detail = False, f"cannot verify evidence bindings: {exc}"
    try:
        parsed = parse_junit(control / test["source"])
        totals = {key: test.get(key) for key in ("passed", "failed", "errors", "skipped")}
        totals_ok = parsed == totals and parsed["passed"] > 0 and parsed["failed"] == 0 and parsed["errors"] == 0
        totals_detail = f"JUnit totals={parsed}"
    except Exception as exc:
        totals_ok, totals_detail = False, f"cannot parse JUnit: {exc}"
    test_ok = file_ok and binding_ok and totals_ok
    return AttachedCheck(
        "test_evidence", "PASS" if test_ok else "FAIL", f"{file_detail}; {binding_detail}; {totals_detail}",
    )


def _evaluated_source_check(manifest: dict[str, Any], test: Any, coverage_ok: bool) -> AttachedCheck:
    current_snapshot = snapshot_attached(manifest) if coverage_ok else None
    source_ok = isinstance(test, dict) and test.get("source_snapshot") == current_snapshot and bool(current_snapshot and current_snapshot["files"])
    return AttachedCheck(
        "evaluated_source_binding", "PASS" if source_ok else "FAIL",
        f"snapshot matches {len(current_snapshot['files'])} governed files" if source_ok else "governed source does not match captured test state",
    )


def _critical_check(requirements: Any) -> AttachedCheck:
    records = requirements.get("requirements", []) if isinstance(requirements, dict) else []
    unresolved = [item.get("id", "unknown") for item in records if item.get("severity") == "critical" and item.get("status") != "verified"]
    return AttachedCheck(
        "unresolved_critical_requirements", "PASS" if not unresolved and bool(records) else "FAIL",
        "no unresolved critical requirements" if not unresolved and records else f"unresolved: {', '.join(unresolved) if unresolved else 'requirements missing'}",
    )


def _acceptance_check(control: Path, manifest: dict[str, Any], acceptance: Any, evidence: dict[str, Any]) -> AttachedCheck:
    criteria = acceptance.get("criteria", []) if isinstance(acceptance, dict) else []
    latest = {item.get("criterion_id"): item for item in evidence.get("acceptance_results", []) if isinstance(item, dict)}
    acceptance_failures = []
    for criterion in criteria:
        record = latest.get(criterion.get("id"))
        if not record or record.get("result") != "PASS":
            acceptance_failures.append(f"{criterion.get('id')} has no passing evidence")
            continue
        file_ok, file_detail = _source_file_binding(control, record)
        try:
            binding_ok, binding_detail = _source_binding_detail(control, manifest, record)
        except Exception as exc:
            binding_ok, binding_detail = False, f"cannot verify evidence bindings: {exc}"
        if not file_ok:
            acceptance_failures.append(file_detail)
        if not binding_ok:
            acceptance_failures.append(f"{criterion.get('id')}: {binding_detail}")
    acceptance_ok = bool(criteria) and not acceptance_failures
    return AttachedCheck(
        "acceptance_evidence", "PASS" if acceptance_ok else "FAIL",
        f"passing content-bound evidence covers {len(criteria)} criteria" if acceptance_ok else "; ".join(acceptance_failures or ["acceptance criteria are missing"]),
    )


def _write_gate_reports(control: Path, result: dict[str, Any], checks: list[AttachedCheck]) -> None:
    adjudications = control / "adjudications"
    atomic_write_text(adjudications / "GATE_RESULT.json", json.dumps(result, indent=2) + "\n")
    lines = [
        "# AI-RAD Attached-Project Gate", "", f"- Project: `{result['project_id']}`",
        f"- Evaluated: `{result['evaluated_at']}`", f"- Decision: **{result['decision']}**",
        f"- Policy: `{ATTACHED_POLICY_VERSION}` (fail closed)", "", "## Checks", "",
    ]
    lines.extend(f"- **{check.status} — {check.name}:** {check.detail}" for check in checks)
    lines.extend(["", f"## Production Gate: {result['decision']}", ""])
    atomic_write_text(adjudications / "RELEASE_REPORT.md", "\n".join(lines), errors="backslashreplace")


def evaluate_attached_gate(
    project: str, state_home: Path | None = None, write: bool = True,
) -> dict[str, Any]:
    control, manifest = resolve_attached(project, state_home)
    current_evaluator = evaluator_identity()
    project_record = _mapping(manifest.get("project"))
    checks: list[AttachedCheck] = []
    valid, detail = _manifest_valid(manifest)
    checks.append(AttachedCheck("manifest_validity", "PASS" if valid else "FAIL", detail))
    if not valid:
        result = {
            "schema_version": ATTACHED_SCHEMA_VERSION,
            "policy_version": ATTACHED_POLICY_VERSION,
            "evaluated_at": _now(),
            "project_id": _text(project_record.get("id")),
            "decision": "DENY",
            "fail_closed": True,
            "evaluator": current_evaluator,
            "target": {
                "root": _text(project_record.get("root")),
                "git_commit": None,
            },
            "approved_scope_sha256": None,
            "spec_freeze_sha256": None,
            "checks": [asdict(check) for check in checks],
        }
        if write:
            _write_gate_reports(control, result, checks)
        return result
    evaluator_ok = _identity_matches(manifest.get("evaluator"), current_evaluator)
    checks.append(AttachedCheck(
        "evaluator_binding", "PASS" if evaluator_ok else "FAIL",
        "manifest evaluator matches current executable package" if evaluator_ok else "manifest evaluator does not match current executable package",
    ))
    checks.append(_run_check("approved_governed_scope", _scope_check, manifest["source"]))
    try:
        governed, excluded, unknown = _scope_classification(manifest)
        coverage_ok = not unknown and bool(governed)
        coverage_detail = (
            f"{len(governed)} governed and {len(excluded)} excluded tracked files"
            if coverage_ok else f"unclassified or ambiguous tracked files: {', '.join(unknown) or 'governed scope empty'}"
        )
    except Exception as exc:
        coverage_ok, coverage_detail = False, f"cannot classify tracked files: {exc}"
    checks.append(AttachedCheck("tracked_scope_coverage", "PASS" if coverage_ok else "FAIL", coverage_detail))
    checks.append(_run_check("target_runtime", _runtime_check, manifest))
    try:
        from .execution import assess_repository
        repository = assess_repository(manifest, control)
        clean_ok = not repository["tracked_changes"] and not repository["unknown_untracked"]
        clean_detail = (
            f"target has {len(repository['excepted_untracked'])} reviewed untracked exception(s)"
            if clean_ok and repository["excepted_untracked"]
            else "target Git tree is clean" if clean_ok
            else (
                f"tracked changes={repository['tracked_changes']}; "
                f"unknown untracked={repository['unknown_untracked']}"
            )
        )
        semantics_ok = not repository["semantic_failures"]
        semantics_detail = (
            "governed symlink and submodule state is safe"
            if semantics_ok else "; ".join(repository["semantic_failures"])
        )
    except Exception as exc:
        clean_ok, clean_detail = False, f"target Git repository is unavailable: {exc}"
        semantics_ok, semantics_detail = False, f"repository semantics cannot be evaluated: {exc}"
    checks.append(AttachedCheck("target_git_cleanliness", "PASS" if clean_ok else "FAIL", clean_detail))
    checks.append(AttachedCheck(
        "repository_link_submodule_semantics", "PASS" if semantics_ok else "FAIL", semantics_detail,
    ))
    checks.append(_run_check("intent_completeness", _intent_check, control))
    try:
        requirements, acceptance, requirement_failures = _requirements_state(control)
    except Exception as exc:
        requirements, acceptance = None, None
        requirement_failures = [f"requirements or acceptance criteria are malformed: {type(exc).__name__}: {exc}"]
    checks.append(AttachedCheck(
        "requirements_validity", "PASS" if not requirement_failures else "FAIL",
        "requirements and acceptance criteria are valid" if not requirement_failures else "; ".join(requirement_failures),
    ))
    freeze_path = control / "freezes/SPEC_FREEZE.json"
    try:
        freeze = _load_json(freeze_path)
        freeze_ok = {
            key: value for key, value in freeze.items() if key not in {"schema_version", "frozen_at"}
        } == _freeze_basis(control, manifest)
        freeze_detail = "specification freeze matches current controlled artifacts" if freeze_ok else "specification freeze is stale"
    except Exception as exc:
        freeze_ok, freeze_detail = False, f"specification freeze is unavailable: {exc}"
    checks.append(AttachedCheck("specification_freeze", "PASS" if freeze_ok else "FAIL", freeze_detail))
    try:
        evidence = _load_json(control / "evidence/EVIDENCE.json")
    except AttachedProjectError as exc:
        evidence = {}
        checks.append(AttachedCheck("evidence_validity", "FAIL", str(exc)))
    else:
        evidence_ok = isinstance(evidence, dict) and isinstance(evidence.get("acceptance_results"), list) and (
            evidence.get("test_results") is None or isinstance(evidence.get("test_results"), dict)
        )
        checks.append(AttachedCheck(
            "evidence_validity", "PASS" if evidence_ok else "FAIL",
            "evidence document is structurally valid" if evidence_ok else "evidence document is malformed",
        ))
        evidence = _mapping(evidence)
    test = evidence.get("test_results")
    checks.append(_run_check("test_evidence", _test_evidence_check, control, manifest, test))
    try:
        from .execution import validate_bound_execution
        execution_status, execution_detail = validate_bound_execution(control, manifest, test)
    except Exception as exc:
        execution_status, execution_detail = "FAIL", f"execution receipt cannot be evaluated: {exc}"
    checks.append(AttachedCheck("execution_receipt", execution_status, execution_detail))
    checks.append(_run_check("evaluated_source_binding", _evaluated_source_check, manifest, test, coverage_ok))
    checks.append(_run_check("unresolved_critical_requirements", _critical_check, requirements))
    checks.append(_run_check("acceptance_evidence", _acceptance_check, control, manifest, acceptance, evidence))
    decision = "ALLOW" if all(check.status == "PASS" for check in checks) else "DENY"
    try:
        freeze_sha256 = _sha256(freeze_path) if freeze_path.is_file() else None
    except OSError:
        freeze_sha256 = None
    result = {
        "schema_version": ATTACHED_SCHEMA_VERSION,
        "policy_version": ATTACHED_POLICY_VERSION,
        "evaluated_at": _now(),
        "project_id": _text(project_record.get("id")),
        "decision": decision,
        "fail_closed": True,
        "evaluator": current_evaluator,
        "target": {
            "root": _text(project_record.get("root")),
            "git_commit": _safe_target_commit(manifest),
        },
        "approved_scope_sha256": _text(manifest["source"].get("approved_scope_sha256")),
        "spec_freeze_sha256": freeze_sha256,
        "checks": [asdict(check) for check in checks],
    }
    if write:
        _write_gate_reports(control, result, checks)
    return result


def attached_status(project: str, state_home: Path | None = None) -> dict[str, Any]:
    control, manifest = resolve_attached(project, state_home)
    result = evaluate_attached_gate(project, state_home, write=False)
    return {
        "project": {"id": control.name, "name": None, "root": None, **_mapping(manifest.get("project"))},
        "control_state": control.as_posix(),
        "scope_approval": _mapping(manifest.get("source")).get("approval"),
        "decision": result["decision"],
        "checks": result["checks"],
    }
