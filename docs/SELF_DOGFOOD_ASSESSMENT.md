# AI-RAD Self-Dogfood Assessment

## Mode and boundary

This assessment is shadow mode only. The authoritative `/home/manager/ai-rad` repository was not restructured into a generated AI-RAD project, and AI-RAD's own gate is not recursively authoritative over its M3 release decision.

## What works

- The project's intent and value can be expressed from the README, methodology, M3 baseline, dogfood observations, and development assurance invariants.
- Stable requirements can be derived from invariant IDs, while pytest tests provide executable acceptance evidence.
- The wheel hash, packaged-resource listing, Git commits, external pilot results, and environment provenance are concise machine-readable evidence.
- M3's commit sequence demonstrates the intended progression: baseline, observations, evidence-driven fixes, rerun, and adjudication.
- The external pilot provides evidence independent of AI-RAD's source repository and prevents self-description from being the only proof.

## What becomes circular

- The evaluator under test would adjudicate changes to its own evaluator logic. A bug in the new gate could approve the same bug.
- Tests exercise the installed editable source, so executable and subject are not independently versioned during development.
- A self-gate report stored in the governed repository changes repository state and can create ceremonial commit/report loops.
- Freezing a self-spec cannot by itself establish that the gate implementation correctly interprets that spec.

Recursive authority would require a previously trusted AI-RAD version, an independently pinned runner or review process, and a clear bootstrap/update rule. M3 does not provide those controls.

## Which evidence is meaningfully independent

- The approval-workflow pilot's Git history, JUnit report, scenario JSON, and deliberate failure outcomes.
- The wheel SHA-256 and inspection of installed package resources.
- Git object IDs and clean-status checks produced outside the Python package.
- Human review of invariant definitions, finding severity, and residual limitations.

Pytest results for AI-RAD are valuable but not fully independent because the test harness and implementation share a repository and environment.

## Which decisions require human authority

- Whether the methodology's residual limitations are acceptable for the next pilot.
- Whether a change to gate semantics preserves the intended assurance policy.
- Whether human acceptance should be mandatory for a particular project.
- Which source paths are in scope for an attached project.
- Whether to trust a new evaluator version as the bootstrap authority for later self-governance.

## Assurance versus ceremony

Shadow self-dogfooding increased assurance in M3 because it forced explicit baselines, invariant traceability, external pilot evidence, and limitations. Making the current repository recursively authoritative now would add more ceremony than independent assurance. The useful next step is to keep a shadow governance bundle and revisit authoritative self-governance only after attached-project support can pin the evaluator version and governed source scope.

## Conclusion

AI-RAD can represent its own intent, requirements, tests, evidence, Git state, and release criteria in shadow mode. It should not yet be its own sole release authority.
