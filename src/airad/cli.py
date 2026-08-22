"""Command line interface for AI-RAD."""

from __future__ import annotations

import json
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from .project import find_project, initialize_project, project_status, status_as_dict
from .spec import SpecificationError, promote_discovery, record_discovery


app = typer.Typer(no_args_is_help=True, help="AI-native rapid application development controls.")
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
    path: Path = typer.Option(Path("."), "--path", exists=True, file_okay=False),
    output_json: bool = typer.Option(False, "--json", help="Emit machine-readable JSON."),
) -> None:
    """Inspect required artifacts using deterministic content rules."""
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


if __name__ == "__main__":
    app()
