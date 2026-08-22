"""Run M4 attached-project adversarial scenarios on disposable FlexKV clones."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, datetime
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from typing import Iterator

import yaml

from airad.attached import (
    AttachedProjectError,
    attach_project,
    evaluate_attached_gate,
    list_attached,
    resolve_attached,
)
from airad.storage import atomic_write_text


SCRATCH = Path("/home/manager/flex_kv-airad-pilot")
BASE_STATE = Path("/home/manager/.local/state/airad-m4-pilot")
PROJECT = "flex_kv"
ORIGIN = "https://github.com/amitb-gpu/flex_kv.git"


def _git(root: Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(root), *arguments], check=True, capture_output=True, text=True,
    )
    return completed.stdout.strip()


@contextmanager
def scenario_context() -> Iterator[tuple[Path, Path]]:
    with tempfile.TemporaryDirectory(prefix="airad-m4-flexkv-") as temporary:
        temporary_path = Path(temporary)
        target = temporary_path / "flex_kv"
        state = temporary_path / "state"
        subprocess.run(
            ["git", "clone", "--quiet", "--no-hardlinks", str(SCRATCH), str(target)], check=True,
        )
        _git(target, "remote", "set-url", "origin", ORIGIN)
        _git(target, "config", "user.name", "AI-RAD Pilot")
        _git(target, "config", "user.email", "airad-pilot@example.invalid")
        shutil.copytree(BASE_STATE, state)
        attach_project(target, "flexkv", PROJECT, state, relocate=True)
        yield target, state


def _gate(state: Path) -> tuple[str, list[str]]:
    result = evaluate_attached_gate(PROJECT, state, write=False)
    blockers = [
        f"{check['name']}={check['status']}" for check in result["checks"]
        if check["status"] != "PASS"
    ]
    return result["decision"], blockers


def _decision_scenario(name: str, expected: str, mutation) -> dict:
    with scenario_context() as (target, state):
        before, _ = _gate(state)
        mutation(target, state)
        actual, blockers = _gate(state)
        return {
            "name": name,
            "control_before": before,
            "expected": expected,
            "actual": actual,
            "passed": actual == expected,
            "blocking_checks": blockers,
        }


def _source_changed(target: Path, _state: Path) -> None:
    path = target / "src/flex_kv/memory/block_allocator.py"
    path.write_text(path.read_text(encoding="utf-8") + "\n# adversarial source drift\n", encoding="utf-8")


def _evidence_changed(_target: Path, state: Path) -> None:
    control, _ = resolve_attached(PROJECT, state)
    evidence = json.loads((control / "evidence/EVIDENCE.json").read_text(encoding="utf-8"))
    source = control / evidence["test_results"]["source"]
    source.write_text(source.read_text(encoding="utf-8") + "\n<!-- adversarial drift -->\n", encoding="utf-8")


def _dirty_tree(target: Path, _state: Path) -> None:
    (target / "adversarial-untracked.txt").write_text("dirty\n", encoding="utf-8")


def _evaluator_mismatch(_target: Path, state: Path) -> None:
    control, manifest = resolve_attached(PROJECT, state)
    manifest["evaluator"]["package_sha256"] = "0" * 64
    (control / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")


def _scope_changed(_target: Path, state: Path) -> None:
    control, manifest = resolve_attached(PROJECT, state)
    manifest["source"]["governed_paths"].append("plugins/**")
    (control / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")


def _ungoverned_tracked(target: Path, _state: Path) -> None:
    (target / "plugin.py").write_text("ENABLED = True\n", encoding="utf-8")
    _git(target, "add", "plugin.py")
    _git(target, "commit", "--quiet", "-m", "adversarial ungoverned implementation")


def _missing_runtime(_target: Path, state: Path) -> None:
    control, manifest = resolve_attached(PROJECT, state)
    manifest["runtime"]["environment"] = "airad-m4-definitely-missing"
    (control / "manifest.yaml").write_text(yaml.safe_dump(manifest, sort_keys=False), encoding="utf-8")


def repeated_attachment() -> dict:
    control, first = resolve_attached(PROJECT, BASE_STATE)
    repeated_control, repeated, created = attach_project(SCRATCH, "flexkv", PROJECT, BASE_STATE)
    actual = "IDEMPOTENT" if (
        not created
        and repeated_control == control
        and repeated["project"]["id"] == first["project"]["id"]
        and len(list_attached(BASE_STATE)) == 1
    ) else "DIVERGENT"
    return {
        "name": "repeated attachment",
        "expected": "IDEMPOTENT",
        "actual": actual,
        "passed": actual == "IDEMPOTENT",
        "blocking_checks": [],
    }


def moved_repository() -> dict:
    with tempfile.TemporaryDirectory(prefix="airad-m4-moved-") as temporary:
        temporary_path = Path(temporary)
        target = temporary_path / "renamed-checkout"
        state = temporary_path / "state"
        subprocess.run(
            ["git", "clone", "--quiet", "--no-hardlinks", str(SCRATCH), str(target)], check=True,
        )
        _git(target, "remote", "set-url", "origin", ORIGIN)
        shutil.copytree(BASE_STATE, state)
        refused_without_relocation = False
        try:
            attach_project(target, "flexkv", "renamed display", state)
        except AttachedProjectError as exc:
            refused_without_relocation = "--relocate" in str(exc)
        control, manifest, created = attach_project(
            target, "flexkv", "renamed display", state, relocate=True,
        )
        actual = "STABLE_ID_WITH_EXPLICIT_RELOCATION" if (
            refused_without_relocation
            and not created
            and manifest["project"]["id"] == "flex-kv-bc258de644cf"
            and len(list_attached(state)) == 1
            and control.name == "flex-kv-bc258de644cf"
        ) else "IDENTITY_FAILURE"
        return {
            "name": "repository moved or path changed",
            "expected": "STABLE_ID_WITH_EXPLICIT_RELOCATION",
            "actual": actual,
            "passed": actual == "STABLE_ID_WITH_EXPLICIT_RELOCATION",
            "blocking_checks": [],
        }


def main() -> None:
    if not SCRATCH.is_dir() or not BASE_STATE.is_dir():
        raise SystemExit("scratch clone and positive pilot state must exist")
    clean_decision, clean_blockers = _gate(BASE_STATE)
    scenarios = [{
        "name": "clean source and valid test evidence",
        "expected": "ALLOW",
        "actual": clean_decision,
        "passed": clean_decision == "ALLOW",
        "blocking_checks": clean_blockers,
    }]
    scenarios.extend([
        _decision_scenario("source changed after testing", "DENY", _source_changed),
        _decision_scenario("evidence changed after capture", "DENY", _evidence_changed),
        _decision_scenario("target Git tree dirty", "DENY", _dirty_tree),
        _decision_scenario("evaluator mismatch", "DENY", _evaluator_mismatch),
        _decision_scenario("governed scope changed", "DENY", _scope_changed),
        _decision_scenario("ungoverned tracked implementation file", "DENY", _ungoverned_tracked),
        _decision_scenario("missing target environment", "DENY", _missing_runtime),
        repeated_attachment(),
        moved_repository(),
    ])
    missing_runtime = next(item for item in scenarios if item["name"] == "missing target environment")
    missing_runtime["unable_to_evaluate_observed"] = "target_runtime=UNABLE_TO_EVALUATE" in missing_runtime["blocking_checks"]
    result = {
        "schema_version": "1.0",
        "captured_at": datetime.now(UTC).isoformat(),
        "ai_rad_sha": _git(Path("/home/manager/ai-rad"), "rev-parse", "HEAD"),
        "flexkv_scratch_sha": _git(SCRATCH, "rev-parse", "HEAD"),
        "flexkv_scratch_clean_after": _git(SCRATCH, "status", "--porcelain") == "",
        "scenarios": scenarios,
        "false_allow_count": sum(
            item["expected"] == "DENY" and item["actual"] == "ALLOW" for item in scenarios
        ),
        "false_deny_count": sum(
            item["expected"] == "ALLOW" and item["actual"] == "DENY" for item in scenarios
        ),
        "semantic_mismatch_count": sum(not item["passed"] for item in scenarios),
    }
    output = Path("/home/manager/ai-rad/provenance/M4_PILOT_SCENARIOS.json")
    atomic_write_text(output, json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    if result["semantic_mismatch_count"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
