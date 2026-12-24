# Changelog

All notable changes to AI-RAD are documented here. The format follows Keep a
Changelog principles, and the project intends to use Semantic Versioning after
the first public tag.

## [0.1.2] - Unreleased

**Versions 0.1.0 and 0.1.1 could wrongly return `ALLOW`.** An `ALLOW` from either
version does not rule out the cases below. Upgrade and run the gate again.

### Security

The release gate returned `ALLOW`, with exit status 0, in these cases. It now returns
`DENY`:

- generated projects: a required specification file, such as `REQUIREMENTS.yaml`, was
  missing from the specification freeze. The file could then be rewritten after
  the freeze without a denial;
- generated and attached projects: a requirement named an `acceptance_test` that did not
  list that requirement. A critical requirement could borrow another requirement's
  test and be allowed with no evidence of its own;
- attached projects: a criterion's `requirement_ids` was missing or empty; and
- attached projects: the manifest's project name was not text.

In these cases the gate did not return `ALLOW`, but an earlier `ALLOW` stayed on disk.
Anything that read the saved files instead of the exit status could be misled:

- generated and attached projects: some malformed fields, such as a blank
  `requirement_ids`, stopped the gate with an error, and `GATE_RESULT.json` and
  `RELEASE_REPORT.md` kept their earlier decision. A check that cannot be evaluated
  now denies, and both files are replaced; and
- attached projects: an invalid manifest updated `GATE_RESULT.json` but not
  `RELEASE_REPORT.md`.

### Fixed

- one malformed attached-project manifest no longer stops the gate for other attached
  projects.

### Upgrading

- attached projects: evidence is bound to the exact AI-RAD package, so every project
  denies until `bind-evaluator`, `freeze-spec`, `capture-execution`, `import-junit`,
  and `record-evidence` have been run again;
- generated projects: if the freeze left out a specification file, run `freeze-spec`,
  repeat the evidence, and bind the release artifact again; and
- requirements that shared a test need that test's `requirement_ids` to list them all.

### Known limitations

- if an attached project's manifest cannot be read, or its project can no longer be
  found, the gate exits with status 2 and an earlier `ALLOW` stays on disk. Use
  the exit status, not only the saved files.

## [0.1.1] - Unreleased

### Added

- deterministic `bind-release-artifact` capture under generated-project release
  assurance state, binding artifact bytes to governed source, specification
  freeze, and evidence state.

### Security

- the `release_artifact_binding` gate check fails closed on missing, changed, or
  malformed release artifacts and on source, specification, or evidence drift;
- this continuity binding does not provide signed-runner, adversarial-execution,
  or proof-that-tests-ran-against-the-artifact guarantees.

## [0.1.0] - Unreleased release candidate

### Added

- generated-project lifecycle with discovery promotion, specification freeze,
  JUnit evidence import, evidence binding, and a fail-closed release gate;
- attached-project governance with external state and approved source scope;
- evaluator, environment, repository-policy, and execution-receipt bindings;
- reviewed handling of release-irrelevant untracked files;
- heterogeneous pilot coverage and portable bounded argv execution; and
- public quickstart, threat model, CI workflow, contribution and security policy,
  and release-candidate audit evidence.

### Security

- stale specification, implementation, test, evidence, evaluator, environment,
  repository-policy, and execution-context bindings deny release;
- manual test totals are diagnostic and cannot authorize a gate; and
- errors and unevaluable required checks fail closed.

### Known limitations

- the supported release-candidate platform is Ubuntu 26.04 LTS and Python 3.12;
- attached execution receipts require an existing named conda environment;
- the runner is not a security sandbox and receipts are not cryptographically signed;
- no PyPI package, public repository, release, or `v0.1.0` tag exists yet.
