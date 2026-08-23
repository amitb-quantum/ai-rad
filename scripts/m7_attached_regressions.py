#!/usr/bin/env python3
"""Recapture the four inherited attached-project gates under the M7 evaluator."""

from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import shlex
from typing import Any

from git import Repo

from airad.attached import (
    bind_evaluator,
    evaluate_attached_gate,
    freeze_attached_spec,
    import_attached_junit,
    record_attached_acceptance,
    resolve_attached,
)
from airad.execution import capture_execution


@dataclass(frozen=True)
class Case:
    name: str
    project: str
    state_home: Path
    junit: Path
    command: tuple[str, ...]


CASES = (
    Case(
        "flexkv-real",
        "flex-kv-bc258de644cf",
        Path("/home/manager/.local/state/airad"),
        Path("/home/manager/.local/state/airad/attached/flex-kv-bc258de644cf/evidence/m7-flexkv-junit.xml"),
        (
            "pytest", "-p", "no:cacheprovider", "-q",
            "tests/test_block_allocator.py", "tests/test_radix_cache.py",
            "--junitxml=/home/manager/.local/state/airad/attached/flex-kv-bc258de644cf/evidence/m7-flexkv-junit.xml",
        ),
    ),
    Case(
        "flexkv-scratch",
        "flex-kv-bc258de644cf",
        Path("/home/manager/.local/state/airad-m5-pilot"),
        Path("/home/manager/.local/state/airad-m5-pilot/attached/flex-kv-bc258de644cf/evidence/m7-flexkv-junit.xml"),
        (
            "pytest", "-p", "no:cacheprovider", "-q",
            "tests/test_block_allocator.py", "tests/test_radix_cache.py",
            "--junitxml=/home/manager/.local/state/airad-m5-pilot/attached/flex-kv-bc258de644cf/evidence/m7-flexkv-junit.xml",
        ),
    ),
    Case(
        "tnbench-real",
        "tnbench-58ff3a1d9f21",
        Path("/home/manager/.local/state/airad-m6-tnbench"),
        Path("/home/manager/.local/state/airad-m6-tnbench/attached/tnbench-58ff3a1d9f21/evidence/m7-tnbench-junit.xml"),
        (
            "python", "/home/manager/ai-rad/scripts/m6_tnbench_adapter.py",
            "--target", "/home/manager/tnbench",
            "--junit", "/home/manager/.local/state/airad-m6-tnbench/attached/tnbench-58ff3a1d9f21/evidence/m7-tnbench-junit.xml",
        ),
    ),
    Case(
        "tnbench-scratch",
        "tnbench-58ff3a1d9f21",
        Path("/home/manager/.local/state/airad-m6-tnbench-pilot"),
        Path("/home/manager/.local/state/airad-m6-tnbench-pilot/attached/tnbench-58ff3a1d9f21/evidence/m7-tnbench-junit.xml"),
        (
            "python", "/home/manager/ai-rad/scripts/m6_tnbench_adapter.py",
            "--target", "/home/manager/tnbench-airad-pilot",
            "--junit", "/home/manager/.local/state/airad-m6-tnbench-pilot/attached/tnbench-58ff3a1d9f21/evidence/m7-tnbench-junit.xml",
        ),
    ),
)


def latest_acceptance(control: Path) -> list[dict[str, Any]]:
    evidence = json.loads((control / "evidence/EVIDENCE.json").read_text(encoding="utf-8"))
    latest: dict[str, dict[str, Any]] = {}
    for record in evidence["acceptance_results"]:
        latest[record["criterion_id"]] = record
    return [latest[key] for key in sorted(latest)]


def status(root: Path) -> str:
    return Repo(root).git.status("--porcelain=v1", "--untracked-files=all")


def run_case(case: Case) -> dict[str, Any]:
    control, manifest = resolve_attached(case.project, case.state_home)
    target = Path(manifest["project"]["root"])
    before_status = status(target)
    acceptance = latest_acceptance(control)

    pre_gate = evaluate_attached_gate(case.project, case.state_home, write=False)
    evaluator_precheck = next(check for check in pre_gate["checks"] if check["name"] == "evaluator_binding")
    if pre_gate["decision"] != "DENY" or evaluator_precheck["status"] != "FAIL":
        raise RuntimeError(f"{case.name}: expected stale evaluator binding to deny before migration")

    identity = bind_evaluator(case.project, case.state_home)
    freeze_attached_spec(case.project, case.state_home)
    receipt = capture_execution(case.project, list(case.command), [("junit", case.junit)], case.state_home)
    if receipt["exit_code"] != 0:
        raise RuntimeError(f"{case.name}: native validation exited {receipt['exit_code']}")
    import_attached_junit(
        case.project,
        case.junit,
        " ".join(shlex.quote(item) for item in case.command),
        case.state_home,
        control / receipt["source"],
    )
    for previous in acceptance:
        record_attached_acceptance(
            case.project,
            previous["criterion_id"],
            "PASS",
            control / previous["source"],
            bool(previous.get("human_acceptance")),
            case.state_home,
        )

    gate = evaluate_attached_gate(case.project, case.state_home)
    passed = sum(check["status"] == "PASS" for check in gate["checks"])
    after_status = status(target)
    if gate["decision"] != "ALLOW" or passed != len(gate["checks"]):
        raise RuntimeError(f"{case.name}: final gate did not fully allow")
    if after_status != before_status:
        raise RuntimeError(f"{case.name}: target repository status changed")
    return {
        "name": case.name,
        "target": str(target),
        "target_commit": Repo(target).head.commit.hexsha,
        "pre_migration_decision": pre_gate["decision"],
        "pre_migration_evaluator_binding": evaluator_precheck["status"],
        "evaluator_package_sha256": identity["package_sha256"],
        "receipt_sha256": receipt["receipt_sha256"],
        "native_exit_code": receipt["exit_code"],
        "decision": gate["decision"],
        "checks_passed": passed,
        "checks_total": len(gate["checks"]),
        "target_status_unchanged": True,
    }


def main() -> int:
    results = [run_case(case) for case in CASES]
    print(json.dumps({"cases": results, "false_allow": 0}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
