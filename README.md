# AI-RAD

**Evidence-driven development assurance framework for AI-assisted software.**

> The code may be vibe-coded. The release is not.

AI-RAD separates generation authority from release authority. People and AI tools
can iterate quickly, but a release decision is made from explicit requirements,
frozen specifications, test evidence, source bindings, and a fail-closed gate.
It supports projects created with AI-RAD and existing Git repositories governed
through external control state.

AI-RAD does not prove that software is secure, correct, or fit for a particular
purpose. It does make a bounded release decision reproducible and makes missing,
stale, or ambiguous evidence visible as `DENY`.

## What it does

- promotes prototype discoveries into linked requirements and acceptance criteria;
- freezes authoritative specifications with SHA-256 bindings;
- imports test results from the JUnit artifact that was actually produced;
- detects implementation, test, specification, and evidence drift;
- attaches to existing Git repositories without requiring an AI-RAD directory layout;
- captures bounded conda execution receipts for attached-project evidence; and
- evaluates deterministic, fail-closed release gates with human and machine reports.

The core lifecycle is:

`intent -> prototype -> discovery -> specification -> implementation -> evidence -> release gate`

## The signal AI-RAD adds

This is real output from the included approval example after governed source is
changed. Its two tests still pass, but the imported evidence describes the old
source snapshot:

```text
$ python -m pytest 05_tests -q
..                                                                       [100%]
2 passed in 0.00s

$ airad gate
PASS  required_artifact_completeness: all required artifacts are complete
PASS  schema_validity: all structured artifacts validate
PASS  acceptance_criteria_validity: all links are valid
PASS  test_results: importer=junit, passed=2, failed=0, errors=0, skipped=0, source bound: 06_evidence/pytest.xml, specification freeze binding matches
FAIL  evaluated_source_binding: governed implementation or tests changed after test capture
PASS  unresolved_critical_requirements: no unresolved critical requirements
PASS  evidence_completeness: all criteria have content-bound passing evidence
PASS  spec_drift: no drift from frozen specification

PRODUCTION GATE: DENY
```

**The tests still pass. AI-RAD still refuses the release.** After tests are
recaptured and imported against the changed source, the same check reports
`SHA-256 snapshot matches 2 governed files` and the gate reports
`PRODUCTION GATE: ALLOW`. The complete unedited terminal record is in the
[demo transcript](examples/approval-workflow/TRANSCRIPT.txt).

## Install from a source checkout

AI-RAD 0.1.0 is currently an untagged release candidate. It has not been
published to PyPI.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install .
airad --help
```

The native AI-RAD project workflow does not require conda. Conda is required
only for attached-project execution attestation in 0.1.0. The primary validated
development platform for 0.1.0 is Ubuntu 26.04 LTS with Python 3.12.

For development and the runnable example:

```bash
python -m pip install -e ".[test]"
python examples/approval-workflow/run_demo.py
```

The example creates a project in a temporary directory, obtains `ALLOW`, changes
governed source without changing the passing tests, observes `DENY`, recaptures
the test evidence, and returns to `ALLOW`. See the exact commands and expected
signals in [the quickstart](docs/QUICKSTART.md).

## Minimal workflow

```bash
airad init my-project
cd my-project
airad status                         # incomplete projects fail closed
airad discover "An approver MUST NOT approve their own request." \
  --class authorization --severity critical
airad promote DISC-001 \
  --verification "Attempt self-approval and assert that it is denied."
# Complete the generated intent and specification artifacts, then add code/tests.
airad verify-requirement BR-001
airad freeze-spec
pytest --junitxml=06_evidence/pytest.xml
airad import-junit 06_evidence/pytest.xml \
  --command "pytest --junitxml=06_evidence/pytest.xml"
airad record-evidence TEST-BR-001 --result PASS \
  --source 06_evidence/TEST-BR-001.md
airad gate
```

`airad gate` writes `07_release/GATE_RESULT.json` and
`07_release/RELEASE_REPORT.md`. It exits `0` only for `ALLOW`, `1` for `DENY`,
and `2` for usage or evaluation errors. The gate never executes the command
recorded with imported JUnit evidence.

## Architecture

```text
             AI-assisted development
                       |
                       v
                Project repository
                  /          \
             source          evidence
                  \          /
                   v        v
                     AI-RAD
              requirements + specification
              provenance + source binding
              environment + evaluator binding
              receipts + evidence integrity
              assurance policy
                       |
              +--------+----------------+
              v        v                v
            ALLOW     DENY     UNABLE_TO_EVALUATE
```

`UNABLE_TO_EVALUATE` is an explicit attached-project check status. Any required
check with that status still produces an overall `DENY`; uncertainty never
becomes release authority.

## Why not just CI/CD?

Conventional CI/CD is essential and usually answers questions such as: did the
project build, did the configured tests pass, and can it be packaged or deployed?
AI-RAD starts where a passing test result usually ends. It asks whether those
results are bound to the declared intent, requirements, frozen specification,
current governed source, execution environment, test artifacts, external
evidence, evaluator identity, and repository policy. AI-RAD can run inside CI,
but it is not a build system, deployment system, or replacement for CI/CD.

## Attached repositories

`airad attach` keeps assurance state outside the target repository, classifies
the governed source set, and starts in draft mode. The current execution-receipt
runner uses a named conda environment and a bounded argv; it does not provide an
OS sandbox. Read [attached-project architecture](docs/ATTACHED_PROJECTS.md),
[execution attestation](docs/EXECUTION_ATTESTATION.md), and the
[threat model](docs/THREAT_MODEL.md) before using it for release decisions.

## Documentation

- [Quickstart and real denial/remediation demo](docs/QUICKSTART.md)
- [Methodology](docs/methodology.md)
- [Architecture and trust boundaries](docs/ARCHITECTURE.md)
- [Assurance invariants](docs/ASSURANCE_INVARIANTS.md)
- [Repository policy](docs/REPOSITORY_POLICY.md)
- [Known limitations](docs/LIMITATIONS.md)
- [Documentation map and milestone history](docs/README.md)
- [0.1.0 release criteria](docs/V0_1_RELEASE_CRITERIA.md)
- [M7 public repository audit](docs/M7_PUBLIC_REPOSITORY_AUDIT.md)

## Dogfooding history

M3 found three real false-`ALLOW` defects while AI-RAD governed an independent
approval workflow: contradictory manual test totals, evidence changed after
capture, and implementation changed after testing. Those were treated as
assurance defects, not demo exceptions. M3–M6 added artifact-bound JUnit import,
source snapshots, specification/evidence binding, attached-project support,
execution receipts, environment attestation, reviewed repository exceptions,
and symlink/submodule semantics. Final bounded adversarial reruns against FlexKV
and tnbench recorded `false ALLOW = 0`. This is evidence for those declared
scenarios, not formal proof that no undiscovered bypass exists.

## Project status

AI-RAD is at the 0.1.0 release-candidate stage. The current implementation has
been dogfooded against two heterogeneous existing repositories and an adversarial
approval-workflow pilot. See [CHANGELOG.md](CHANGELOG.md) and the
[M7 release-candidate adjudication](docs/M7_PUBLIC_RELEASE_CANDIDATE.md) for the
validated scope, evidence, and known limitations.

AI-RAD is not currently published to PyPI.

## Contributing and security

Contributions are welcome under [CONTRIBUTING.md](CONTRIBUTING.md) and
[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Report vulnerabilities according to
[SECURITY.md](SECURITY.md). AI-RAD is licensed under the
[Apache License 2.0](LICENSE).
