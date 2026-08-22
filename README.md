# AI-RAD

AI-RAD is a small, deterministic framework for turning discoveries from rapid AI-assisted prototypes into durable specifications, acceptance criteria, evidence, and explicit release decisions.

The lifecycle is:

`Intent -> Value Hypothesis -> Prototype -> Discovery -> Specification -> Acceptance Tests -> Implementation -> Evidence -> Release Gate`

A prototype is a learning instrument. It is not production software merely because it appears to work.

## Install for development

```bash
conda env create -f environment.yml
conda activate ai-rad
```

## Initial workflow

```bash
airad init my-project
cd my-project
airad status
```

The generated project starts incomplete by design. Fill the intent, value, discovery, specification, acceptance, test, and evidence artifacts. AI-RAD never treats file existence alone as proof of completion.

See [docs/methodology.md](docs/methodology.md) and [docs/status-semantics.md](docs/status-semantics.md).

Promote prototype discoveries without an LLM dependency:

```bash
airad discover "An expense submitter MUST NOT approve their own expense." \
  --class authorization --severity critical --during prototype
airad promote DISC-001 \
  --verification "Attempt self-approval and assert that authorization is denied."
```

This produces stable linked IDs (`DISC-001 -> BR-001 -> TEST-BR-001`) and retains the source artifact and promotion timestamp. See [docs/discovery-promotion.md](docs/discovery-promotion.md).

Freeze and gate a completed specification:

```bash
airad verify-requirement BR-001
airad freeze-spec
pytest --junitxml=06_evidence/pytest.xml
airad import-junit 06_evidence/pytest.xml --command "pytest --junitxml=06_evidence/pytest.xml"
airad record-evidence TEST-BR-001 --result PASS --source 06_evidence/TEST-BR-001.md
airad gate
```

`airad gate` writes `07_release/GATE_RESULT.json` and `07_release/RELEASE_REPORT.md`. It exits with code 1 on `DENY`, making it suitable for CI. See [docs/release-gate.md](docs/release-gate.md).

Evidence `--source` values are project-relative paths to existing files. AI-RAD rejects missing files and paths outside the project.

Freeze the specification before executing gate-relevant tests. JUnit imports and acceptance evidence are bound to that exact freeze plus the SHA-256 and byte size of their source artifacts. JUnit capture also records a deterministic snapshot of files under `04_implementation` and `05_tests`; later source, test, evidence, or freeze changes deny the gate. The legacy `record-tests` command remains available for diagnostics, but manual totals are intentionally not gate-eligible.
