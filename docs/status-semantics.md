# Status Semantics

`airad status` is deterministic and evaluates content, not mere file existence.

- `PASS`: the artifact exists, all required sections contain meaningful non-placeholder text, or structured data is schema-valid and complete for its purpose.
- `PARTIAL`: some required content is meaningful but one or more required portions remain empty, placeholder-marked, or incomplete.
- `INCOMPLETE`: the artifact is missing, unreadable, invalid, empty, or contains no meaningful required content.
- `PRESENT`: prototype or discovery material exists; this does not imply correctness.
- `DENY`: production readiness has not been proven. The gate fails closed.

Markdown placeholders are the exact markers `[TODO]`, `TBD`, or `TODO`. Required headings are matched case-insensitively. Structured YAML must parse and validate against its bundled JSON Schema. Empty acceptance criteria never pass.

The status command reports the last machine-readable gate decision only when it is an `ALLOW`; otherwise production status is `DENY`. A later spec change invalidates a previously allowed result when `airad gate` is run again.

