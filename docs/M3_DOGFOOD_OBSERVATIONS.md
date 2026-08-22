# M3 Dogfood Observations

The independent pilot is `/home/manager/ai-rad-pilot`, an eight-test in-memory approval workflow with four promoted requirements. Pre-fix scenario evidence is preserved in `m3_results/INITIAL_SCENARIOS.json` at pilot commit `9390136fd9f66c9b8bc8196247e890d1f3b0497b`.

## DOG-001 — Project initialization and artifact sequence are natural

- Workflow step: intent through specification
- Expected behavior: a bounded project can express intent, value, prototype learning, requirements, and criteria without custom integration
- Observed behavior: the generated layout and content-based status made missing work visible; the lifecycle order was understandable
- Severity: LOW
- Blocks trustworthy adjudication: no
- Candidate remedy: retain the lifecycle and improve documentation from later findings rather than restructure it

## DOG-002 — Manual test totals can contradict the test artifact

- Workflow step: tests to evidence
- Expected behavior: a JUnit report containing a failure cannot support `ALLOW`
- Observed behavior: `record-tests --passed 8 --failed 0` plus a JUnit file declaring one failure produced `ALLOW`
- Severity: RELEASE-BLOCKING
- Blocks trustworthy adjudication: yes; false `ALLOW`
- Candidate remedy: deterministic JUnit XML import and a gate requirement for importer-derived results

## DOG-003 — Recorded evidence is not bound to its content

- Workflow step: evidence to gate
- Expected behavior: changing a recorded acceptance evidence file invalidates the decision
- Observed behavior: only source-path existence was checked; modifying the evidence content after recording still produced `ALLOW`
- Severity: RELEASE-BLOCKING
- Blocks trustworthy adjudication: yes; false `ALLOW`
- Candidate remedy: record SHA-256 and byte size for every evidence source and verify both at gate time

## DOG-004 — Evaluated implementation and tests are not bound to test evidence

- Workflow step: implementation/tests to evidence
- Expected behavior: changing governed source or tests after test capture invalidates the decision
- Observed behavior: modifying `04_implementation/approval_workflow.py` after evidence capture still produced `ALLOW`
- Severity: RELEASE-BLOCKING
- Blocks trustworthy adjudication: yes; false `ALLOW`
- Candidate remedy: record and verify a deterministic source snapshot over `04_implementation` and `05_tests`

## DOG-005 — Re-recording identical acceptance evidence creates duplicates

- Workflow step: evidence capture
- Expected behavior: repeating an unchanged command is idempotent or explicitly rejected
- Observed behavior: identical `record-evidence` calls appended duplicate records with new timestamps
- Severity: MEDIUM
- Blocks trustworthy adjudication: no, but it creates audit noise and makes latest-result semantics easier to misuse
- Candidate remedy: exact content-bound repeats should be no-ops; changed results or sources should remain append-only history

## DOG-006 — Repeated test recording and freezing mutate timestamp-only metadata

- Workflow step: evidence capture and specification freeze
- Expected behavior: repeated commands distinguish semantic changes from metadata changes
- Observed behavior: identical `record-tests` and `freeze-spec` calls rewrote their artifacts solely because timestamps changed
- Severity: LOW
- Blocks trustworthy adjudication: no
- Candidate remedy: make unchanged freeze and importer operations idempotent where practical; document timestamps as nondeterministic metadata

## DOG-007 — Status and gate decisions are semantically deterministic

- Workflow step: status and release adjudication
- Expected behavior: unchanged state yields identical decision-relevant output
- Observed behavior: repeated status payloads matched exactly; repeated gate payloads matched after removing `evaluated_at`
- Severity: LOW (positive control)
- Blocks trustworthy adjudication: no
- Candidate remedy: formalize semantic projection and test it as an invariant

## DOG-008 — Missing, malformed, and partially written canonical state fails closed

- Workflow step: validation and gate
- Expected behavior: malformed controlled state denies without an accidental allow or uncontrolled crash
- Observed behavior: missing evidence, malformed JSON, unresolved critical requirements, failed tests, spec drift, and truncated canonical requirements all produced explicit `DENY`; restoring the canonical artifact recovered cleanly
- Severity: LOW (positive control)
- Blocks trustworthy adjudication: no
- Candidate remedy: retain the behavior and add invariant tests

## DOG-009 — Orphan temporary files are safely ignored, but multi-file promotion is not transactional

- Workflow step: discovery promotion and interrupted update
- Expected behavior: an interrupted write cannot create ambiguous authoritative state
- Observed behavior: an orphan dot-prefixed temporary file did not affect the valid canonical artifact; however, promotion updates discoveries, requirements, and acceptance criteria sequentially
- Severity: HIGH
- Blocks trustworthy adjudication: not currently; partial canonical state denies, but recovery is manual
- Candidate remedy: strengthen durable atomic writes now and defer a journaled multi-file transaction until a reproducible interruption test can exercise it

## DOG-010 — Human acceptance has no project policy

- Workflow step: acceptance evidence
- Expected behavior: projects can state whether human acceptance is mandatory
- Observed behavior: `human_acceptance` is recorded but never policy-relevant; the pilot used it voluntarily
- Severity: MEDIUM
- Blocks trustworthy adjudication: no for this pilot because human review was explicitly recorded
- Candidate remedy: document the design requirement; defer policy implementation until a larger pilot establishes project-specific needs

## DOG-011 — Baseline requirements must masquerade as prototype discoveries

- Workflow step: specification authoring
- Expected behavior: both known-at-intent requirements and prototype discoveries receive stable IDs and acceptance links
- Observed behavior: the only structured requirement creation path is `discover` then `promote`, so four already-known business rules were recorded as discoveries
- Severity: MEDIUM
- Blocks trustworthy adjudication: no
- Candidate remedy: capture a future attached-project/direct-requirement authoring requirement; do not add `attach` or a new command during M3

## DOG-012 — Current lifecycle remains useful but source binding belongs between tests and evidence

- Workflow step: methodology evaluation
- Expected behavior: the lifecycle identifies the state actually adjudicated
- Observed behavior: the original stages remain coherent, but “Tests -> Evidence” lacked an explicit evaluated-source binding
- Severity: HIGH
- Blocks trustworthy adjudication: yes through DOG-004
- Candidate remedy: treat evaluated-source snapshotting as part of evidence capture, not as a new lifecycle stage

## Pre-fix metrics

- Promoted discoveries: 4
- Requirements: 4
- Critical requirements: 2
- Acceptance criteria: 4
- Application tests: 8
- Required scenarios: 10
- Deliberate deny checks: 8
- False `ALLOW` events: 3
- Crash events: 0
- Workflow defects recorded: 12 (3 release-blocking, 2 high, 3 medium, 4 low/positive)

## M3 disposition

- Fixed: DOG-002, DOG-003, DOG-004, DOG-005, DOG-006, and DOG-012.
- Partially mitigated: DOG-009; individual writes are durable and atomic, while journaled multi-file promotion remains deferred.
- Retained positive controls: DOG-001, DOG-007, and DOG-008.
- Deferred with explicit design requirements: DOG-010 human policy and DOG-011 direct/attached requirement authoring.
- Additional final-assessment fix: all evidence is bound to the exact specification freeze, so re-freezing changed specifications invalidates older evidence.
