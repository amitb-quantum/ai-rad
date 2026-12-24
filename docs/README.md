# Documentation map

## Start here

- [Quickstart](QUICKSTART.md) — install from source and run the real
  `ALLOW -> DENY -> ALLOW` example.
- [Methodology](methodology.md) — the lifecycle and release-authority thesis.
- [Architecture](ARCHITECTURE.md) — generated and attached project flows.
- [Threat model](THREAT_MODEL.md) — trust boundaries, attacks, and residual risk.
- [Limitations](LIMITATIONS.md) — what 0.1.2 does not claim.

## Assurance model

- [Assurance invariants](ASSURANCE_INVARIANTS.md)
- [Release gate details](release-gate.md)
- [Status semantics](status-semantics.md)
- [Discovery promotion](discovery-promotion.md)
- [Attached projects](ATTACHED_PROJECTS.md)
- [Execution attestation](EXECUTION_ATTESTATION.md)
- [Repository policy](REPOSITORY_POLICY.md)

## Release preparation

- [0.1.0 release criteria](V0_1_RELEASE_CRITERIA.md)
- [M7 public release-candidate adjudication](M7_PUBLIC_RELEASE_CANDIDATE.md)
- [M7 public tracked-file audit](M7_PUBLIC_REPOSITORY_AUDIT.md)
- [Changelog](../CHANGELOG.md)

## Milestone history

Files named `M3_*` through `M6_*`, `SELF_DOGFOOD_ASSESSMENT.md`,
`DEVELOPMENT_ASSURANCE_INVARIANTS.md`, and `CONTROL_PLANE_INVARIANTS.md` preserve
the project's design and pilot record. Their terminology and local paths are
historical evidence, not current installation guidance. The current public
vocabulary is “development assurance framework”; “control plane” is not the
primary product description.

The `provenance/` directory contains immutable local run records. Absolute paths,
commit identities, and environment prefixes there are reproducibility metadata;
they are not portable defaults.
