"""Command line interface for AI-RAD."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from .attached import (
    AttachedProjectError,
    add_baseline_requirement,
    approve_scope,
    attach_project,
    attached_status,
    bind_evaluator,
    evaluate_attached_gate,
    freeze_attached_spec,
    import_attached_junit,
    list_attached,
    record_attached_acceptance,
    resolve_attached,
    snapshot_attached,
    verify_attached_requirement,
)
from .project import find_project, initialize_project, project_status, status_as_dict
from .spec import SpecificationError, promote_discovery, record_discovery
from .evidence import (
    EvidenceError,
    import_junit_results,
    record_acceptance_result,
    record_test_results,
    verify_requirement,
)
from .gate import GateError, bind_release_artifact, evaluate_gate, freeze_spec
from .execution import (
    ExecutionAttestationError,
    attest_environment,
    capture_execution,
    review_untracked_exception,
    upgrade_attached_assurance,
)


app = typer.Typer(
    no_args_is_help=True,
    help="Evidence-driven development assurance for AI-assisted software.",
)
console = Console()


@app.command("init")
def init_command(
    project_name: str = typer.Argument(..., help="Project directory name."),
    parent: Path = typer.Option(Path("."), "--parent", file_okay=False, help="Parent directory."),
) -> None:
    """Create a new, intentionally incomplete AI-RAD project."""
    destination = parent / project_name
    try:
        root = initialize_project(destination, project_name)
    except FileExistsError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"Initialized AI-RAD project at {root}")


@app.command("status")
def status_command(
    project: str | None = typer.Argument(None, help="Attached project name or stable ID."),
    path: Path = typer.Option(Path("."), "--path", exists=True, file_okay=False),
    output_json: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Inspect required artifacts using deterministic content rules."""
    if project is not None:
        try:
            payload = attached_status(project, state_home)
        except AttachedProjectError as exc:
            console.print(f"[red]Error:[/red] {exc}")
            raise typer.Exit(2) from exc
        if output_json:
            console.print_json(json.dumps(payload))
            return
        console.print(f"ATTACHED PROJECT: {payload['project']['name']} ({payload['project']['id']})")
        console.print(f"ROOT: {payload['project']['root']}")
        console.print(f"CONTROL STATE: {payload['control_state']}")
        console.print(f"SCOPE: {payload['scope_approval']}")
        for check in payload["checks"]:
            console.print(f"{check['status']}  {check['name']}: {check['detail']}")
        console.print(f"\nPRODUCTION GATE: {payload['decision']}")
        return
    try:
        root = find_project(path)
    except FileNotFoundError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    items, decision = project_status(root)
    if output_json:
        console.print_json(json.dumps(status_as_dict(items, decision)))
        return
    table = Table(title="AI-RAD PROJECT STATUS")
    table.add_column("Artifact")
    table.add_column("State")
    table.add_column("Detail")
    for item in items:
        table.add_row(item.name, item.state, item.detail)
    console.print(table)
    console.print(f"\nPRODUCTION GATE: {decision}")


@app.command("discover")
def discover_command(
    statement: str = typer.Argument(..., help="Observed behavior or constraint."),
    discovery_class: str = typer.Option(..., "--class", help="Requirement class."),
    severity: str = typer.Option(..., "--severity", help="low, medium, high, or critical."),
    discovered_during: str = typer.Option("prototype", "--during", help="Originating lifecycle activity."),
    path: Path = typer.Option(Path("."), "--path", exists=True, file_okay=False),
) -> None:
    """Record a structured discovery with a stable ID."""
    try:
        root = find_project(path)
        record = record_discovery(root, statement, discovery_class, severity, discovered_during)
    except (FileNotFoundError, SpecificationError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"Recorded {record['id']}")


@app.command("promote")
def promote_command(
    discovery_id: str = typer.Argument(..., help="Stable discovery ID, for example DISC-001."),
    verification: str = typer.Option(..., "--verification", help="Concrete acceptance verification method."),
    path: Path = typer.Option(Path("."), "--path", exists=True, file_okay=False),
) -> None:
    """Promote a discovery into a requirement and acceptance criterion."""
    try:
        root = find_project(path)
        requirement, criterion = promote_discovery(root, discovery_id, verification)
    except (FileNotFoundError, SpecificationError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"Promoted {discovery_id} -> {requirement['id']} -> {criterion['id']}")


@app.command("verify-requirement")
def verify_requirement_command(
    requirement_id: str = typer.Argument(...),
    path: Path = typer.Option(Path("."), "--path", exists=True, file_okay=False),
    project: str | None = typer.Option(None, "--project", help="Attached project name or ID."),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Mark a requirement verified; evidence is still required by the gate."""
    try:
        if project:
            requirement = verify_attached_requirement(project, requirement_id, state_home)
        else:
            root = find_project(path)
            requirement = verify_requirement(root, requirement_id)
    except (FileNotFoundError, EvidenceError, AttachedProjectError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"Verified {requirement['id']}")


@app.command("record-tests")
def record_tests_command(
    passed: int = typer.Option(..., min=0),
    failed: int = typer.Option(..., min=0),
    errors: int = typer.Option(0, min=0),
    skipped: int = typer.Option(0, min=0),
    command: str = typer.Option(..., help="Exact test command."),
    source: str = typer.Option(..., help="Evidence artifact or CI run identifier."),
    path: Path = typer.Option(Path("."), "--path", exists=True, file_okay=False),
) -> None:
    """Record manual diagnostic totals; manual totals are not gate-eligible."""
    try:
        root = find_project(path)
        result = record_test_results(root, passed, failed, errors, skipped, command, source)
    except (FileNotFoundError, EvidenceError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"Recorded manual tests: {result['passed']} passed, {result['failed']} failed, {result['errors']} errors")
    console.print("Manual totals are diagnostic only; use import-junit for gate-eligible evidence.")


@app.command("import-junit")
def import_junit_command(
    source: str = typer.Argument(..., help="JUnit XML path."),
    command: str = typer.Option(..., help="Exact command that generated the JUnit file."),
    path: Path = typer.Option(Path("."), "--path", exists=True, file_okay=False),
    project: str | None = typer.Option(None, "--project", help="Attached project name or ID."),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
    receipt: Path | None = typer.Option(None, "--receipt", help="AI-RAD execution receipt path."),
) -> None:
    """Deterministically import gate-eligible JUnit XML test results."""
    try:
        if project:
            result = import_attached_junit(project, Path(source), command, state_home, receipt)
        else:
            root = find_project(path)
            result = import_junit_results(root, source, command)
    except (FileNotFoundError, EvidenceError, AttachedProjectError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(
        f"Imported JUnit: {result['passed']} passed, {result['failed']} failed, "
        f"{result['errors']} errors, {result['skipped']} skipped"
    )


@app.command("record-evidence")
def record_evidence_command(
    criterion_id: str = typer.Argument(...),
    result: str = typer.Option(..., help="PASS or FAIL."),
    source: str = typer.Option(..., help="Evidence artifact path or reference."),
    human_acceptance: bool = typer.Option(False, "--human-acceptance"),
    path: Path = typer.Option(Path("."), "--path", exists=True, file_okay=False),
    project: str | None = typer.Option(None, "--project", help="Attached project name or ID."),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Attach a result to a known acceptance criterion."""
    try:
        if project:
            record = record_attached_acceptance(
                project, criterion_id, result, Path(source), human_acceptance, state_home,
            )
        else:
            root = find_project(path)
            record = record_acceptance_result(root, criterion_id, result, source, human_acceptance)
    except (FileNotFoundError, EvidenceError, AttachedProjectError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"Recorded {record['result']} evidence for {record['criterion_id']}")


@app.command("freeze-spec")
def freeze_spec_command(
    path: Path = typer.Option(Path("."), "--path", exists=True, file_okay=False),
    project: str | None = typer.Option(None, "--project", help="Attached project name or ID."),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Hash and freeze the authoritative specification artifacts."""
    try:
        if project:
            freeze = freeze_attached_spec(project, state_home)
        else:
            root = find_project(path)
            freeze = freeze_spec(root)
    except (FileNotFoundError, GateError, AttachedProjectError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"Frozen {len(freeze['artifacts'])} artifacts with SHA-256")


@app.command("gate")
def gate_command(
    project: str | None = typer.Argument(None, help="Attached project name or stable ID."),
    path: Path = typer.Option(Path("."), "--path", exists=True, file_okay=False),
    output_json: bool = typer.Option(False, "--json"),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Evaluate the fail-closed production gate and write release reports."""
    try:
        if project:
            result = evaluate_attached_gate(project, state_home)
        else:
            root = find_project(path)
            result = evaluate_gate(root)
    except (FileNotFoundError, GateError, AttachedProjectError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    if output_json:
        console.print_json(json.dumps(result))
    else:
        for check in result["checks"]:
            status = check.get("status", "PASS" if check.get("passed") else "FAIL")
            console.print(f"{status}  {check['name']}: {check['detail']}")
        console.print(f"\nPRODUCTION GATE: {result['decision']}")
    if result["decision"] != "ALLOW":
        raise typer.Exit(1)


@app.command("bind-release-artifact")
def bind_release_artifact_command(
    artifact: str = typer.Argument(..., help="Project-relative release artifact path."),
    path: Path = typer.Option(Path("."), "--path", exists=True, file_okay=False),
) -> None:
    """Bind a release artifact to the current governed source, specification, and evidence."""
    try:
        root = find_project(path)
        binding = bind_release_artifact(root, artifact)
    except (FileNotFoundError, GateError) as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    identity = binding["artifact"]
    console.print(f"Bound release artifact {identity['path']} SHA-256 {identity['sha256']}")


@app.command("attach")
def attach_command(
    root: Path = typer.Argument(..., exists=True, file_okay=False, resolve_path=True),
    conda_env: str = typer.Option(..., "--conda-env", help="Existing target conda environment."),
    name: str | None = typer.Option(None, "--name", help="Attached project display name."),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
    relocate: bool = typer.Option(False, "--relocate", help="Explicitly update a stable identity's root."),
) -> None:
    """Attach a Git repository using external, initially draft control state."""
    try:
        control, manifest, created = attach_project(root, conda_env, name, state_home, relocate)
    except AttachedProjectError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    action = "Attached" if created else "Already attached"
    console.print(f"{action} {manifest['project']['id']} at {control}")
    console.print(f"Governed scope: {manifest['source']['approval']}")


@app.command("attached")
def attached_command(
    output_json: bool = typer.Option(False, "--json"),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """List externally governed attached projects."""
    try:
        records = list_attached(state_home)
    except AttachedProjectError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    if output_json:
        console.print_json(json.dumps(records))
        return
    table = Table(title="AI-RAD ATTACHED PROJECTS")
    for heading in ("ID", "Name", "Root", "Scope"):
        table.add_column(heading)
    for record in records:
        table.add_row(record["id"], record["name"], record["root"], record["scope"])
    console.print(table)


@app.command("approve-scope")
def approve_scope_command(
    project: str = typer.Argument(...),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Approve a complete attached-project source classification."""
    try:
        manifest = approve_scope(project, state_home)
    except AttachedProjectError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"Approved scope: {manifest['source']['approved_scope_sha256']}")


@app.command("snapshot")
def snapshot_command(
    project: str = typer.Argument(...),
    output_json: bool = typer.Option(False, "--json"),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Compute a read-only governed source snapshot."""
    try:
        _, manifest = resolve_attached(project, state_home)
        snapshot = snapshot_attached(manifest)
    except AttachedProjectError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    if output_json:
        console.print_json(json.dumps(snapshot))
    else:
        console.print(f"{snapshot['sha256']}  {len(snapshot['files'])} governed files")


@app.command("baseline-requirement")
def baseline_requirement_command(
    project: str = typer.Argument(...),
    statement: str = typer.Argument(...),
    requirement_class: str = typer.Option(..., "--class"),
    severity: str = typer.Option(..., "--severity"),
    verification: str = typer.Option(..., "--verification"),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Create a requirement with honest baseline provenance."""
    try:
        requirement, criterion = add_baseline_requirement(
            project, statement, requirement_class, severity, verification, state_home,
        )
    except AttachedProjectError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"Recorded {requirement['id']} (origin=baseline) -> {criterion['id']}")


@app.command("bind-evaluator")
def bind_evaluator_command(
    project: str = typer.Argument(...),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Explicitly rebind an attachment to the current AI-RAD evaluator."""
    try:
        identity = bind_evaluator(project, state_home)
    except AttachedProjectError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"Bound evaluator package SHA-256: {identity['package_sha256']}")


@app.command("upgrade-assurance")
def upgrade_assurance_command(
    project: str = typer.Argument(...),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Enable M5 execution receipts and repository policy for an existing attachment."""
    try:
        policy = upgrade_attached_assurance(project, state_home)
    except AttachedProjectError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    console.print(f"Enabled assurance policy {policy['policy_version']}; re-freeze and recapture evidence")


@app.command("attest-environment")
def attest_environment_command(
    project: str = typer.Argument(...),
    output_json: bool = typer.Option(False, "--json"),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Capture a content-addressed inventory of the declared target environment."""
    try:
        attestation = attest_environment(project, state_home)
    except ExecutionAttestationError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    if output_json:
        console.print_json(json.dumps(attestation))
    else:
        console.print(
            f"Environment {attestation['runtime_name']}: {attestation['attestation_sha256']} "
            f"({attestation['package_inventory']['package_count']} packages)"
        )


@app.command("capture-execution")
def capture_execution_command(
    project: str = typer.Argument(...),
    command: list[str] = typer.Argument(..., help="Exact target argv; place after --."),
    junit: Path = typer.Option(..., "--junit", help="External JUnit path produced by the command."),
    coverage: Path | None = typer.Option(None, "--coverage", help="Optional external coverage artifact."),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
    output_json: bool = typer.Option(False, "--json"),
) -> None:
    """Run one bounded argv through the attached conda environment and emit a receipt."""
    artifacts = [("junit", junit)]
    if coverage is not None:
        artifacts.append(("coverage", coverage))
    try:
        receipt = capture_execution(project, command, artifacts, state_home)
    except ExecutionAttestationError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    if output_json:
        console.print_json(json.dumps(receipt))
    else:
        console.print(f"Receipt: {receipt['source']}")
        console.print(f"Context: {receipt['execution_context_sha256']}")
        console.print(f"Exit code: {receipt['exit_code']}")
    if receipt["exit_code"] != 0:
        raise typer.Exit(1)


@app.command("review-untracked")
def review_untracked_command(
    project: str = typer.Argument(...),
    path_or_pattern: str = typer.Argument(...),
    classification: str = typer.Option(..., "--classification"),
    reason: str = typer.Option(..., "--reason"),
    reviewer: str = typer.Option(..., "--reviewer"),
    release_relevant: bool = typer.Option(False, "--release-relevant/--not-release-relevant"),
    approved: bool = typer.Option(False, "--approve/--reject"),
    state_home: Path | None = typer.Option(None, "--state-home", file_okay=False),
) -> None:
    """Record one explicit, reviewed untracked-file classification."""
    try:
        record = review_untracked_exception(
            project, path_or_pattern, classification, reason,
            release_relevant, reviewer, approved, state_home,
        )
    except ExecutionAttestationError as exc:
        console.print(f"[red]Error:[/red] {exc}")
        raise typer.Exit(2) from exc
    effect = "exception" if record["approved"] and not record["release_relevant"] else "classification only"
    console.print(f"Reviewed {record['path_or_pattern']}: {effect}")


if __name__ == "__main__":
    app()
