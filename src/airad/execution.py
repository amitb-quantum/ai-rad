"""Execution receipts, environment attestation, and attached repository policy."""

from __future__ import annotations

from datetime import UTC, datetime
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
from typing import Any

from git import Repo
import yaml

from .storage import atomic_write_text
from .attached import (
    AttachedProjectError,
    _identity_matches,
    _json_hash,
    _load_json,
    _load_yaml,
    _repo,
    _sha256,
    _write_yaml,
    evaluator_identity,
    resolve_attached,
    scope_hash,
    snapshot_attached,
)


ENVIRONMENT_ATTESTATION_VERSION = "1.0"
EXECUTION_RECEIPT_VERSION = "1.0"
REPOSITORY_POLICY_VERSION = "M5.1"
EXCEPTION_CLASSES = {
    "generated", "cache", "tooling", "local_configuration", "os_metadata", "documentation",
}
FORBIDDEN_EXCEPTION_PATTERNS = {"*", "**", "**/*", "./*", "."}


class ExecutionAttestationError(AttachedProjectError):
    """Raised when execution context cannot be attested safely."""


class EnvironmentUnavailableError(ExecutionAttestationError):
    """Raised when the declared target environment cannot be inspected."""


def _now() -> str:
    return datetime.now(UTC).isoformat()


def default_repository_policy() -> dict[str, Any]:
    return {
        "schema_version": "1.0",
        "policy_version": REPOSITORY_POLICY_VERSION,
        "execution_receipts_required": True,
        "untracked_exceptions": [],
        "symlinks": {
            "mode": "metadata-plus-tracked-in-tree-file-target",
            "reject_absolute": True,
            "reject_out_of_tree": True,
        },
        "submodules": {
            "mode": "gitlink-plus-clean-initialized-checkout",
            "require_initialized": True,
            "require_clean": True,
        },
    }


def repository_policy_path(control: Path) -> Path:
    return control / "repository/POLICY.yaml"


def initialize_repository_policy(control: Path) -> dict[str, Any]:
    path = repository_policy_path(control)
    if path.exists():
        return load_repository_policy(control)
    policy = default_repository_policy()
    _write_yaml(path, policy)
    return policy


def upgrade_attached_assurance(project: str, state_home: Path | None = None) -> dict[str, Any]:
    control, manifest = resolve_attached(project, state_home)
    policy = initialize_repository_policy(control)
    manifest["evaluator"] = evaluator_identity()
    manifest["assurance"] = {
        "policy_version": REPOSITORY_POLICY_VERSION,
        "execution_receipts_required": True,
        "upgraded_at": _now(),
    }
    _write_yaml(control / "manifest.yaml", manifest)
    return policy


def _valid_exception(record: Any) -> bool:
    if not isinstance(record, dict):
        return False
    pattern = record.get("path_or_pattern")
    return (
        isinstance(pattern, str)
        and bool(pattern)
        and not Path(pattern).is_absolute()
        and ".." not in Path(pattern).parts
        and pattern not in FORBIDDEN_EXCEPTION_PATTERNS
        and record.get("classification") in EXCEPTION_CLASSES
        and isinstance(record.get("reason"), str)
        and bool(record["reason"].strip())
        and isinstance(record.get("release_relevant"), bool)
        and isinstance(record.get("approved"), bool)
        and isinstance(record.get("reviewer"), str)
        and bool(record["reviewer"].strip())
        and isinstance(record.get("reviewed_at"), str)
    )


def load_repository_policy(control: Path) -> dict[str, Any]:
    path = repository_policy_path(control)
    policy = _load_yaml(path)
    required = {
        "schema_version", "policy_version", "execution_receipts_required",
        "untracked_exceptions", "symlinks", "submodules",
    }
    if not required <= set(policy):
        raise ExecutionAttestationError("repository policy is missing required fields")
    if policy.get("policy_version") != REPOSITORY_POLICY_VERSION:
        raise ExecutionAttestationError("repository policy version is incompatible")
    exceptions = policy.get("untracked_exceptions")
    if not isinstance(exceptions, list) or not all(_valid_exception(item) for item in exceptions):
        raise ExecutionAttestationError("repository untracked exceptions are malformed or unsafe")
    patterns = [item["path_or_pattern"] for item in exceptions]
    if len(patterns) != len(set(patterns)):
        raise ExecutionAttestationError("repository untracked exception patterns must be unique")
    if not isinstance(policy.get("symlinks"), dict) or not isinstance(policy.get("submodules"), dict):
        raise ExecutionAttestationError("repository link or submodule policy is malformed")
    return policy


def repository_policy_sha256(control: Path) -> str:
    load_repository_policy(control)
    return _sha256(repository_policy_path(control))


def review_untracked_exception(
    project: str,
    path_or_pattern: str,
    classification: str,
    reason: str,
    release_relevant: bool,
    reviewer: str,
    approved: bool,
    state_home: Path | None = None,
) -> dict[str, Any]:
    control, _ = resolve_attached(project, state_home)
    policy = load_repository_policy(control)
    path_or_pattern = path_or_pattern.strip().replace("\\", "/")
    record = {
        "path_or_pattern": path_or_pattern,
        "classification": classification.strip(),
        "reason": " ".join(reason.split()),
        "release_relevant": release_relevant,
        "approved": approved,
        "reviewer": " ".join(reviewer.split()),
        "reviewed_at": _now(),
        "policy_version": REPOSITORY_POLICY_VERSION,
    }
    if not _valid_exception(record):
        raise ExecutionAttestationError("reviewed exception is incomplete, unsafe, or uses a blanket pattern")
    existing = next(
        (item for item in policy["untracked_exceptions"] if item["path_or_pattern"] == path_or_pattern),
        None,
    )
    without_time = lambda value: {key: item for key, item in value.items() if key != "reviewed_at"}
    if existing is not None and without_time(existing) == without_time(record):
        return existing
    policy["untracked_exceptions"] = [
        item for item in policy["untracked_exceptions"] if item["path_or_pattern"] != path_or_pattern
    ]
    policy["untracked_exceptions"].append(record)
    policy["untracked_exceptions"].sort(key=lambda item: item["path_or_pattern"])
    _write_yaml(repository_policy_path(control), policy)
    return record


def _tracked_index_entries(root: Path) -> dict[str, dict[str, str]]:
    output = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-s", "-z"],
        check=True, capture_output=True,
    ).stdout.decode("utf-8", errors="strict")
    entries: dict[str, dict[str, str]] = {}
    for token in output.split("\0"):
        if not token:
            continue
        metadata, path = token.split("\t", 1)
        mode, object_id, stage = metadata.split(" ", 2)
        if stage != "0":
            raise ExecutionAttestationError(f"unmerged index entry cannot be attested: {path}")
        entries[path] = {"mode": mode, "object_id": object_id}
    return entries


def tracked_snapshot_records(manifest: dict[str, Any], governed: list[str]) -> list[dict[str, Any]]:
    root = Path(manifest["project"]["root"])
    entries = _tracked_index_entries(root)
    records: list[dict[str, Any]] = []
    for relative in governed:
        entry = entries.get(relative)
        if entry is None:
            records.append({"path": relative, "kind": "missing-index-entry"})
            continue
        path = root / relative
        mode = entry["mode"]
        if mode == "120000":
            if not path.is_symlink():
                records.append({"path": relative, "kind": "missing-symlink", "git_mode": mode})
                continue
            target = os.readlink(path)
            target_bytes = target.encode("utf-8")
            records.append({
                "path": relative,
                "kind": "symlink",
                "git_mode": mode,
                "target": target,
                "sha256": hashlib.sha256(target_bytes).hexdigest(),
                "bytes": len(target_bytes),
            })
        elif mode == "160000":
            pointer = entry["object_id"]
            records.append({
                "path": relative,
                "kind": "submodule",
                "git_mode": mode,
                "gitlink_commit": pointer,
                "sha256": hashlib.sha256(pointer.encode("ascii")).hexdigest(),
                "bytes": len(pointer),
            })
        elif path.is_file() and not path.is_symlink():
            records.append({
                "path": relative,
                "kind": "file",
                "git_mode": mode,
                "sha256": _sha256(path),
                "bytes": path.stat().st_size,
            })
        else:
            records.append({"path": relative, "kind": "missing-file", "git_mode": mode})
    records.sort(key=lambda item: item["path"])
    return records


def _status_paths(root: Path) -> tuple[list[str], list[str]]:
    output = subprocess.run(
        ["git", "-C", str(root), "status", "--porcelain=v1", "-z", "--untracked-files=all"],
        check=True, capture_output=True,
    ).stdout.decode("utf-8", errors="replace")
    tracked_changes: list[str] = []
    untracked: list[str] = []
    for token in output.split("\0"):
        if not token:
            continue
        if token.startswith("?? "):
            untracked.append(token[3:])
        else:
            tracked_changes.append(token)
    return sorted(tracked_changes), sorted(untracked)


def _approved_exception(path: str, policy: dict[str, Any]) -> dict[str, Any] | None:
    matches = [
        item for item in policy["untracked_exceptions"]
        if fnmatch.fnmatchcase(path, item["path_or_pattern"])
    ]
    if len(matches) != 1:
        return None
    match = matches[0]
    if match["approved"] and not match["release_relevant"]:
        return match
    return None


def _governed_paths(manifest: dict[str, Any]) -> list[str]:
    from .attached import _scope_classification
    governed, _, _ = _scope_classification(manifest)
    return governed


def _link_and_submodule_failures(manifest: dict[str, Any], policy: dict[str, Any]) -> list[str]:
    root = Path(manifest["project"]["root"]).resolve()
    governed = _governed_paths(manifest)
    governed_set = set(governed)
    entries = _tracked_index_entries(root)
    failures: list[str] = []
    for relative in governed:
        entry = entries.get(relative, {})
        mode = entry.get("mode")
        path = root / relative
        if mode == "120000":
            if not path.is_symlink():
                failures.append(f"tracked symlink is missing or replaced: {relative}")
                continue
            target = os.readlink(path)
            if Path(target).is_absolute():
                failures.append(f"absolute governed symlink is unsafe: {relative} -> {target}")
                continue
            resolved = (path.parent / target).resolve()
            try:
                target_relative = resolved.relative_to(root).as_posix()
            except ValueError:
                failures.append(f"governed symlink escapes repository: {relative} -> {target}")
                continue
            if target_relative not in governed_set or not resolved.is_file() or resolved.is_symlink():
                failures.append(
                    f"governed symlink target must be one tracked governed regular file: {relative} -> {target_relative}"
                )
        elif mode == "160000":
            pointer = entry.get("object_id")
            try:
                submodule = Repo(path)
                current = submodule.head.commit.hexsha
                dirty = submodule.is_dirty(untracked_files=True)
            except Exception:
                failures.append(f"governed submodule is missing or uninitialized: {relative}")
                continue
            if current != pointer:
                failures.append(f"governed submodule commit differs from gitlink: {relative}")
            if dirty:
                failures.append(f"governed submodule is dirty: {relative}")
    return failures


def assess_repository(manifest: dict[str, Any], control: Path) -> dict[str, Any]:
    policy = load_repository_policy(control)
    root = Path(manifest["project"]["root"])
    tracked_changes, untracked = _status_paths(root)
    excepted = []
    unknown = []
    for path in untracked:
        exception = _approved_exception(path, policy)
        if exception is None:
            unknown.append(path)
        else:
            excepted.append({"path": path, "path_or_pattern": exception["path_or_pattern"]})
    semantic_failures = _link_and_submodule_failures(manifest, policy)
    return {
        "policy_sha256": repository_policy_sha256(control),
        "tracked_changes": tracked_changes,
        "unknown_untracked": unknown,
        "excepted_untracked": excepted,
        "semantic_failures": semantic_failures,
        "acceptable": not tracked_changes and not unknown and not semantic_failures,
    }


def _conda_executable() -> Path:
    candidates = []
    prefix = Path(sys.prefix)
    if len(prefix.parents) > 1:
        candidates.append(prefix.parents[1] / "bin/conda")
    candidates.extend((
        Path.home() / "miniforge3/bin/conda",
        Path.home() / "miniconda3/bin/conda",
    ))
    found = shutil.which("conda")
    if found:
        candidates.append(Path(found))
    executable = next((path for path in candidates if path.is_file()), None)
    if executable is None:
        raise EnvironmentUnavailableError("conda executable is unavailable")
    return executable


def _environment_prefix(conda: Path, name: str) -> Path:
    completed = subprocess.run(
        [str(conda), "env", "list", "--json"], check=False, capture_output=True, text=True, timeout=30,
    )
    try:
        payload = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise EnvironmentUnavailableError("conda environment inventory is unreadable") from exc
    for value in payload.get("envs", []):
        path = Path(value)
        if path.name == name:
            return path
    raise EnvironmentUnavailableError(f"conda environment is unavailable: {name}")


def _canonical_packages(conda: Path, name: str) -> list[dict[str, Any]]:
    completed = subprocess.run(
        [str(conda), "list", "-n", name, "--json"],
        check=False, capture_output=True, text=True, timeout=60,
    )
    if completed.returncode != 0:
        raise EnvironmentUnavailableError(f"cannot inventory conda environment {name}")
    try:
        raw = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise EnvironmentUnavailableError("conda package inventory is unreadable") from exc
    fields = ("name", "version", "build", "build_number", "channel", "base_url", "platform")
    packages = [
        {field: item[field] for field in fields if field in item}
        for item in raw if isinstance(item, dict)
    ]
    packages.sort(key=lambda item: (
        str(item.get("name", "")), str(item.get("version", "")),
        str(item.get("build", "")), str(item.get("channel", "")),
    ))
    return packages


def _target_interpreter(conda: Path, name: str) -> dict[str, Any]:
    code = (
        "import json,platform,sys; print(json.dumps({"
        "'version':platform.python_version(),'implementation':platform.python_implementation(),"
        "'executable':sys.executable,'system':platform.system(),'release':platform.release(),"
        "'machine':platform.machine()}))"
    )
    completed = subprocess.run(
        [str(conda), "run", "-n", name, "python", "-c", code],
        check=False, capture_output=True, text=True, timeout=30,
    )
    if completed.returncode != 0:
        raise EnvironmentUnavailableError(f"cannot inspect interpreter in conda environment {name}")
    try:
        return json.loads(completed.stdout.strip())
    except json.JSONDecodeError as exc:
        raise EnvironmentUnavailableError("target interpreter identity is unreadable") from exc


def capture_environment_attestation(
    control: Path, manifest: dict[str, Any], write: bool = True,
) -> dict[str, Any]:
    runtime = manifest.get("runtime", {})
    if runtime.get("type") != "conda" or not runtime.get("environment"):
        raise EnvironmentUnavailableError("only named conda environments are supported in M5")
    name = runtime["environment"]
    conda = _conda_executable()
    prefix = _environment_prefix(conda, name)
    packages = _canonical_packages(conda, name)
    inventory_bytes = (json.dumps(packages, indent=2, sort_keys=True) + "\n").encode("utf-8")
    inventory_sha = hashlib.sha256(inventory_bytes).hexdigest()
    interpreter = _target_interpreter(conda, name)
    basis = {
        "runtime_type": "conda",
        "runtime_name": name,
        "environment_prefix": prefix.as_posix(),
        "interpreter": interpreter,
        "platform": {
            "host_system": platform.system(),
            "host_release": platform.release(),
            "host_machine": platform.machine(),
        },
        "package_inventory": {
            "algorithm": "SHA-256", "sha256": inventory_sha,
            "package_count": len(packages),
        },
    }
    attestation_sha = _json_hash(basis)
    inventory_relative = f"attestations/inventories/{inventory_sha}.json"
    attestation_relative = f"attestations/{attestation_sha}.json"
    value = {
        "attestation_version": ENVIRONMENT_ATTESTATION_VERSION,
        "captured_at": _now(),
        "attestation_sha256": attestation_sha,
        **basis,
        "package_inventory_source": inventory_relative,
        "evaluator_identity": evaluator_identity(),
    }
    if write:
        inventory_path = control / inventory_relative
        if not inventory_path.exists():
            atomic_write_text(inventory_path, inventory_bytes.decode("utf-8"))
        path = control / attestation_relative
        if path.exists():
            existing = _load_json(path)
            if existing.get("attestation_sha256") != attestation_sha:
                raise ExecutionAttestationError("content-addressed environment attestation is inconsistent")
            value = existing
        else:
            atomic_write_text(path, json.dumps(value, indent=2) + "\n")
    value["source"] = attestation_relative
    return value


def attest_environment(project: str, state_home: Path | None = None) -> dict[str, Any]:
    control, manifest = resolve_attached(project, state_home)
    return capture_environment_attestation(control, manifest, write=True)


def _copy_binary_content_addressed(control: Path, source: Path, directory: str) -> dict[str, Any]:
    digest = _sha256(source)
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "-", source.name)
    target = control / directory / f"{digest[:16]}-{safe_name}"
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
    return {
        "source": target.relative_to(control).as_posix(),
        "sha256": digest,
        "bytes": source.stat().st_size,
    }


def _artifact_state(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    stat = path.stat()
    return {"sha256": _sha256(path), "bytes": stat.st_size, "mtime_ns": stat.st_mtime_ns}


def _freeze_sha(control: Path) -> str:
    path = control / "freezes/SPEC_FREEZE.json"
    if not path.is_file():
        raise ExecutionAttestationError("specification freeze is missing")
    return _sha256(path)


def _compatible_evaluator(identity: dict[str, Any]) -> dict[str, Any]:
    return {
        key: identity.get(key)
        for key in ("airad_version", "package_sha256", "schema_version", "policy_version")
    }


def capture_execution(
    project: str,
    command: list[str],
    artifacts: list[tuple[str, Path]],
    state_home: Path | None = None,
) -> dict[str, Any]:
    if not command or not all(isinstance(item, str) and item for item in command):
        raise ExecutionAttestationError("execution command must be a non-empty argv list")
    control, manifest = resolve_attached(project, state_home)
    policy = load_repository_policy(control)
    if not policy.get("execution_receipts_required"):
        raise ExecutionAttestationError("execution receipts are not enabled for this attachment")
    source = manifest.get("source", {})
    if source.get("approval") != "APPROVED" or source.get("approved_scope_sha256") != scope_hash(source):
        raise ExecutionAttestationError("governed source scope must be approved and unchanged")
    if not _identity_matches(manifest.get("evaluator"), evaluator_identity()):
        raise ExecutionAttestationError("attachment evaluator must be rebound before execution capture")
    root = Path(manifest["project"]["root"]).resolve()
    assessment_before = assess_repository(manifest, control)
    if not assessment_before["acceptable"]:
        raise ExecutionAttestationError("target repository state is not acceptable under reviewed policy")
    declared = []
    for kind, raw_path in artifacts:
        path = raw_path.expanduser().resolve()
        try:
            path.relative_to(control.resolve())
        except ValueError as exc:
            raise ExecutionAttestationError("declared execution artifacts must be inside external control state") from exc
        try:
            path.relative_to(root)
        except ValueError:
            pass
        else:
            raise ExecutionAttestationError("declared execution artifacts must remain outside target source")
        path.parent.mkdir(parents=True, exist_ok=True)
        declared.append({"kind": kind, "path": path, "before": _artifact_state(path)})
    environment_before = capture_environment_attestation(control, manifest, write=True)
    source_before = snapshot_attached(manifest)
    target_commit_before = _repo(root).head.commit.hexsha
    conda = _conda_executable()
    invocation = [str(conda), "run", "-n", manifest["runtime"]["environment"], *command]
    started_at = _now()
    logs = control / "receipts/logs"
    logs.mkdir(parents=True, exist_ok=True)
    log_key = hashlib.sha256(json.dumps({"command": command, "started_at": started_at}).encode()).hexdigest()[:16]
    stdout_path = logs / f"{log_key}.stdout"
    stderr_path = logs / f"{log_key}.stderr"
    process_environment = os.environ.copy()
    process_environment["PYTHONDONTWRITEBYTECODE"] = "1"
    with stdout_path.open("wb") as stdout_stream, stderr_path.open("wb") as stderr_stream:
        completed = subprocess.run(
            invocation, cwd=root, env=process_environment,
            stdout=stdout_stream, stderr=stderr_stream, check=False,
        )
    ended_at = _now()
    environment_after = capture_environment_attestation(control, manifest, write=True)
    source_after = snapshot_attached(manifest)
    target_commit_after = _repo(root).head.commit.hexsha
    assessment_after = assess_repository(manifest, control)
    produced = []
    for item in declared:
        path = item["path"]
        after = _artifact_state(path)
        was_produced = after is not None and (
            item["before"] is None
            or after["mtime_ns"] != item["before"]["mtime_ns"]
            or after["sha256"] != item["before"]["sha256"]
            or after["bytes"] != item["before"]["bytes"]
        )
        record = {
            "kind": item["kind"],
            "declared_path": path.as_posix(),
            "produced_during_execution": was_produced,
        }
        if after is not None:
            record.update(_copy_binary_content_addressed(control, path, "receipts/artifacts"))
        produced.append(record)
    stdout = _copy_binary_content_addressed(control, stdout_path, "receipts/log-artifacts")
    stderr = _copy_binary_content_addressed(control, stderr_path, "receipts/log-artifacts")
    receipt = {
        "receipt_version": EXECUTION_RECEIPT_VERSION,
        "project_id": manifest["project"]["id"],
        "source_snapshot_before": source_before,
        "source_snapshot_after": source_after,
        "approved_scope_sha256": source["approved_scope_sha256"],
        "spec_freeze_sha256": _freeze_sha(control),
        "repository_policy_sha256": assessment_before["policy_sha256"],
        "target_commit_before": target_commit_before,
        "target_commit_after": target_commit_after,
        "command": command,
        "invocation": invocation,
        "working_directory": root.as_posix(),
        "runtime_type": manifest["runtime"]["type"],
        "runtime_name": manifest["runtime"]["environment"],
        "interpreter": environment_before["interpreter"],
        "started_at": started_at,
        "ended_at": ended_at,
        "exit_code": completed.returncode,
        "produced_artifacts": produced,
        "stdout": stdout,
        "stderr": stderr,
        "evaluator_identity": evaluator_identity(),
        "environment_attestation_before": {
            "attestation_sha256": environment_before["attestation_sha256"],
            "source": environment_before["source"],
            "source_sha256": _sha256(control / environment_before["source"]),
            "source_bytes": (control / environment_before["source"]).stat().st_size,
        },
        "environment_attestation_after": {
            "attestation_sha256": environment_after["attestation_sha256"],
            "source": environment_after["source"],
            "source_sha256": _sha256(control / environment_after["source"]),
            "source_bytes": (control / environment_after["source"]).stat().st_size,
        },
        "repository_state_before": assessment_before,
        "repository_state_after": assessment_after,
        "process_environment_overrides": {"PYTHONDONTWRITEBYTECODE": "1"},
    }
    receipt["execution_inputs_sha256"] = _json_hash({
        "project_id": receipt["project_id"],
        "source_snapshot": source_before,
        "approved_scope_sha256": receipt["approved_scope_sha256"],
        "spec_freeze_sha256": receipt["spec_freeze_sha256"],
        "repository_policy_sha256": receipt["repository_policy_sha256"],
        "target_commit": target_commit_before,
        "command": command,
        "working_directory": receipt["working_directory"],
        "runtime_type": receipt["runtime_type"],
        "runtime_name": receipt["runtime_name"],
        "environment_attestation_sha256": environment_before["attestation_sha256"],
        "evaluator": _compatible_evaluator(receipt["evaluator_identity"]),
    })
    receipt["execution_context_sha256"] = _json_hash({
        "execution_inputs_sha256": receipt["execution_inputs_sha256"],
        "produced_artifacts": [
            {key: item.get(key) for key in ("kind", "sha256", "bytes", "produced_during_execution")}
            for item in produced
        ],
        "exit_code": completed.returncode,
    })
    receipt["receipt_sha256"] = _json_hash(receipt)
    path = control / f"receipts/{receipt['receipt_sha256']}.json"
    atomic_write_text(path, json.dumps(receipt, indent=2) + "\n")
    receipt["source"] = path.relative_to(control).as_posix()
    return receipt


def _resolve_control_source(control: Path, source: str | Path) -> Path:
    raw = Path(source)
    path = raw.expanduser().resolve() if raw.is_absolute() else (control / raw).resolve()
    try:
        path.relative_to(control.resolve())
    except ValueError as exc:
        raise ExecutionAttestationError("receipt source must remain inside external control state") from exc
    if not path.is_file():
        raise ExecutionAttestationError(f"receipt source is missing: {path}")
    return path


def load_execution_receipt(control: Path, source: str | Path) -> tuple[Path, dict[str, Any]]:
    path = _resolve_control_source(control, source)
    receipt = _load_json(path)
    recorded = receipt.get("receipt_sha256") if isinstance(receipt, dict) else None
    unsigned = {key: value for key, value in receipt.items() if key != "receipt_sha256"}
    if not isinstance(recorded, str) or _json_hash(unsigned) != recorded:
        raise ExecutionAttestationError("execution receipt self-hash is missing or invalid")
    return path, receipt


def receipt_binding_for_junit(
    control: Path,
    manifest: dict[str, Any],
    receipt_source: str | Path,
    junit_source: Path,
) -> dict[str, Any]:
    path, receipt = load_execution_receipt(control, receipt_source)
    status, detail = validate_execution_receipt(control, manifest, receipt, check_current_environment=True)
    if status != "PASS":
        raise ExecutionAttestationError(f"execution receipt is not importable ({status}): {detail}")
    junit_source = junit_source.expanduser().resolve()
    junit_hash = _sha256(junit_source)
    matches = [
        item for item in receipt.get("produced_artifacts", [])
        if item.get("kind") == "junit" and item.get("sha256") == junit_hash
        and item.get("bytes") == junit_source.stat().st_size
    ]
    if len(matches) != 1 or not matches[0].get("produced_during_execution"):
        raise ExecutionAttestationError("JUnit source is not one produced artifact in the receipt")
    return {
        "source": path.relative_to(control).as_posix(),
        "source_sha256": _sha256(path),
        "source_bytes": path.stat().st_size,
        "receipt_sha256": receipt["receipt_sha256"],
        "execution_inputs_sha256": receipt["execution_inputs_sha256"],
        "execution_context_sha256": receipt["execution_context_sha256"],
        "environment_attestation_sha256": receipt["environment_attestation_before"]["attestation_sha256"],
    }


def _bound_file(control: Path, record: dict[str, Any]) -> tuple[bool, str]:
    try:
        path = _resolve_control_source(control, record.get("source", ""))
    except ExecutionAttestationError as exc:
        return False, str(exc)
    if _sha256(path) != record.get("source_sha256") or path.stat().st_size != record.get("source_bytes"):
        return False, "bound execution or attestation artifact content changed"
    return True, "bound artifact content hash matches"


def _attestation_file_valid(control: Path, binding: dict[str, Any]) -> tuple[bool, str]:
    ok, detail = _bound_file(control, binding)
    if not ok:
        return False, detail
    value = _load_json(control / binding["source"])
    basis = {
        key: value.get(key)
        for key in (
            "runtime_type", "runtime_name", "environment_prefix", "interpreter", "platform",
            "package_inventory",
        )
    }
    if _json_hash(basis) != binding.get("attestation_sha256"):
        return False, "environment attestation semantic hash is invalid"
    inventory = control / value.get("package_inventory_source", "")
    package_record = value.get("package_inventory", {})
    if not inventory.is_file() or _sha256(inventory) != package_record.get("sha256"):
        return False, "environment package inventory is missing or changed"
    return True, "environment attestation and package inventory hashes match"


def validate_execution_receipt(
    control: Path,
    manifest: dict[str, Any],
    receipt: dict[str, Any],
    check_current_environment: bool,
) -> tuple[str, str]:
    failures: list[str] = []
    if receipt.get("receipt_version") != EXECUTION_RECEIPT_VERSION:
        failures.append("receipt version is incompatible")
    if receipt.get("project_id") != manifest["project"]["id"]:
        failures.append("receipt project identity differs")
    command = receipt.get("command")
    if not isinstance(command, list) or not command or not all(isinstance(item, str) and item for item in command):
        failures.append("receipt exact command argv is missing")
    if not isinstance(receipt.get("exit_code"), int):
        failures.append("receipt exit status is missing")
    elif receipt["exit_code"] != 0:
        failures.append(f"execution exited with {receipt['exit_code']}")
    source = manifest["source"]
    current_snapshot = snapshot_attached(manifest)
    if receipt.get("source_snapshot_before") != receipt.get("source_snapshot_after"):
        failures.append("governed source changed during execution")
    if receipt.get("source_snapshot_before") != current_snapshot:
        failures.append("governed source differs from execution receipt")
    current_commit = _repo(Path(manifest["project"]["root"])).head.commit.hexsha
    if receipt.get("target_commit_before") != receipt.get("target_commit_after") or receipt.get("target_commit_before") != current_commit:
        failures.append("target Git commit differs from execution receipt")
    if receipt.get("approved_scope_sha256") != source.get("approved_scope_sha256"):
        failures.append("governed scope differs from execution receipt")
    if receipt.get("spec_freeze_sha256") != _freeze_sha(control):
        failures.append("specification freeze differs from execution receipt")
    if receipt.get("repository_policy_sha256") != repository_policy_sha256(control):
        failures.append("repository policy differs from execution receipt")
    if receipt.get("working_directory") != Path(manifest["project"]["root"]).resolve().as_posix():
        failures.append("execution working directory differs from attached root")
    if receipt.get("runtime_type") != manifest["runtime"].get("type") or receipt.get("runtime_name") != manifest["runtime"].get("environment"):
        failures.append("runtime declaration differs from execution receipt")
    if not _identity_matches(receipt.get("evaluator_identity"), evaluator_identity()):
        failures.append("execution evaluator identity is incompatible")
    before = receipt.get("environment_attestation_before", {})
    after = receipt.get("environment_attestation_after", {})
    before_ok, before_detail = _attestation_file_valid(control, before)
    after_ok, after_detail = _attestation_file_valid(control, after)
    if not before_ok:
        failures.append(before_detail)
    if not after_ok:
        failures.append(after_detail)
    if before.get("attestation_sha256") != after.get("attestation_sha256"):
        failures.append("environment changed during execution")
    for artifact in receipt.get("produced_artifacts", []):
        source_path = control / artifact.get("source", "")
        if (
            not artifact.get("produced_during_execution")
            or not source_path.is_file()
            or _sha256(source_path) != artifact.get("sha256")
            or source_path.stat().st_size != artifact.get("bytes")
        ):
            failures.append(f"produced artifact is missing, changed, or unproven: {artifact.get('kind')}")
    for state_name in ("repository_state_before", "repository_state_after"):
        state = receipt.get(state_name, {})
        if not state.get("acceptable"):
            failures.append(f"{state_name} was not acceptable")
    if failures:
        return "FAIL", "; ".join(dict.fromkeys(failures))
    if check_current_environment:
        try:
            current = capture_environment_attestation(control, manifest, write=False)
        except EnvironmentUnavailableError as exc:
            return "UNABLE_TO_EVALUATE", str(exc)
        if current["attestation_sha256"] != before.get("attestation_sha256"):
            return "FAIL", "current target environment differs from the execution attestation"
    return "PASS", (
        f"receipt {receipt.get('receipt_sha256')} binds command, exit=0, source, specification, "
        "repository policy, environment, evaluator, and produced artifacts"
    )


def validate_bound_execution(
    control: Path, manifest: dict[str, Any], test_record: dict[str, Any] | None,
) -> tuple[str, str]:
    if not isinstance(test_record, dict):
        return "FAIL", "test evidence is missing"
    binding = test_record.get("execution_receipt")
    if not isinstance(binding, dict):
        return "UNABLE_TO_EVALUATE", "test evidence has no execution receipt binding"
    ok, detail = _bound_file(control, binding)
    if not ok:
        return "FAIL", detail
    try:
        _, receipt = load_execution_receipt(control, binding["source"])
    except ExecutionAttestationError as exc:
        return "FAIL", str(exc)
    if receipt.get("receipt_sha256") != binding.get("receipt_sha256"):
        return "FAIL", "evidence references a different receipt semantic identity"
    return validate_execution_receipt(control, manifest, receipt, check_current_environment=True)
