# AI-RAD 0.1.0 release criteria

These criteria define readiness to create a public repository, tag `v0.1.0`,
publish a package, or announce a release. M7 prepares evidence but intentionally
performs none of those external actions.

## Candidate acceptance criteria

- [x] Ubuntu 26.04 baseline reproduces from the inherited M6 commit.
- [x] All tests pass with warnings treated as errors and coverage at or above 80%.
- [x] Source and bytecode compilation succeed.
- [x] Wheel and source distribution build without warnings or missing package data.
- [x] The wheel installs in a new Python 3.12 virtual environment without conda.
- [x] `airad --help`, generated-project initialization, and the public demo work
  from the installed wheel.
- [x] The demo proves a real `ALLOW -> DENY -> ALLOW` sequence after source drift.
- [x] All four inherited FlexKV and tnbench real/scratch gates still return `ALLOW`.
- [x] The public tracked-file audit finds no secrets, private-only dependencies,
  oversized artifacts, unsafe symlinks, or unexplained machine-specific paths.
- [x] Every repository-local Markdown link resolves.
- [x] README, quickstart, architecture, threat model, limitations, contribution,
  security, conduct, license, and changelog files are complete and consistent.
- [x] Version metadata consistently identifies 0.1.0 and the Apache-2.0 license.
- [x] The GitHub Actions workflow is syntactically valid and mirrors the local
  Ubuntu 26.04 release checks.
- [x] `provenance/M7_FINAL_RUN.yaml` records exact final evidence and hashes.
- [x] The final worktree is clean and the Windows handoff names the final commit.

The final two checks are satisfied by the M7 attestation commit and external
Windows handoff. Their evidence is not an authorization to perform a public action.

## Versioning expectation

AI-RAD intends to follow Semantic Versioning after the first public tag. Before
1.0, minor releases may make documented breaking changes to artifact schemas or
CLI behavior; patch releases should remain compatible and address defects. Any
decision-semantic or schema change requires explicit migration guidance and fresh
evidence rather than silent reinterpretation of older records.

## Promotion hold points

The following remain mandatory after M7 and require explicit human authority:

1. Review the final public diff and M7 adjudication.
2. Choose the public GitHub owner/name and configure private vulnerability reporting.
3. Create the public repository and verify the first hosted Ubuntu 26.04 CI run.
4. Confirm package ownership, trusted publishing, and recovery controls for PyPI.
5. Tag the reviewed commit as `v0.1.0`, build from that tag, and compare artifact hashes.
6. Publish and announce only after the hosted checks and artifact review pass.

No release gate produced by AI-RAD authorizes these external actions by itself.
