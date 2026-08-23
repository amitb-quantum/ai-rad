# M5 Final Adjudication

## Decision: PASS WITH LIMITATIONS

M5 establishes materially stronger provenance for attached-project evidence. AI-RAD now owns the bounded test invocation, records exact execution and target-environment facts, integrity-binds receipt artifacts, enforces current-state compatibility, and applies explicit repository semantics to untracked paths, symlinks, and submodules. Unit/integration tests and the 12-scenario FlexKV pilot agree with the intended fail-closed policy, and both real and clean-scratch FlexKV checkouts allow without target mutation.

The limitations prevent an unconditional pass. Environment attestation is not a reproducible binary image or signed SBOM; ambient services, drivers, hardware, and network dependencies are only partially represented; the supported runner is intentionally conda-specific; and a valid JUnit receipt proves execution/integrity rather than test adequacy. Human review remains authoritative for exception rationale, governed scope, and evaluator-policy changes.

## Release posture

This adjudication supports completing M5 development in the local AI-RAD repository. It does not authorize publishing, tagging, pushing, or releasing. No such operation was performed.

## Recommended M6

Pilot a second, heterogeneous attached repository with a different project layout and test stack. Use it to challenge policy portability, non-conda runner design, submodule behavior under real use, and independently signed or externally produced execution attestations before broadening authority.
