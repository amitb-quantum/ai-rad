# Changelog

All notable changes to AI-RAD are documented here. The format follows Keep a
Changelog principles, and the project intends to use Semantic Versioning after
the first public tag.

## [Unreleased]

### Security

- the generated-project `spec_drift` check denies unless the specification freeze
  lists every required specification file, including `REQUIREMENTS.yaml`.
  Previously a file that the freeze omitted could change without a denial; and
- malformed or unreadable project state denies with a new gate report, for both
  generated and attached projects. Previously some malformed fields stopped the
  gate with an error, which left an earlier `ALLOW` in `GATE_RESULT.json`;
- an invalid attached-project manifest also replaces `RELEASE_REPORT.md`, which
  previously kept its earlier decision;
- an attached-project manifest is invalid unless its project name and root are text; and
- both gates deny unless each requirement's `acceptance_test` names a criterion whose
  `requirement_ids` lists that requirement, and unless every criterion lists at least
  one. Previously a critical requirement could borrow another requirement's test.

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
