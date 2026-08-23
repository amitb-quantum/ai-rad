# M6 Final Adjudication

## Decision: PASS WITH LIMITATIONS

M6 establishes that AI-RAD can govern two materially heterogeneous real repositories without FlexKV path, package, or test-command assumptions. FlexKV remains a conventional Python application with pytest evidence and reviewed local files. tnbench is a clean research/adjudication repository with no package/test layout, an assertion-based standard-library verifier, committed scientific evidence, and a real pinned submodule. Both produce fail-closed 16-check adjudications through isolated external state.

Falcon was correctly rejected as a repository-root pilot rather than forced into a misleading scope. Its native assurance corpus is useful, but almost all of it is untracked beside a 6.3 GB in-repository environment. A scratch clone would not contain the project state described by the amendment, and blanket exceptions would weaken assurance.

The tnbench real and scratch validations each pass four native cases and three baseline requirements. The 12-scenario scratch matrix has zero false allows, zero false denials, and zero semantic mismatches. Its project-specific dirty-submodule scenario denies for both repository cleanliness and submodule consistency. Real tnbench, its QAT submodule, and real FlexKV remain unchanged.

## Limitations

- JUnit remains the only gate-eligible test-result representation; tnbench needs a narrow adapter.
- conda is still the only implemented runtime resolver, so non-conda portability is designed but not demonstrated.
- external/CI receipts have a minimum contract but no signature or admission implementation.
- the adapter proves bounded native assertions and integrity, not the missing scientific convergence sweep.
- coverage is not meaningful for tnbench's one native research verifier and was not claimed.
- Falcon needs a deliberate repository-boundary cleanup or committed assurance snapshot before an honest attachment pilot.

## Release posture and M7

This local result does not authorize a push, tag, publication, or release. None was performed.

Because two heterogeneous real repositories now pass with zero false allows across their declared adversarial matrices, M7 should be **PUBLIC RELEASE CANDIDATE PREPARATION**. M7 should focus on public terminology, README/quickstart, license and security/contribution policies, installation workflow, GitHub CI, a distributable example, documentation cleanup, and explicit v0.1.0 release criteria. It should also decide whether a minimal native-result adapter interface and one non-conda runner are required before public release authority.
