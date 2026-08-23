#!/usr/bin/env python3
"""Run AI-RAD's generated-project ALLOW -> DENY -> ALLOW example."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import textwrap


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(textwrap.dedent(content).lstrip(), encoding="utf-8")


def display_command(argv: list[str]) -> str:
    return " ".join(f'"{part}"' if " " in part else part for part in argv)


def run(argv: list[str], cwd: Path, expected: int = 0) -> subprocess.CompletedProcess[str]:
    print(f"\n$ {display_command(argv)}", flush=True)
    completed = subprocess.run(argv, cwd=cwd, text=True, capture_output=True, check=False)
    if completed.stdout:
        print(completed.stdout.rstrip())
    if completed.stderr:
        print(completed.stderr.rstrip(), file=sys.stderr)
    if completed.returncode != expected:
        raise RuntimeError(
            f"expected exit {expected}, got {completed.returncode}: {display_command(argv)}"
        )
    return completed


def populate_project(project: Path) -> None:
    write(
        project / "00_intent/INTENT.md",
        """
        # Intent
        ## Problem
        A request owner must not approve their own request.
        ## Users
        Request owners and independent approvers.
        ## Desired outcome
        Self-approval is rejected while independent approval is accepted.
        ## Constraints
        The example is deterministic and has no network or database dependency.
        ## Non-goals
        Authentication, persistence, and user-interface behavior are out of scope.
        """,
    )
    write(
        project / "00_intent/VALUE_HYPOTHESIS.md",
        """
        # Value Hypothesis
        ## Problem
        Unchecked self-approval defeats separation of duties.
        ## Target user or customer
        A team automating a small approval workflow.
        ## Current pain or cost
        Manual review is inconsistent and hard to audit.
        ## Proposed advantage
        A tiny testable policy makes the decision explicit.
        ## Measurable value
        Both allowed and denied paths are covered by repeatable tests.
        ## Differentiation
        Release evidence is bound to the source that was tested.
        ## Value or monetization routes
        This is a non-commercial educational example.
        ## Strategic value
        The example demonstrates stale-evidence denial with minimal setup.
        ## Kill condition
        Retire the example if it cannot reproduce ALLOW, DENY, then ALLOW.
        """,
    )
    write(project / "01_prototype/NOTES.md", "# Prototype\n\nThe two policy branches were explored.\n")
    write(
        project / "03_spec/PRODUCT_SPEC.md",
        """
        # Product Specification
        ## Scope
        Decide whether one actor may approve one owner's request.
        ## Functional requirements
        Reject equal actor and owner identifiers; accept different identifiers.
        ## Quality attributes
        The function is deterministic, side-effect free, and covered by tests.
        ## Out of scope
        Identity proofing, storage, delegation, and multi-party approval.
        """,
    )
    write(
        project / "03_spec/SECURITY_SPEC.md",
        """
        # Security Specification
        ## Assets
        The separation-of-duties decision.
        ## Threats
        A request owner attempts self-approval.
        ## Authorization
        Approval is allowed only when actor and owner identifiers differ.
        ## Data handling
        The pure function retains no identifiers.
        ## Residual risk
        Callers must supply authentic normalized identities.
        """,
    )
    write(
        project / "04_implementation/approval.py",
        """
        def can_approve(actor_id: str, owner_id: str) -> bool:
            '''Return whether the actor is independent of the request owner.'''
            return actor_id != owner_id
        """,
    )
    write(
        project / "05_tests/test_approval.py",
        """
        from pathlib import Path
        import sys

        sys.path.insert(0, str(Path(__file__).parents[1] / "04_implementation"))
        from approval import can_approve


        def test_self_approval_is_rejected():
            assert can_approve("owner-7", "owner-7") is False


        def test_independent_approval_is_allowed():
            assert can_approve("approver-2", "owner-7") is True
        """,
    )
    write(
        project / "06_evidence/TEST-BR-001.md",
        "# Acceptance evidence\n\nThe positive and negative policy paths pass in the bounded test suite.\n",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--workdir",
        type=Path,
        help="New directory in which to create the demo (default: a retained temporary directory).",
    )
    args = parser.parse_args()

    airad = shutil.which("airad")
    interpreter_airad = Path(sys.executable).with_name("airad")
    if not airad and interpreter_airad.is_file():
        airad = str(interpreter_airad)
    if not airad:
        parser.error("airad is not installed; run: python -m pip install -e \".[test]\"")

    workdir = args.workdir.resolve() if args.workdir else Path(tempfile.mkdtemp(prefix="airad-demo-"))
    if args.workdir:
        if workdir.exists():
            parser.error(f"--workdir must not already exist: {workdir}")
        workdir.mkdir(parents=True)

    project = workdir / "approval-demo"
    print(f"AI-RAD approval demo workspace: {workdir}")
    run([airad, "init", project.name, "--parent", str(workdir)], workdir)
    populate_project(project)

    run(
        [airad, "discover", "An actor MUST NOT approve their own request.",
         "--class", "authorization", "--severity", "critical"],
        project,
    )
    run(
        [airad, "promote", "DISC-001", "--verification",
         "Run positive and negative approval-policy tests."],
        project,
    )
    run([airad, "verify-requirement", "BR-001"], project)
    run([airad, "freeze-spec"], project)

    junit = "06_evidence/pytest.xml"
    pytest_argv = [sys.executable, "-m", "pytest", "05_tests", "-q", f"--junitxml={junit}"]
    recorded_command = "python -m pytest 05_tests -q --junitxml=06_evidence/pytest.xml"
    run(pytest_argv, project)
    run([airad, "import-junit", junit, "--command", recorded_command], project)
    run(
        [airad, "record-evidence", "TEST-BR-001", "--result", "PASS",
         "--source", "06_evidence/TEST-BR-001.md"],
        project,
    )
    artifact = "dist/approval-demo.txt"
    write(project / artifact, "Approval demo release candidate.\n")
    run([airad, "bind-release-artifact", artifact], project)
    initial = run([airad, "gate"], project)
    if "PRODUCTION GATE: ALLOW" not in initial.stdout:
        raise RuntimeError("initial gate did not report ALLOW")

    with (project / "04_implementation/approval.py").open("a", encoding="utf-8") as source:
        source.write("\n# Source changed after the recorded test snapshot.\n")
    print("\nChanged governed source after evidence capture; behavior is unchanged.")
    run([sys.executable, "-m", "pytest", "05_tests", "-q"], project)
    denied = run([airad, "gate"], project, expected=1)
    if "PRODUCTION GATE: DENY" not in denied.stdout:
        raise RuntimeError("stale-evidence gate did not report DENY")

    print("\nRemediation: recapture and import tests against the changed source.")
    run(pytest_argv, project)
    run([airad, "import-junit", junit, "--command", recorded_command], project)
    run(
        [airad, "record-evidence", "TEST-BR-001", "--result", "PASS",
         "--source", "06_evidence/TEST-BR-001.md"],
        project,
    )
    write(project / artifact, "Approval demo release candidate after governed source update.\n")
    run([airad, "bind-release-artifact", artifact], project)
    remediated = run([airad, "gate"], project)
    if "PRODUCTION GATE: ALLOW" not in remediated.stdout:
        raise RuntimeError("remediated gate did not report ALLOW")

    print(f"\nDEMO RESULT: ALLOW -> DENY -> ALLOW\nArtifacts retained at: {project}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
