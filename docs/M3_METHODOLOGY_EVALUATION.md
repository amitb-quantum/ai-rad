# M3 Methodology Evaluation

## Conclusion

Dogfooding did not falsify the purpose of any original lifecycle stage. It did falsify the idea that the stages are a simple one-way checklist and exposed missing controls between specification, implementation, tests, and evidence.

## Recommended lifecycle

`Intent -> Value Hypothesis -> Prototype <-> Discovery -> Specification + Acceptance Criteria -> Specification Freeze -> Implementation -> Test Execution -> Bound Evidence -> Release Gate`

The changes are clarifications with two explicit controls:

- add `Specification Freeze` after the authoritative requirements and acceptance criteria are ready;
- rename executed `Tests` to `Test Execution` and `Evidence` to `Bound Evidence` to make source/specification binding explicit.

Prototype and discovery form a feedback loop. Implementation or test failures may return to discovery and specification; after a specification change, a new freeze and new evidence are required.

## Stage decisions

- Intent: retain. It constrained the pilot and prevented application overbuilding.
- Value hypothesis: retain. It made risk reduction and the kill condition explicit despite no commercial goal.
- Prototype: retain, but treat it as optional and iterative rather than a release input.
- Discovery: retain as a loop, not a one-time phase. Direct authoring of requirements known at intent remains a future need.
- Specification and acceptance criteria: retain and complete before the release-candidate freeze.
- Specification freeze: make explicit. Evidence is now cryptographically bound to the exact freeze.
- Implementation: retain. Governed source scope must be explicit for attached projects.
- Test execution: retain. Gate-relevant totals must come from a deterministic importer, not manual claims.
- Bound evidence: retain with source hashes, byte sizes, evaluated-source snapshot, and freeze hash.
- Release gate: retain as fail closed and explainable.

No stage should be removed or combined. Human authority is cross-cutting policy, not another automatic lifecycle stage.

## Falsified assumptions

- File existence plus manually entered totals is not sufficient evidence.
- An evidence path is not an evidence binding.
- Specification drift detection alone is insufficient if a changed spec can be re-frozen while retaining old evidence.
- A generated-project directory convention does not yet solve governance for an existing external repository.
- Repeated commands need explicit semantic/idempotence rules even when decisions happen to remain stable.

