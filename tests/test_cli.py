import json
from pathlib import Path

from typer.testing import CliRunner

from airad.cli import app


runner = CliRunner()


def test_cli_init_and_json_status(tmp_path: Path) -> None:
    result = runner.invoke(app, ["init", "sample", "--parent", str(tmp_path)])
    assert result.exit_code == 0, result.output
    result = runner.invoke(app, ["status", "--path", str(tmp_path / "sample"), "--json"])
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["production_gate"] == "DENY"


def test_cli_init_does_not_overwrite(tmp_path: Path) -> None:
    target = tmp_path / "sample"
    target.mkdir()
    (target / "important.txt").write_text("safe")
    result = runner.invoke(app, ["init", "sample", "--parent", str(tmp_path)])
    assert result.exit_code == 2
    assert (target / "important.txt").read_text() == "safe"

