# Approval workflow example

This example drives the installed `airad` CLI; it does not bypass the evaluator
with test fixtures or precomputed gate files.

```bash
python -m pip install -e ".[test]"
python examples/approval-workflow/run_demo.py
```

The script creates and retains a temporary AI-RAD project. It records a critical
separation-of-duties requirement, runs two real pytest tests, imports JUnit,
records acceptance evidence, and obtains `ALLOW`. It then changes governed source
without changing behavior: the tests still pass, but the old source snapshot is
stale, so the gate returns `DENY`. Recapturing and importing test evidence returns
the gate to `ALLOW`.

Use `--workdir /new/path` to select a new workspace. The path must not exist.
