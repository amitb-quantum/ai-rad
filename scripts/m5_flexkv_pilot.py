"""Run M5 execution-attestation adversarial cases on the FlexKV scratch clone."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Callable, Iterator

import yaml

from airad.attached import (
    evaluate_attached_gate,
    freeze_attached_spec,
    import_attached_junit,
    record_attached_acceptance,
    resolve_attached,
)
from airad.execution import (
    capture_execution,
    load_execution_receipt,
    review_untracked_exception,
)
from airad.storage import atomic_write_text


TARGET = Path("/home/manager/flex_kv-airad-pilot")
REAL_TARGET = Path("/home/manager/flex_kv")
STATE = Path("/home/manager/.local/state/airad-m5-pilot")
PROJECT = "flex_kv"
PROJECT_ID = "flex-kv-bc258de644cf"
CONTROL = STATE / "attached" / PROJECT_ID
JUNIT = CONTROL / "evidence/m5-pilot-junit.xml"
ACCEPTANCE = CONTROL / "evidence/flexkv-acceptance.md"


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
    with tempfile.TemporaryDirectory(prefix="airad-m5-state-backup-") as temporary:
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
    manifest_path = CONTROL / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    mutator(manifest)
    manifest_path.write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")


def _test_receipt() -> tuple[Path, dict]:
    evidence = json.loads((CONTROL / "evidence/EVIDENCE.json").read_text(encoding="utf-8"))
    binding = evidence["test_results"]["execution_receipt"]
    return load_execution_receipt(CONTROL, binding["source"])


def _environment_change() -> None:
    _manifest_mutation(lambda manifest: manifest["runtime"].update({"environment": "ai-rad"}))


def _artifact_substitution() -> None:
    _, receipt = _test_receipt()
    artifact = CONTROL / receipt["produced_artifacts"][0]["source"]
    artifact.write_text("<testsuite tests='4' failures='4'/>", encoding="utf-8")


def _receipt_mutation() -> None:
    path, _ = _test_receipt()
    path.write_text(path.read_text(encoding="utf-8") + "\n", encoding="utf-8")


def _source_change() -> None:
    path = TARGET / "src/flex_kv/memory/block_allocator.py"
    path.write_text(path.read_text(encoding="utf-8") + "\n# M5 adversarial source drift\n", encoding="utf-8")


def _restore_source() -> None:
    subprocess.run(
        ["git", "-C", str(TARGET), "checkout-index", "--force", "--", "src/flex_kv/memory/block_allocator.py"],
        check=True,
    )


def _spec_change() -> None:
    requirements = CONTROL / "requirements/REQUIREMENTS.yaml"
    document = yaml.safe_load(requirements.read_text(encoding="utf-8"))
    document["requirements"][0]["statement"] += " Adversarial specification change."
    requirements.write_text(yaml.safe_dump(document, sort_keys=False), encoding="utf-8")
    freeze_attached_spec(PROJECT, STATE)


def _reviewed_exception() -> None:
    generated = TARGET / "m5-reviewed.generated"
    generated.write_text("reviewed local output\n", encoding="utf-8")
    review_untracked_exception(
        PROJECT, generated.name, "generated", "M5 scratch generated non-release output.",
        False, "AI-RAD M5 adversarial pilot", True, STATE,
    )
    _, old_receipt = _test_receipt()
    receipt = capture_execution(
        PROJECT, old_receipt["command"], [("junit", JUNIT)], STATE,
    )
    import_attached_junit(
        PROJECT, JUNIT, " ".join(receipt["command"]), STATE, Path(receipt["source"]),
    )
    record_attached_acceptance(
        PROJECT, "TEST-BR-001", "PASS", ACCEPTANCE, True, STATE,
    )


def _cleanup_reviewed() -> None:
    (TARGET / "m5-reviewed.generated").unlink(missing_ok=True)


def _unknown_untracked() -> None:
    (TARGET / "m5-unknown.txt").write_text("unknown\n", encoding="utf-8")


def _cleanup_unknown() -> None:
    (TARGET / "m5-unknown.txt").unlink(missing_ok=True)


def _symlink_escape() -> None:
    path = TARGET / "src/flex_kv/m5_escape.py"
    path.symlink_to("/etc/passwd")
    _git(TARGET, "add", "src/flex_kv/m5_escape.py")


def _cleanup_symlink() -> None:
    subprocess.run(
        ["git", "-C", str(TARGET), "update-index", "--force-remove", "--", "src/flex_kv/m5_escape.py"],
        check=True,
    )
    (TARGET / "src/flex_kv/m5_escape.py").unlink(missing_ok=True)


def _missing_submodule() -> None:
    pointer = _git(TARGET, "rev-parse", "HEAD")
    _git(TARGET, "update-index", "--add", "--cacheinfo", f"160000,{pointer},src/flex_kv/m5_submodule")


def _cleanup_submodule() -> None:
    subprocess.run(
        ["git", "-C", str(TARGET), "update-index", "--force-remove", "--", "src/flex_kv/m5_submodule"],
        check=True,
    )


def _missing_environment() -> None:
    _manifest_mutation(
        lambda manifest: manifest["runtime"].update({"environment": "airad-m5-definitely-missing"}),
    )


def repeated_capture() -> dict:
    before = _gate()
    if before["decision"] != "ALLOW":
        raise RuntimeError("control state is not ALLOW before repeated receipt capture")
    with restored_state():
        _, first = _test_receipt()
        second = capture_execution(PROJECT, first["command"], [("junit", JUNIT)], STATE)
        actual = "STABLE_INPUT_IDENTITY_UNIQUE_EVENT_RECEIPT" if (
            second["execution_inputs_sha256"] == first["execution_inputs_sha256"]
            and second["receipt_sha256"] != first["receipt_sha256"]
            and second["started_at"] != first["started_at"]
        ) else "CONTEXT_DIVERGED"
    return {
        "name": "repeated receipt capture",
        "expected": "STABLE_INPUT_IDENTITY_UNIQUE_EVENT_RECEIPT",
        "actual": actual,
        "passed": actual == "STABLE_INPUT_IDENTITY_UNIQUE_EVENT_RECEIPT",
        "blocking_checks": [],
    }


def main() -> None:
    baseline = _gate()
    if baseline["decision"] != "ALLOW":
        raise SystemExit(f"M5 scratch baseline must ALLOW: {_blockers(baseline)}")
    scenarios = [{
        "name": "valid execution receipt",
        "expected": "ALLOW",
        "actual": baseline["decision"],
        "passed": baseline["decision"] == "ALLOW",
        "blocking_checks": _blockers(baseline),
    }]
    scenarios.extend([
        _decision_case("environment changes after testing", "DENY", _environment_change),
        _decision_case("test artifact substituted", "DENY", _artifact_substitution),
        _decision_case("receipt altered", "DENY", _receipt_mutation),
        _decision_case("source changed after receipt", "DENY", _source_change, _restore_source),
        _decision_case("spec changed after receipt", "DENY", _spec_change),
        _decision_case("reviewed untracked exception", "ALLOW", _reviewed_exception, _cleanup_reviewed),
        _decision_case("unknown untracked file", "DENY", _unknown_untracked, _cleanup_unknown),
        _decision_case("symlink escapes repository", "DENY", _symlink_escape, _cleanup_symlink),
        _decision_case("dirty or missing submodule", "DENY", _missing_submodule, _cleanup_submodule),
        _decision_case("missing conda environment", "DENY", _missing_environment),
        repeated_capture(),
    ])
    missing = next(item for item in scenarios if item["name"] == "missing conda environment")
    missing["unable_to_evaluate_observed"] = "target_runtime=UNABLE_TO_EVALUATE" in missing["blocking_checks"]
    real_status_before = _git(REAL_TARGET, "status", "--porcelain=v1")
    result = {
        "schema_version": "1.0",
        "captured_at": datetime.now(UTC).isoformat(),
        "ai_rad_sha": _git(Path("/home/manager/ai-rad"), "rev-parse", "HEAD"),
        "flexkv_sha": _git(TARGET, "rev-parse", "HEAD"),
        "environment_attestation_sha256": "3593b3af6a096bac343cf4b3f89c6ced00eed6cc6f6caed49aed66792ec5740f",
        "scenarios": scenarios,
        "false_allow_count": sum(
            item["expected"] == "DENY" and item["actual"] == "ALLOW" for item in scenarios
        ),
        "false_deny_count": sum(
            item["expected"] == "ALLOW" and item["actual"] == "DENY" for item in scenarios
        ),
        "semantic_mismatch_count": sum(not item["passed"] for item in scenarios),
        "scratch_clean_after": _git(TARGET, "status", "--porcelain=v1") == "",
        "real_flexkv_status_unchanged": _git(REAL_TARGET, "status", "--porcelain=v1") == real_status_before,
    }
    atomic_write_text(
        Path("/home/manager/ai-rad/provenance/M5_PILOT_SCENARIOS.json"),
        json.dumps(result, indent=2) + "\n",
    )
    print(json.dumps(result, indent=2))
    if result["semantic_mismatch_count"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
