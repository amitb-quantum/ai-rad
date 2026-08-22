# M4 Final Adjudication

## Decision

**PASS WITH LIMITATIONS**

AI-RAD can now govern an established FlexKV checkout while preserving the control-plane/data-plane boundary. External attachment, draft scope, explicit approval, direct baseline requirements, deterministic snapshots, imported JUnit, content-bound acceptance evidence, runtime uncertainty, evaluator identity, and fail-closed adjudication behaved as declared.

The limitations are about breadth, not a known false-authorization defect. The pilot intentionally ran only two bounded existing test files; it does not establish complete CUDA, scheduler, kernel, benchmark, performance, packaging, or hardware compatibility. The real checkout also remains policy-denied because of four pre-existing untracked files; the clean clone establishes the positive semantics without altering user state.

## Evidence summary

- AI-RAD implementation under evaluation: `584f49ace18c05805cb460d606582b0964111a37`
- FlexKV baseline SHA: `68056872e0c9004a005e539b4fb24c6d597242d4`
- Scratch pilot SHA: `68056872e0c9004a005e539b4fb24c6d597242d4`
- AI-RAD suite: 48 passed, 86% total coverage before closeout documentation
- Bounded FlexKV validation: 4 passed in the real checkout and 4 passed in the clean scratch clone
- Attached-project scenarios: 10/10 matched their declared semantics
- False ALLOW: 0
- False DENY: 0 where semantics were fully defined
- Semantic mismatches: 0
- FlexKV tracked/index modifications caused by attach, status, snapshot, evidence import, or gate: 0
- Remote pushes, tags, releases, and cross-environment installs: 0

The final closeout commit SHA is intentionally reported in the Windows handoff and completion response because a Git commit cannot contain its own SHA.

## What is now bound

The gate binds the target origin-derived identity, current root, target commit, clean-tree policy, approved source-pattern hash, complete tracked-file classification, governed file snapshot, intent, value hypothesis, requirements, acceptance criteria, specification freeze, JUnit source and totals, acceptance evidence, declared conda runtime, AI-RAD version, executable package digest, development Git SHA, attached schema, and policy version.

The executable package digest—not the development Git SHA alone—is the evaluator compatibility anchor. The Git SHA remains recorded provenance, so documentation-only AI-RAD commits do not unnecessarily invalidate identical executable policy code.

## Known limitations

- JUnit is the only attached-project machine-readable test importer; coverage and benchmark formats are not yet imported.
- M4 checks target conda environment availability but deliberately does not become a general command runner or attest how an arbitrary external JUnit file was executed beyond its recorded command and content bindings.
- Repositories without a Git origin fall back to a path-derived identity, so a move cannot be recognized automatically.
- Git submodule contents and symlink-target ownership need an explicit future scope policy; FlexKV contains no submodules in this pilot.
- Attached control state has atomic single-file writes but no cross-process locking or multi-file transaction journal.
- Runtime compatibility beyond environment existence is delegated to imported tests; M4 does not bind a complete conda package lock.
- The real FlexKV checkout cannot `ALLOW` until its owner resolves or intentionally changes the clean-tree policy for the pre-existing untracked files. AI-RAD did neither.

## M5 recommendation

Add a signed or CI-addressable execution receipt that binds the target command, environment export/lock digest, JUnit, and optional coverage evidence without turning AI-RAD into a general runner. Define explicit Git submodule/symlink scope semantics, add cross-process locking for external control state, and support a reviewed policy mechanism for clean-tree exceptions that cannot silently hide ungoverned implementation files.
