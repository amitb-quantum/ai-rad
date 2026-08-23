"""Run tnbench's bounded native verifier and emit a receipt-ready JUnit result."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET


EXPECTED_TARGET_SHA = "473fad49ee5604c8da61087a3ee85c6d4d094318"
EXPECTED_UPSTREAM_SHA = "29bf4d07fa3a16c8d280e717780633299da84c27"


def _run(arguments: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(arguments, cwd=cwd, capture_output=True, text=True, check=False)


def _git(root: Path, *arguments: str) -> str:
    completed = _run(["git", "-C", str(root), *arguments], root)
    if completed.returncode:
        raise RuntimeError(completed.stderr.strip() or "git command failed")
    return completed.stdout.strip()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _case(suite: ET.Element, name: str, passed: bool, detail: str) -> bool:
    case = ET.SubElement(suite, "testcase", {"classname": "tnbench.native", "name": name})
    if not passed:
        failure = ET.SubElement(case, "failure", {"message": detail[:500]})
        failure.text = detail
    output = ET.SubElement(case, "system-out")
    output.text = detail
    return passed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--junit", type=Path, required=True)
    arguments = parser.parse_args()

    target = arguments.target.expanduser().resolve()
    junit = arguments.junit.expanduser().resolve()
    verifier = target / "scripts/verify_floquet_geometry.py"
    result_path = target / "analysis/floquet_geometry_verification.json"
    submodule = target / "instances/qat"

    before_head = _git(target, "rev-parse", "HEAD")
    before_tree = _git(target, "write-tree")
    before_status = _git(target, "status", "--porcelain=v1", "--untracked-files=all")
    before_result_sha = _sha256(result_path)

    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(
        [sys.executable, str(verifier)],
        cwd=target,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )

    after_head = _git(target, "rev-parse", "HEAD")
    after_tree = _git(target, "write-tree")
    after_status = _git(target, "status", "--porcelain=v1", "--untracked-files=all")
    after_result_sha = _sha256(result_path)
    result = json.loads(result_path.read_text(encoding="utf-8"))

    upstream_file = (target / "instances/UPSTREAM_SHA").read_text(encoding="utf-8").strip()
    gitlink = _git(target, "rev-parse", "HEAD:instances/qat")
    submodule_head = _git(submodule, "rev-parse", "HEAD")
    submodule_status = _git(submodule, "status", "--porcelain=v1", "--untracked-files=all")

    suite = ET.Element(
        "testsuite",
        {"name": "tnbench-bounded-native-validation", "tests": "4", "errors": "0", "skipped": "0"},
    )
    outcomes = [
        _case(
            suite,
            "native verifier exits successfully",
            completed.returncode == 0,
            f"exit={completed.returncode}\nstdout:\n{completed.stdout}\nstderr:\n{completed.stderr}",
        ),
        _case(
            suite,
            "native result is deterministic and repository remains clean",
            before_head == after_head == EXPECTED_TARGET_SHA
            and before_tree == after_tree
            and before_status == after_status == ""
            and before_result_sha == after_result_sha,
            (
                f"head={after_head}; index_tree={after_tree}; status={after_status!r}; "
                f"result_sha256={after_result_sha}"
            ),
        ),
        _case(
            suite,
            "research assertions match committed evidence",
            result.get("assertions") == {
                "edge_count_56": True,
                "degree_histogram_10_deg3_41_deg2": True,
                "distance3_pair_count_86": True,
                "readme_pair_set_matches_graph": True,
                "all_distance3_cones_span_51_by_cycle_10": True,
            }
            and result.get("causal_cone", {}).get("first_cycle_all_86_pairs_span_51") == 10,
            json.dumps(result.get("assertions", {}), sort_keys=True),
        ),
        _case(
            suite,
            "pinned upstream submodule is exact and clean",
            upstream_file == gitlink == submodule_head == EXPECTED_UPSTREAM_SHA
            and submodule_status == "",
            (
                f"declared={upstream_file}; gitlink={gitlink}; head={submodule_head}; "
                f"status={submodule_status!r}"
            ),
        ),
    ]
    failures = outcomes.count(False)
    suite.set("failures", str(failures))
    junit.parent.mkdir(parents=True, exist_ok=True)
    ET.ElementTree(suite).write(junit, encoding="utf-8", xml_declaration=True)
    print(completed.stdout, end="")
    if completed.stderr:
        print(completed.stderr, file=sys.stderr, end="")
    print(f"JUnit: {junit}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
