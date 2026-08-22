# M3 Final Adjudication

## Decision: PASS WITH LIMITATIONS

AI-RAD consistently governed the bounded approval-workflow pilot after evidence-driven remediation. It is suitable to proceed to an attached-project support milestone and another bounded pilot. It is not yet ready to become the control plane for a high-value existing repository or its own sole release authority.

## What was tested

- Frozen M2 baseline reproduction on Ubuntu 26.04 with Python 3.12.14.
- Independent `/home/manager/ai-rad-pilot` containing four promoted requirements, two critical requirements, four acceptance criteria, and eight application tests.
- Ten required scenarios: happy path, missing evidence, unresolved critical requirement, failed test, spec drift, evidence drift, malformed artifact, repeated commands, interrupted state, and post-evidence source change.
- Two additional denial checks: a failing JUnit artifact paired with manually claimed passes, and a changed/re-frozen specification paired with old evidence.
- Thirty-four AI-RAD tests mapped to seventeen invariant IDs, with warnings treated as errors.
- Wheel build/resource inspection, bytecode compilation, environment identity, Git cleanliness, and packaged schemas/templates.

## What failed initially

The pre-fix pilot produced three false `ALLOW` events:

1. manual passing totals contradicted a failing JUnit artifact;
2. acceptance evidence content changed after recording;
3. implementation changed after test evidence capture.

Final assessment also identified that re-freezing a changed specification could make old evidence appear current unless evidence was bound to the freeze.

## What was fixed

- Added deterministic `import-junit`; manual `record-tests` data is diagnostic and never gate-eligible.
- Added SHA-256 and byte-size binding for JUnit and acceptance evidence sources.
- Added a deterministic SHA-256 snapshot of `04_implementation` and `05_tests` at test import.
- Bound test and acceptance evidence to the exact `SPEC_FREEZE.json` hash.
- Added an eighth gate check for evaluated-source binding.
- Made exact repeated JUnit imports, acceptance records, verification, and freezes idempotent.
- Added flushed same-directory temporary writes with atomic replacement for controlled YAML/JSON/report artifacts.
- Added stable invariants and behavior-oriented tests for denial, purity, determinism, recovery, explainability, and bindings.

## Final results

- Required scenarios: 10/10 behaved as expected.
- Additional denial checks: 2/2 denied.
- Happy path: `ALLOW`.
- Final false `ALLOW`: 0.
- Final false `DENY`: 0.
- Final ambiguous outcomes: 0.
- Final uncontrolled crashes: 0.
- AI-RAD tests: 34 passed, 0 failed.
- Coverage: 85%.
- Pilot tests: 8 passed, 0 failed.
- Wheel SHA-256: `2631c803da14f8e5e13792b3da7fc07f3ee7c81c738df30e6a7fa1a8c6257429`.
- Decision-relevant repeated status and gate semantics: identical.

## Evidence-to-state conclusion

Within a generated AI-RAD project, release evidence is now bound to:

- the exact specification freeze;
- JUnit and acceptance evidence content;
- governed implementation and test files under `04_implementation` and `05_tests`.

Changes in any bound input produce `DENY`. This is materially stronger than Git cleanliness alone and works even outside a Git repository.

## Remaining limitations

- Governed source scope is convention-based and limited to `04_implementation` and `05_tests`; existing repositories need declarative attached-project scope.
- The JUnit importer is deliberately minimal; coverage XML and other result formats are not supported.
- Discovery promotion uses durable atomic writes per artifact but is not a journaled/locked multi-file transaction.
- Human acceptance is metadata, not a configurable mandatory policy.
- There is no direct structured path for requirements known before prototyping.
- AI-RAD self-governance remains shadow mode because evaluator bootstrapping is not independently trusted.

## Larger-pilot readiness

AI-RAD is ready to govern another bounded pilot after attached-project scope is implemented and tested. It should not yet be attached to Xentra or another high-value repository.

## Recommended M4: attached-project support

M3 proved that generated-project conventions can bind source reliably, but they do not describe an existing repository. M4 should design the smallest declarative attached-project manifest for:

- governed implementation and test path scopes;
- AI-RAD artifact location outside or inside the target repository;
- evaluator version pinning;
- direct baseline requirement authoring;
- Git/worktree metadata as explanatory provenance, not a substitute for content hashes.

Validate that design on a second bounded repository before considering a larger real-project pilot or public-release work.

