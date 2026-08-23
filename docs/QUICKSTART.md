# Quickstart

This walkthrough uses Ubuntu 26.04 LTS and Python 3.12. It exercises the actual
CLI and gate in a disposable generated project; conda is not required.

## Install

From an AI-RAD source checkout:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
airad --help
```

AI-RAD is not yet published to PyPI. `pip install ai-rad` is therefore not a
supported installation instruction for this release candidate.

## Run the complete example

```bash
python examples/approval-workflow/run_demo.py
```

The script prints every command before executing it and retains the generated
project for inspection. The important sequence is:

```text
Imported JUnit: 2 passed, 0 failed, 0 errors, 0 skipped
...
PRODUCTION GATE: ALLOW

Changed governed source after evidence capture; behavior is unchanged.
2 passed
...
FAIL  evaluated_source_binding: governed implementation or tests changed after test capture
...
PRODUCTION GATE: DENY

Remediation: recapture and import tests against the changed source.
Imported JUnit: 2 passed, 0 failed, 0 errors, 0 skipped
...
PRODUCTION GATE: ALLOW

DEMO RESULT: ALLOW -> DENY -> ALLOW
```

The middle test run really passes. The denial occurs because those results were
not yet imported and bound to the changed source snapshot. The remediation is to
run the tests again with JUnit output and import that new artifact—not to suppress
or waive the failed check.

## Inspect the result

The final line prints the retained project path. Inspect:

- `03_spec/SPEC_FREEZE.json` for authoritative specification hashes;
- `06_evidence/TEST_RESULTS.json` for imported JUnit and source bindings;
- `06_evidence/EVIDENCE.json` for criterion-level evidence; and
- `07_release/GATE_RESULT.json` plus `RELEASE_REPORT.md` for the decision.

The example's acceptance claim is intentionally narrow. `ALLOW` means the
declared approval-policy requirement has complete, current evidence under the
generated-project gate. It does not certify authentication, storage, deployment,
or any behavior declared out of scope.
