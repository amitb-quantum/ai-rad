# Specification Freeze and Release Gate

`airad freeze-spec` writes `03_spec/SPEC_FREEZE.json` with SHA-256 hashes, byte sizes, an ISO 8601 timestamp, schema version, artifact paths, and the current Git commit when available. It always includes the product specification, security specification, and acceptance criteria; it also includes structured requirements when present.

`airad gate` evaluates seven independent checks:

1. required artifact completeness using the documented content rules;
2. JSON Schema validity for acceptance criteria, requirements, evidence, and the freeze;
3. unique and reciprocal requirement-to-acceptance links;
4. recorded tests with at least one pass, zero failures or errors, and a real project-local source artifact;
5. no critical requirement left in a state other than `verified`;
6. a latest `PASS` evidence record and real project-local source artifact for every acceptance criterion;
7. no SHA-256 drift from the frozen specification.

Every check must pass for `ALLOW`. Missing, malformed, empty, ambiguous, failing, or stale inputs produce `DENY`. Evidence source paths must remain inside the project and identify existing regular files. The gate does not execute a command supplied through evidence; `record-tests` records a result produced by a trusted test runner or CI system.

The machine result is `07_release/GATE_RESULT.json`; the human report is `07_release/RELEASE_REPORT.md`. A denial exits with status 1. Usage errors exit with status 2.
