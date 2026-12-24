# AI-RAD

**An evidence-driven development assurance framework for serious AI-assisted software development.**

> **The code may be vibe-coded. The release is not.**

[![CI](https://github.com/amitb-quantum/ai-rad/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/amitb-quantum/ai-rad/actions/workflows/ci.yml)
[![Version](https://img.shields.io/badge/version-v0.1.2-green)](https://github.com/amitb-quantum/ai-rad)
[![Python](https://img.shields.io/badge/Python-3.12-blue)](pyproject.toml)
[![License](https://img.shields.io/badge/License-Apache--2.0-blue)](LICENSE)
[![Release Gate](https://img.shields.io/badge/Release%20Gate-Fail--Closed-critical)](docs/ASSURANCE_INVARIANTS.md)

AI-RAD starts from a simple premise: **vibe coding is not the problem**.

Professional developers increasingly use AI coding agents to turn intent into working software at extraordinary speed. That is useful. It is also the natural continuation of Rapid Application Development: build quickly, interact with something real, learn what the requirements actually are, and iterate.

The failure mode is what happens next:

```text
prompt -> plausible code -> tests pass -> looks good -> ship
```

When generation, validation, and release authority collapse into the same loop, fast software can become **AI slop**: code that looks complete without a durable chain from human intent to requirements, evidence, and the exact artifact being released.

AI-RAD is an alternative development framework for AI-native and vibe-coded projects that preserves the speed of AI-assisted construction while adding the checks and balances needed to earn release authority.

```text
intent
  -> rapid prototype
  -> discoveries
  -> requirements
  -> frozen specification
  -> implementation
  -> tests + evidence
  -> source/environment/evaluator binding
  -> release adjudication
```

**AI-RAD separates generation authority from release authority.**

AI agents are allowed to move fast. The release still has to make its case.

## Founding principle: vibe coding with intent

The original insight behind RAD was that users often do not fully know what they want until they can see and interact with something. AI coding agents make that discovery loop dramatically cheaper: an idea can become a functioning prototype in minutes instead of weeks.

AI-RAD treats that as a strength, not a defect.

But it draws a hard boundary between **prototype success** and **release readiness**:

| AI-native development step | AI-RAD interpretation |
| --- | --- |
| Human describes the problem, value, architecture, and constraints | **Intent** |
| AI rapidly builds something usable | **Prototype** |
| Interaction exposes missing rules and edge cases | **Discovery** |
| Discoveries become durable requirements and acceptance criteria | **Specification** |
| AI/humans implement against the declared intent | **Construction** |
| Tests and artifacts demonstrate what actually happened | **Evidence** |
| Source, spec, environment, evidence, and evaluator are bound together | **Assurance** |
| The declared conditions are satisfied | **ALLOW** |
| Evidence is stale, contradictory, incomplete, or mismatched | **DENY** |

The goal is not to make AI coding slower. The goal is to stop **“looks right”** from becoming a release criterion.

## What AI-RAD is trying to prevent

AI-RAD is designed for the gap between productive AI-assisted development and ungoverned AI output.

It is specifically meant to catch situations such as:

- tests pass, but the implementation changed after the tests were recorded;
- evidence exists, but the evidence file changed after capture;
- a specification was frozen, then silently drifted;
- a critical requirement remains unresolved even though the test suite is green;
- test results describe a different source snapshot from the code being released;
- a target environment changed while retaining the same environment name;
- an attached repository contains unknown or unreviewed release-relevant state;
- a validation artifact is well-formed but cannot be tied to the evaluated execution.

In those cases, AI-RAD fails closed.

It does **not** ask whether the software *looks finished*. It asks whether the available evidence is sufficient to justify advancement of the exact governed state.

## The signal AI-RAD adds

This is real output from the included approval-workflow example after governed source is changed. The application's tests still pass, but the imported test evidence describes the previous source snapshot:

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

**The tests still pass. AI-RAD still refuses the release.**

After the tests are recaptured and imported against the changed source, the same check reports `SHA-256 snapshot matches 2 governed files` and the gate reports:

```text
PRODUCTION GATE: ALLOW
```

The complete unedited terminal record is in the [demo transcript](examples/approval-workflow/TRANSCRIPT.txt).

## What it does

AI-RAD provides development assurance around both AI-RAD-native projects and existing Git repositories.

It can:

- capture intent and a value hypothesis before implementation becomes the center of gravity;
- promote prototype discoveries into stable requirements and acceptance criteria;
- freeze authoritative specifications with SHA-256 bindings;
- import the JUnit artifact that was actually produced instead of trusting a hand-entered test summary;
- bind test/evidence state to governed source snapshots;
- detect implementation, test, specification, and evidence drift;
- attach to existing Git repositories without forcing an AI-RAD directory layout;
- classify governed, generated, excluded, and unknown repository state;
- capture bounded conda execution receipts and environment attestations for attached projects;
- bind adjudications to evaluator identity and repository policy; and
- produce deterministic, fail-closed human- and machine-readable release decisions.

The core lifecycle is:

```text
intent -> prototype -> discovery -> specification -> implementation -> evidence -> release gate
```

## Attach an existing project

AI-RAD can wrap an existing Git repository without moving its source, changing its directory layout, or installing AI-RAD into the target project's environment.

A typical attached-project flow starts like this:

```bash
# From the AI-RAD environment
airad attach /path/to/repository --conda-env project-env --name my-app

airad attached
airad status my-app

# Review the generated source classification before approving it.
airad approve-scope my-app
airad snapshot my-app

# Record an existing project requirement honestly as baseline provenance.
airad baseline-requirement my-app \
  "The verifier MUST reject an invalid result." \
  --class reliability \
  --severity critical \
  --verification "Run the repository-native negative test."

airad verify-requirement BR-001 --project my-app
airad freeze-spec --project my-app

# After native validation/evidence capture:
airad gate my-app
```

For receipt-bound execution and JUnit import, see [attached projects](docs/ATTACHED_PROJECTS.md) and [execution attestation](docs/EXECUTION_ATTESTATION.md). AI-RAD deliberately keeps the target repository and target runtime separate from its own assurance state.

### Reading the result

AI-RAD reports the individual checks first and then the overall production gate:

| Result | Meaning |
| --- | --- |
| `PASS` | A specific required assurance check is satisfied. |
| `FAIL` | A specific required assurance condition is violated. |
| `UNABLE_TO_EVALUATE` | AI-RAD cannot establish a decision-critical fact; uncertainty fails closed. |
| `PRODUCTION GATE: ALLOW` | All required conditions for the declared governed state are satisfied. |
| `PRODUCTION GATE: DENY` | At least one required condition failed or could not be established. |

An `ALLOW` is intentionally bounded. It applies to the approved governed source, requirements, specification, execution/evidence context, evaluator, and repository policy that were actually evaluated. It is not a claim that every possible behavior of the software is correct.

## AI-RAD and CI/CD

AI-RAD is **not a replacement for CI/CD**. It addresses a different layer of the problem.

Conventional CI/CD is essential and commonly answers questions such as:

- Did the project build?
- Did the configured tests pass?
- Can the artifact be packaged or deployed?

AI-RAD starts where a passing test result usually ends. It asks whether that result is actually bound to the development state you are proposing to release:

```text
intent
+ requirements
+ frozen specification
+ governed source
+ execution environment
+ test artifacts
+ external evidence
+ evaluator identity
+ repository policy
= bounded release adjudication
```

So AI-RAD can sit **alongside CI/CD** while providing an alternative AI-native development framework for teams that want the speed of vibe coding without treating generated output as self-validating.

A green pipeline is useful evidence. It is not, by itself, release authority.

## Install from a source checkout

AI-RAD `v0.1.0` is tagged on GitHub. It is not currently published to PyPI.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install .
airad --help
```

The native AI-RAD project workflow does not require conda. Conda is required only for attached-project execution attestation in 0.1.2. The primary validated development platform for 0.1.2 is Ubuntu 26.04 LTS with Python 3.12.

For development and the runnable example:

```bash
python -m pip install -e ".[test]"
python examples/approval-workflow/run_demo.py
```

The example creates a project in a temporary directory, obtains `ALLOW`, changes governed source without changing the passing tests, observes `DENY`, recaptures the test evidence, and returns to `ALLOW`. See the exact commands and expected signals in [the quickstart](docs/QUICKSTART.md).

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

airad bind-release-artifact dist/example.whl
airad gate
```

AI can generate the change. Evidence must authorize the release; `airad bind-release-artifact` binds the exact candidate bytes to the governed source, specification freeze, and evidence state before `airad gate`.

`airad gate` writes `07_release/GATE_RESULT.json` and `07_release/RELEASE_REPORT.md`. It exits `0` only for `ALLOW`, `1` for `DENY`, and `2` for usage or evaluation errors. The gate never executes the command recorded with imported JUnit evidence.

## Architecture

```text
                 Human intent + value
                         |
                         v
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

`UNABLE_TO_EVALUATE` is an explicit attached-project check status. Any required check with that status still produces an overall `DENY`; uncertainty never becomes release authority.

## Attached repositories

AI-RAD does not require every project to adopt an AI-RAD-native directory layout.

`airad attach` keeps assurance state outside the target repository, classifies the governed source set, and starts in draft mode. This allows a project to retain its own repository structure, dependencies, conda environment, tests, and normal engineering workflow while AI-RAD independently tracks the state required for adjudication.

The current execution-receipt runner uses a named conda environment and bounded argv; it does not provide an OS sandbox.

Read [attached-project architecture](docs/ATTACHED_PROJECTS.md), [execution attestation](docs/EXECUTION_ATTESTATION.md), and the [threat model](docs/THREAT_MODEL.md) before using attached-project gates for release decisions.

## Dogfooded before release

AI-RAD's assurance model was not assumed to be correct because the implementation looked good.

During M3 dogfooding, AI-RAD itself exposed **three false-`ALLOW` defects**:

1. contradictory manually recorded test totals;
2. evidence changed after capture; and
3. implementation changed after testing.

Those were treated as assurance defects rather than demo exceptions.

M3-M6 subsequently added artifact-bound JUnit import, governed source snapshots, specification/evidence binding, attached-project support, execution receipts, environment attestation, reviewed repository exceptions, evaluator binding, and explicit symlink/submodule semantics.

The framework was then attached to two materially different existing projects:

- **FlexKV** — a performance-oriented software project with its own runtime and repository state;
- **tnbench** — a research/adjudication repository with assertion-based validation and a pinned submodule.

Final bounded adversarial reruns recorded:

```text
false ALLOW = 0
```

That is evidence for the declared scenarios, **not formal proof that no undiscovered bypass exists**.

## What AI-RAD does not claim

AI-RAD does not prove that software is secure, correct, bug-free, non-malicious, or fit for a particular purpose.

It does not prove that the tests are adequate merely because the tests passed.

It does not replace:

- code review;
- security review;
- domain expertise;
- CI/CD;
- sandboxing;
- signed remote-runner identity; or
- reproducible build systems.

What it does provide is a reproducible, bounded decision about whether the **declared development-assurance conditions** are satisfied for the state being evaluated. Missing, stale, contradictory, ambiguous, or mismatched decision-critical evidence fails closed.

## Documentation

- [Quickstart and real denial/remediation demo](docs/QUICKSTART.md)
- [Methodology](docs/methodology.md)
- [Architecture and trust boundaries](docs/ARCHITECTURE.md)
- [Assurance invariants](docs/ASSURANCE_INVARIANTS.md)
- [Attached-project model](docs/ATTACHED_PROJECTS.md)
- [Execution attestation](docs/EXECUTION_ATTESTATION.md)
- [Repository policy](docs/REPOSITORY_POLICY.md)
- [Threat model](docs/THREAT_MODEL.md)
- [Known limitations](docs/LIMITATIONS.md)
- [Documentation map and milestone history](docs/README.md)
- [0.1.0 release criteria](docs/V0_1_RELEASE_CRITERIA.md)
- [M7 public repository audit](docs/M7_PUBLIC_REPOSITORY_AUDIT.md)

## Project status

AI-RAD `v0.1.0` is the first public release of the framework. The implementation was developed through iterative dogfooding, adversarial release-gate testing, and attached-project pilots before the public tag was created.

The project is intentionally conservative about its assurance claims. Current limitations include conda-only attached execution, an unsandboxed local runner, unsigned execution receipts, and semantic rather than bit-for-bit environment attestation. See [known limitations](docs/LIMITATIONS.md) for the current boundary.

AI-RAD is not currently published to PyPI.

## Contributing and security

Contributions are welcome under [CONTRIBUTING.md](CONTRIBUTING.md) and [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).

A reproducible false `ALLOW`, source/evidence binding bypass, receipt-integrity bypass, unsafe path traversal, or policy bypass should be treated as an assurance defect and reported according to [SECURITY.md](SECURITY.md).

AI-RAD is licensed under the [Apache License 2.0](LICENSE).
