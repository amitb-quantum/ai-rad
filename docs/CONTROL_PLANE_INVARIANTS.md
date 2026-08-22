# AI-RAD Control-Plane Invariants

These invariants are decision rules, not coverage targets. Unless explicitly stated otherwise, ambiguity is failure and must produce `DENY`.

## Safety invariants

- **INV-001 — Required artifacts:** A missing or substantively incomplete required artifact cannot produce `ALLOW`.
- **INV-002 — Malformed state:** Malformed authoritative YAML or JSON cannot produce `ALLOW` and must not turn an expected denial into an uncontrolled success.
- **INV-003 — Critical requirements:** An unknown or unresolved critical requirement cannot produce `ALLOW`.
- **INV-004 — Required tests:** A required test failure or error cannot produce `ALLOW`.
- **INV-005 — Specification binding:** A changed or missing artifact covered by the specification freeze cannot produce `ALLOW`.
- **INV-006 — Evidence binding:** A changed, missing, or path-escaping evidence source cannot produce `ALLOW`.
- **INV-007 — Evaluated-source binding:** A change to governed implementation or test files after test capture cannot produce `ALLOW`.
- **INV-008 — Deterministic test import:** Gate-relevant test totals must be derived from a supported machine-readable result, initially JUnit XML; contradictory manual totals cannot produce `ALLOW`.
- **INV-009 — Explainable allow:** Every `ALLOW` has a machine-readable result in which every named gate check passed.
- **INV-010 — Explainable deny:** Every `DENY` identifies at least one named failed check and a non-empty blocking detail.

## Mutation and recovery invariants

- **INV-011 — Status purity:** Repeated `status` calls do not mutate project state.
- **INV-012 — Gate semantic determinism:** On unchanged state, repeated gate evaluations have identical decisions, check names, booleans, and details. Timestamps are expected nondeterministic metadata.
- **INV-013 — No silent repair:** Gate evaluation never edits authoritative intent, specification, requirements, acceptance, test, or evidence inputs.
- **INV-014 — Idempotent exact evidence:** Repeating an identical content-bound acceptance evidence command does not append a duplicate record.
- **INV-015 — Atomic canonical writes:** A single controlled artifact update uses a same-directory temporary file, durable flush, and atomic replacement; an orphan temporary file is not authoritative.
- **INV-016 — Recoverable interruption:** A partial canonical artifact denies; restoring a valid canonical artifact restores normal evaluation without hidden repair state.

## Deterministic semantics

Decision-relevant semantics are:

- gate decision;
- ordered check names;
- each check's pass/fail value and detail;
- hashes, byte sizes, imported test totals, stable IDs, and source-snapshot membership.

Expected nondeterministic metadata is limited to event timestamps and, where applicable, the current Git commit identifier. Timestamp-only changes must not change adjudication.

Unknown fields do not gain permissive meaning. Schema-invalid extensions deny until the governing schema and evaluator explicitly support them.

