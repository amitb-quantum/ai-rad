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
- **INV-008A — Evidence-to-spec binding:** Evidence captured against one specification freeze cannot support a different or re-frozen specification.
- **INV-009 — Explainable allow:** Every `ALLOW` has a machine-readable result in which every named gate check passed.
- **INV-010 — Explainable deny:** Every `DENY` identifies at least one named failed check and a non-empty blocking detail.

## Mutation and recovery invariants

- **INV-011 — Status purity:** Repeated `status` calls do not mutate project state.
- **INV-012 — Gate semantic determinism:** On unchanged state, repeated gate evaluations have identical decisions, check names, booleans, and details. Timestamps are expected nondeterministic metadata.
- **INV-013 — No silent repair:** Gate evaluation never edits authoritative intent, specification, requirements, acceptance, test, or evidence inputs.
- **INV-014 — Idempotent exact evidence:** Repeating an identical content-bound acceptance evidence command does not append a duplicate record.
- **INV-015 — Atomic canonical writes:** A single controlled artifact update uses a same-directory temporary file, durable flush, and atomic replacement; an orphan temporary file is not authoritative.
- **INV-016 — Recoverable interruption:** A partial canonical artifact denies; restoring a valid canonical artifact restores normal evaluation without hidden repair state.

## Attached-project invariants

- **ATT-INV-001 — Approved scope:** An attached project cannot produce `ALLOW` without an explicitly approved governed-source scope whose current content hash matches its approval hash.
- **ATT-INV-002 — Attached source binding:** Evidence from governed source state A cannot authorize governed source state B or a different target commit.
- **ATT-INV-003 — Scope-change invalidation:** Changing governed or excluded patterns invalidates approval and makes prior evidence stale until scope is reapproved and evidence is recaptured.
- **ATT-INV-004 — Runtime uncertainty:** A missing or uninspectable target runtime is `UNABLE_TO_EVALUATE`, never `PASS`, and the overall gate is `DENY`.
- **ATT-INV-005 — Stable identity:** Repeated attachment of the same Git origin does not create divergent identities; a new root for that identity requires explicit relocation.
- **ATT-INV-006 — Evaluator binding:** Every attached freeze, evidence record, and adjudication carries AI-RAD executable-package and policy identity; an incompatible evaluator cannot silently reproduce an old `ALLOW`.
- **ATT-INV-007 — Target non-mutation:** Attach, list, status, snapshot, scope approval, evidence import, and gate do not modify target source or Git metadata.
- **ATT-INV-008 — Unknown state:** Malformed or otherwise unknown decision-critical attached state fails closed with a recorded `DENY` where adjudication remains possible.
- **ATT-INV-009 — Tracked-file coverage:** Every tracked target path must be classified as governed or excluded, but not both; an unclassified tracked implementation file denies.
- **ATT-INV-010 — External ownership boundary:** AI-RAD control metadata is external by default, and attachment does not imply ownership of the target repository, runtime, toolchain, or workflow.

## Deterministic semantics

Decision-relevant semantics are:

- gate decision;
- ordered check names;
- each check's pass/fail value and detail;
- hashes, byte sizes, imported test totals, stable IDs, and source-snapshot membership.

Expected nondeterministic metadata is limited to event timestamps and, where applicable, the current Git commit identifier. Timestamp-only changes must not change adjudication.

Unknown fields do not gain permissive meaning. Schema-invalid extensions deny until the governing schema and evaluator explicitly support them.

## Automated test mapping

- INV-001: `test_gate_denies_new_project_and_writes_both_reports`
- INV-002: `test_malformed_structured_input_denies_without_exception`
- INV-003: `test_unresolved_critical_requirement_denies`
- INV-004: `test_failed_test_evidence_denies`
- INV-005: `test_spec_drift_denies_and_invalidates_status_allow`
- INV-006: `test_evidence_change_invalidates_status_allow`, `test_evidence_source_cannot_escape_project`
- INV-007: `test_governed_source_change_after_capture_denies`
- INV-008: `test_manual_totals_cannot_produce_allow`, `test_junit_import_derives_case_results`
- INV-008A: `test_refreezing_changed_spec_does_not_reuse_old_evidence`
- INV-009: `test_complete_frozen_project_is_allowed`, `test_repeated_gate_is_semantically_deterministic_and_explainable`
- INV-010: `test_deny_has_named_nonempty_blocking_reason`
- INV-011: `test_status_is_pure_and_does_not_mutate_project`
- INV-012: `test_repeated_gate_is_semantically_deterministic_and_explainable`
- INV-013: `test_status_is_pure_and_does_not_mutate_project`, plus gate input-hash comparisons in the pilot harness
- INV-014: `test_identical_evidence_and_freeze_operations_are_idempotent`
- INV-015: `test_atomic_write_replaces_content_without_orphan_temp`
- INV-016: `test_partial_canonical_state_denies_and_valid_restore_recovers`
- ATT-INV-001: `test_draft_scope_denies_and_repeated_attach_is_idempotent`
- ATT-INV-002: `test_source_change_after_evidence_denies`
- ATT-INV-003: `test_scope_change_makes_prior_evidence_stale`
- ATT-INV-004: `test_missing_target_environment_is_unable_and_denies`
- ATT-INV-005: `test_draft_scope_denies_and_repeated_attach_is_idempotent`, `test_moved_repository_uses_stable_identity_and_requires_relocation`
- ATT-INV-006: `test_evaluator_mismatch_never_reuses_allow`, `test_clean_attached_project_with_bound_evidence_allows`
- ATT-INV-007: `test_attach_snapshot_and_gate_do_not_modify_target`
- ATT-INV-008: `test_malformed_manifest_and_unavailable_root_fail_closed`
- ATT-INV-009: `test_new_tracked_file_outside_scope_denies`
- ATT-INV-010: `test_attach_snapshot_and_gate_do_not_modify_target`, plus the FlexKV target hash/status comparisons in `M4_FLEXKV_PILOT.md`
