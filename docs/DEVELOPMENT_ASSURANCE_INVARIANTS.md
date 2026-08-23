# AI-RAD Development Assurance Invariants

These are decision rules, not coverage targets. Unless stated otherwise, ambiguity is failure and produces `DENY`.

## Core safety and recovery

- **INV-001 — Required artifacts:** Missing or substantively incomplete required artifacts cannot produce `ALLOW`.
- **INV-002 — Malformed state:** Malformed authoritative YAML or JSON cannot produce `ALLOW`.
- **INV-003 — Critical requirements:** Unknown or unresolved critical requirements cannot produce `ALLOW`.
- **INV-004 — Required tests:** Required test failures or errors cannot produce `ALLOW`.
- **INV-005 — Specification binding:** A changed or missing frozen artifact cannot produce `ALLOW`.
- **INV-006 — Evidence binding:** Changed, missing, or path-escaping evidence cannot produce `ALLOW`.
- **INV-007 — Evaluated-source binding:** Governed implementation or test changes after capture cannot produce `ALLOW`.
- **INV-008 — Deterministic test import:** Gate totals come from supported machine-readable results; contradictory manual totals cannot produce `ALLOW`.
- **INV-008A — Evidence-to-spec binding:** Evidence captured against one freeze cannot support another.
- **INV-009 — Explainable allow:** Every `ALLOW` has a machine-readable result in which every named check passed.
- **INV-010 — Explainable deny:** Every `DENY` has a named failed check with non-empty blocking detail.
- **INV-011 — Status purity:** Repeated `status` calls do not mutate project state.
- **INV-012 — Gate semantic determinism:** Unchanged state yields identical decisions and check semantics; timestamps are metadata.
- **INV-013 — No silent repair:** Evaluation does not edit authoritative intent, specification, requirements, acceptance, tests, or evidence.
- **INV-014 — Idempotent exact evidence:** Repeating identical evidence capture does not append duplicates.
- **INV-015 — Atomic canonical writes:** Controlled updates use durable same-directory temporary files and atomic replacement.
- **INV-016 — Recoverable interruption:** Partial canonical state denies; restoring valid state restores evaluation without hidden repair state.

## Attached-project invariants

- **ATT-INV-001 — Approved scope:** `ALLOW` requires an approved governed-source scope whose current hash matches its approval.
- **ATT-INV-002 — Attached source binding:** Evidence for source A cannot authorize source B or another target commit.
- **ATT-INV-003 — Scope-change invalidation:** Pattern changes invalidate scope approval and prior evidence.
- **ATT-INV-004 — Runtime uncertainty:** Missing or uninspectable target runtime is `UNABLE_TO_EVALUATE` and the gate denies.
- **ATT-INV-005 — Stable identity:** Reattachment of one Git origin does not create divergent identities; relocation is explicit.
- **ATT-INV-006 — Evaluator binding:** Freezes, evidence, and adjudication bind executable-package and policy identity.
- **ATT-INV-007 — Target non-mutation:** Attached-project operations do not modify target source or Git metadata.
- **ATT-INV-008 — Unknown state:** Unknown decision-critical attached state fails closed.
- **ATT-INV-009 — Tracked-file coverage:** Every tracked path is exactly one of governed or excluded.
- **ATT-INV-010 — External ownership boundary:** Control metadata is external and attachment does not imply target ownership.

## Execution and repository-policy invariants

- **EXE-INV-001 — Source receipt:** A receipt binds governed snapshot, commit, scope, and specification before and after execution.
- **EXE-INV-002 — Environment receipt:** A receipt binds a canonical target-environment attestation; changed or unavailable environment state denies.
- **EXE-INV-003 — Exact invocation:** The receipt records argv, working directory, runner, timestamps, and exact exit status without shell reinterpretation.
- **EXE-INV-004 — Receipt integrity:** A malformed, altered, or self-hash-invalid receipt cannot authorize evidence.
- **EXE-INV-005 — Artifact integrity:** Imported evidence must be a receipt-declared artifact with matching bytes and hash.
- **EXE-INV-006 — Unknown untracked state:** Unreviewed untracked paths deny.
- **EXE-INV-007 — Reviewed exceptions:** An exception is exact, narrow, reasoned, reviewer-attributed, non-release-relevant, and policy-hash-bound.
- **EXE-INV-008 — Symlink confinement:** Governed symlinks are not followed and may name only an in-tree tracked governed regular file.
- **EXE-INV-009 — Submodule consistency:** Governed gitlinks require an initialized, clean checkout at the recorded commit.
- **EXE-INV-010 — Unknown execution:** Missing execution, failed execution, unsupported runner, or incompatible evaluator cannot pass.
- **EXE-INV-011 — Before/after stability:** Source, repository, and environment identities must remain stable across a successful execution.
- **EXE-INV-012 — Stable inputs, unique events:** Equal decision inputs have equal input identity; distinct executions retain unique exact event receipts.

## Cross-project generalization invariants

- **GEN-INV-001 — Layout independence:** Attached adjudication cannot depend on FlexKV-specific paths, names, package layout, or pytest invocation.
- **GEN-INV-002 — Runtime failure:** Target runtime resolution failure is `UNABLE_TO_EVALUATE`, never `ALLOW`.
- **GEN-INV-003 — Runtime non-contamination:** A runner or target adapter cannot install, upgrade, or otherwise alter the target runtime merely to evaluate it.
- **GEN-INV-004 — Project-specific classification:** A new decision-critical path outside approved exact classification fails closed.
- **GEN-INV-005 — Cross-project isolation:** A receipt, environment attestation, scope, specification, or evidence record for project A cannot authorize project B.
- **GEN-INV-006 — Relocation compatibility:** Relocation is explicit, preserves stable origin identity, and makes path-bound prior execution evidence stale.
- **GEN-INV-007 — Adapter monotonicity:** A target-specific result adapter may translate native outcomes but cannot waive global source, environment, policy, artifact, exit, or evaluator checks.
- **GEN-INV-008 — Native assurance coexistence:** AI-RAD references and integrity-binds native design/evidence artifacts without replacing their domain labels or inflating their claims.
- **GEN-INV-009 — Pinned dependency state:** A project-specific pinned submodule is part of governed state; a dirty, missing, or mismatched checkout denies.
- **GEN-INV-010 — Deterministic native validation:** A bounded native verifier that rewrites a committed derived artifact may pass only when before/after bytes and repository semantics are unchanged.

## Deterministic semantics

Decision-relevant semantics are the gate decision, ordered check names, pass/fail values and details, hashes, sizes, imported totals, stable IDs, and snapshot membership. Event timestamps and the current Git commit identifier may vary without changing adjudication. Unknown fields receive no permissive meaning.

## Automated test mapping

Core and attachment mappings remain the M3/M4 tests documented in Git history. M5 adds:

- EXE-INV-001/011: `test_source_change_after_evidence_denies`, `test_clean_attached_project_with_bound_evidence_allows`
- EXE-INV-002/010: `test_environment_change_denies`, `test_missing_target_environment_is_unable_and_denies`
- EXE-INV-003/004: `test_receipt_mutation_denies`, `test_failed_receipt_cannot_be_imported`
- EXE-INV-005: `test_artifact_substitution_denies`
- EXE-INV-006/007: `test_unknown_untracked_file_denies`, `test_reviewed_untracked_exception_allows`, `test_blanket_untracked_review_is_rejected`
- EXE-INV-008: `test_symlink_escape_is_hashed_as_metadata_and_denies`
- EXE-INV-009: `test_missing_submodule_checkout_denies`
- EXE-INV-012: `test_repeated_identical_execution_has_stable_input_identity_and_unique_receipts`

The external 12-scenario FlexKV matrix in `M5_PILOT_SCENARIOS.json` independently exercises all EXE invariants.

M6 adds cross-project evidence in `M6_PILOT_SCENARIOS.json`:

- GEN-INV-001/007: clean tnbench native-command baseline and four adapter-produced cases
- GEN-INV-002: `missing native environment`
- GEN-INV-003/010: bounded real/scratch adapter non-mutation checks
- GEN-INV-004: `unknown tracked implementation file`, `unknown untracked file`
- GEN-INV-005: distinct FlexKV and tnbench project IDs, states, receipts, and simultaneous final gates
- GEN-INV-006: `explicit repository relocation`
- GEN-INV-008: content-bound tnbench analysis, upstream pin, and claim-boundary evidence
- GEN-INV-009: `dirty pinned QAT submodule`
- INV-012: `repeated unchanged evaluation`
