# Specification Freeze and Release Gate

`airad freeze-spec` writes `03_spec/SPEC_FREEZE.json` with SHA-256 hashes, byte sizes, an ISO 8601 timestamp, schema version, artifact paths, and the current Git commit when available. It always includes the product specification, security specification, and acceptance criteria; it also includes structured requirements when present.

`airad gate` evaluates eight independent checks:

1. required artifact completeness using the documented content rules;
2. JSON Schema validity for acceptance criteria, requirements, evidence, and the freeze;
3. unique and reciprocal requirement-to-acceptance links;
4. JUnit-imported tests with at least one pass, zero failures or errors, an unchanged SHA-256-bound report, and the same specification freeze used during capture;
5. an unchanged SHA-256 snapshot of governed files under `04_implementation` and `05_tests`;
6. no critical requirement left in a state other than `verified`;
7. a latest `PASS` result with unchanged SHA-256-bound source evidence captured against the current specification freeze for every acceptance criterion;
8. no SHA-256 drift from the frozen specification.

Every check must pass for `ALLOW`. Missing, malformed, empty, ambiguous, failing, or stale inputs produce `DENY`. Evidence source paths must remain inside the project and identify existing regular files. `airad import-junit` parses JUnit XML deterministically; the gate reparses the unchanged file and compares its totals. The gate never executes the recorded command. Manual `record-tests` data is diagnostic and always denied as a release input.

The required order is: complete and verify specification records, run `freeze-spec`, execute tests, import JUnit, record acceptance evidence, then run the gate. Re-freezing after evidence changes the freeze hash and invalidates the older evidence rather than silently blessing it for the new specification.

Exact repeated JUnit imports, acceptance evidence records, requirement verification, and specification freezes are idempotent. Event timestamps and gate evaluation timestamps are nondeterministic metadata; they do not affect check outcomes. Controlled JSON/YAML writes use same-directory temporary files, file flushing, and atomic replacement.

The machine result is `07_release/GATE_RESULT.json`; the human report is `07_release/RELEASE_REPORT.md`. A denial exits with status 1. Usage errors exit with status 2.
