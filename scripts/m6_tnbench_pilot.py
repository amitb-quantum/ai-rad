"""Run the M6 heterogeneous-repository adversarial matrix on tnbench scratch state."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, datetime
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Callable, Iterator

import yaml

from airad.attached import attach_project, evaluate_attached_gate, resolve_attached
from airad.execution import load_execution_receipt
from airad.storage import atomic_write_text


TARGET = Path("/home/manager/tnbench-airad-pilot")
REAL_TARGET = Path("/home/manager/tnbench")
STATE = Path("/home/manager/.local/state/airad-m6-tnbench-pilot")
PROJECT = "tnbench"
PROJECT_ID = "tnbench-58ff3a1d9f21"
CONTROL = STATE / "attached" / PROJECT_ID
RESULT_PATH = Path("/home/manager/ai-rad/provenance/M6_PILOT_SCENARIOS.json")


def _git(root: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", "-C", str(root), *arguments], check=True, capture_output=True, text=True,
    ).stdout.strip()


def _gate() -> dict:
    return evaluate_attached_gate(PROJECT, STATE, write=False)


def _blockers(result: dict) -> list[str]:
    return [
        f"{check['name']}={check['status']}" for check in result["checks"]
        if check["status"] != "PASS"
    ]


@contextmanager
def restored_state(cleanup: Callable[[], None] | None = None) -> Iterator[None]:
    with tempfile.TemporaryDirectory(prefix="airad-m6-state-backup-") as temporary:
        backup = Path(temporary) / "state"
        shutil.copytree(STATE, backup)
        try:
            yield
        finally:
            if cleanup is not None:
                cleanup()
            shutil.rmtree(STATE)
            shutil.copytree(backup, STATE)


def _decision_case(name: str, expected: str, mutation, cleanup=None) -> dict:
    before = _gate()
    if before["decision"] != "ALLOW":
        raise RuntimeError(f"control state is not ALLOW before {name}: {_blockers(before)}")
    with restored_state(cleanup):
        mutation()
        result = _gate()
    return {
        "name": name,
        "expected": expected,
        "actual": result["decision"],
        "passed": result["decision"] == expected,
        "blocking_checks": _blockers(result),
    }


def _manifest_mutation(mutator) -> None:
    path = CONTROL / "manifest.yaml"
    manifest = yaml.safe_load(path.read_text(encoding="utf-8"))
    mutator(manifest)
    path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")


def _receipt() -> tuple[Path, dict]:
    evidence = json.loads((CONTROL / "evidence/EVIDENCE.json").read_text(encoding="utf-8"))
    binding = evidence["test_results"]["execution_receipt"]
    return load_execution_receipt(CONTROL, binding["source"])


def _source_change() -> None:
    path = TARGET / "scripts/verify_floquet_geometry.py"
    path.write_text(path.read_text(encoding="utf-8") + "\n# M6 source drift\n", encoding="utf-8")


def _restore_source() -> None:
    subprocess.run(
        ["git", "-C", str(TARGET), "checkout-index", "--force", "--", "scripts/verify_floquet_geometry.py"],
        check=True,
    )


def _environment_change() -> None:
    _manifest_mutation(lambda manifest: manifest["runtime"].update({"environment": "ai-rad"}))


def _artifact_substitution() -> None:
    _, receipt = _receipt()
    artifact = next(item for item in receipt["produced_artifacts"] if item["kind"] == "junit")
    (CONTROL / artifact["source"]).write_text(
        "<testsuite tests='4' failures='4' errors='0'/>", encoding="utf-8",
    )


def _receipt_mutation() -> None:
    path, _ = _receipt()
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")


def _scope_change() -> None:
    _manifest_mutation(
        lambda manifest: manifest["source"]["governed_paths"].append("future-experiment/**")
    )


def _unknown_tracked() -> None:
    path = TARGET / "scripts/m6_unknown_impl.py"
    path.write_text("raise RuntimeError('unknown implementation')\n", encoding="utf-8")
    _git(TARGET, "add", "scripts/m6_unknown_impl.py")


def _cleanup_unknown_tracked() -> None:
    subprocess.run(
        ["git", "-C", str(TARGET), "update-index", "--force-remove", "--", "scripts/m6_unknown_impl.py"],
        check=True,
    )
    (TARGET / "scripts/m6_unknown_impl.py").unlink(missing_ok=True)


def _unknown_untracked() -> None:
    (TARGET / "M6_UNKNOWN.txt").write_text("unknown\n", encoding="utf-8")


def _cleanup_unknown_untracked() -> None:
    (TARGET / "M6_UNKNOWN.txt").unlink(missing_ok=True)


def _missing_environment() -> None:
    _manifest_mutation(
        lambda manifest: manifest["runtime"].update({"environment": "airad-m6-definitely-missing"})
    )


def repeated_evaluation() -> dict:
    first = _gate()
    second = _gate()
    first_semantics = [(item["name"], item["status"], item["detail"]) for item in first["checks"]]
    second_semantics = [(item["name"], item["status"], item["detail"]) for item in second["checks"]]
    passed = first["decision"] == second["decision"] == "ALLOW" and first_semantics == second_semantics
    return {
        "name": "repeated unchanged evaluation",
        "expected": "SEMANTICALLY_DETERMINISTIC_ALLOW",
        "actual": "SEMANTICALLY_DETERMINISTIC_ALLOW" if passed else "SEMANTIC_DIVERGENCE",
        "passed": passed,
        "blocking_checks": _blockers(second),
    }


def relocation() -> dict:
    baseline = _gate()
    if baseline["decision"] != "ALLOW":
        raise RuntimeError("control state is not ALLOW before relocation")
    with restored_state(), tempfile.TemporaryDirectory(prefix="airad-m6-relocated-") as temporary:
        relocated = Path(temporary) / "tnbench"
        shutil.copytree(TARGET, relocated, symlinks=True)
        _, manifest, created = attach_project(relocated, "tn", "tnbench", STATE, relocate=True)
        result = _gate()
        passed = (
            created is False
            and manifest["project"]["id"] == PROJECT_ID
            and Path(manifest["project"]["root"]) == relocated
            and result["decision"] == "DENY"
            and "execution_receipt=FAIL" in _blockers(result)
        )
    return {
        "name": "explicit repository relocation",
        "expected": "STABLE_IDENTITY_EXPLICIT_RELOCATION_STALES_OLD_RECEIPT",
        "actual": (
            "STABLE_IDENTITY_EXPLICIT_RELOCATION_STALES_OLD_RECEIPT"
            if passed else "RELOCATION_SEMANTICS_MISMATCH"
        ),
        "passed": passed,
        "blocking_checks": _blockers(result),
    }


def _dirty_submodule() -> None:
    path = TARGET / "instances/qat/README.md"
    path.write_text(path.read_text(encoding="utf-8") + "\nM6 dirty submodule sentinel\n", encoding="utf-8")


def _cleanup_submodule() -> None:
    subprocess.run(
        ["git", "-C", str(TARGET / "instances/qat"), "checkout-index", "--force", "--", "README.md"],
        check=True,
    )


def main() -> None:
    baseline = _gate()
    if baseline["decision"] != "ALLOW":
        raise SystemExit(f"M6 scratch baseline must ALLOW: {_blockers(baseline)}")
    real_status_before = _git(REAL_TARGET, "status", "--porcelain=v1", "--untracked-files=all")
    real_submodule_status_before = _git(
        REAL_TARGET / "instances/qat", "status", "--porcelain=v1", "--untracked-files=all"
    )
    _, baseline_receipt = _receipt()
    scenarios = [{
        "name": "clean baseline",
        "expected": "ALLOW",
        "actual": baseline["decision"],
        "passed": baseline["decision"] == "ALLOW",
        "blocking_checks": _blockers(baseline),
    }]
    scenarios.extend([
        _decision_case("source changed after receipt", "DENY", _source_change, _restore_source),
        _decision_case("environment attestation changed", "DENY", _environment_change),
        _decision_case("test artifact substituted", "DENY", _artifact_substitution),
        _decision_case("receipt mutated", "DENY", _receipt_mutation),
        _decision_case("governed scope changed", "DENY", _scope_change),
        _decision_case("unknown tracked implementation file", "DENY", _unknown_tracked, _cleanup_unknown_tracked),
        _decision_case("unknown untracked file", "DENY", _unknown_untracked, _cleanup_unknown_untracked),
        _decision_case("missing native environment", "DENY", _missing_environment),
        repeated_evaluation(),
        relocation(),
        _decision_case("dirty pinned QAT submodule", "DENY", _dirty_submodule, _cleanup_submodule),
    ])
    missing = next(item for item in scenarios if item["name"] == "missing native environment")
    missing["unable_to_evaluate_observed"] = "target_runtime=UNABLE_TO_EVALUATE" in missing["blocking_checks"]
    submodule = next(item for item in scenarios if item["name"] == "dirty pinned QAT submodule")
    submodule["project_specific_check_observed"] = (
        "repository_link_submodule_semantics=FAIL" in submodule["blocking_checks"]
    )
    result = {
        "schema_version": "1.0",
        "captured_at": datetime.now(UTC).isoformat(),
        "selected_project": "tnbench",
        "project_id": PROJECT_ID,
        "ai_rad_sha": _git(Path("/home/manager/ai-rad"), "rev-parse", "HEAD"),
        "target_sha": _git(TARGET, "rev-parse", "HEAD"),
        "upstream_submodule_sha": _git(TARGET / "instances/qat", "rev-parse", "HEAD"),
        "environment_attestation_sha256": baseline_receipt["environment_attestation_before"]["attestation_sha256"],
        "baseline_receipt_sha256": baseline_receipt["receipt_sha256"],
        "scenarios": scenarios,
        "false_allow_count": sum(
            item["expected"] == "DENY" and item["actual"] == "ALLOW" for item in scenarios
        ),
        "false_deny_count": sum(
            item["expected"] == "ALLOW" and item["actual"] == "DENY" for item in scenarios
        ),
        "semantic_mismatch_count": sum(not item["passed"] for item in scenarios),
        "scratch_clean_after": _git(TARGET, "status", "--porcelain=v1", "--untracked-files=all") == "",
        "scratch_submodule_clean_after": _git(
            TARGET / "instances/qat", "status", "--porcelain=v1", "--untracked-files=all"
        ) == "",
        "real_target_status_unchanged": _git(
            REAL_TARGET, "status", "--porcelain=v1", "--untracked-files=all"
        ) == real_status_before,
        "real_submodule_status_unchanged": _git(
            REAL_TARGET / "instances/qat", "status", "--porcelain=v1", "--untracked-files=all"
        ) == real_submodule_status_before,
    }
    atomic_write_text(RESULT_PATH, json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    if result["semantic_mismatch_count"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
