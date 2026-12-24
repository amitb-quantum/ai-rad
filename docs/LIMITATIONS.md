# Known limitations

AI-RAD 0.1.2 has deliberately narrow claims.

- The supported release-candidate platform is Ubuntu 26.04 LTS with Python 3.12.
- Ordinary generated-project use works in a Python virtual environment, but
  attached execution attestation currently supports named conda environments only.
- The execution runner is not a sandbox and does not restrict filesystem,
  process, network, CPU, memory, or accelerator access.
- Receipts and provenance files are content-addressed but not digitally signed or
  anchored in an external transparency log.
- SHA-256 drift detection shows that bytes changed; it does not prove authorship,
  semantic equivalence, or absence of malicious behavior.
- JUnit parsing and source snapshots cannot show that tests cover every release claim.
- Release-artifact binding detects continuity drift across artifact bytes, governed
  source, the specification freeze, and decision-critical evidence state; it does
  not prove that a trusted runner built or tested the artifact.
- Human acceptance is recorded, not independently authenticated.
- Git repository identity and remote normalization are useful provenance, not a
  substitute for signed commits or a trusted software-supply-chain service.
- AI-RAD is not currently published to PyPI.
- GitHub Actions uses the Ubuntu 26.04 hosted image while it is in public preview;
  local Ubuntu 26.04 validation remains the release authority for this candidate.

## How far the tests have been checked

The tests were checked by planting small bugs in the source, one at a time, and
running them to see whether any test failed. This was done for three files only, with four
kinds of bug: a changed comparison, `and` swapped with `or`, a removed `not`, and
`True` swapped with `False`.

| File | Planted | Caught | Missed |
|---|---|---|---|
| `src/airad/gate.py` | 166 | 137 | 29 |
| `src/airad/evidence.py` | 43 | 38 | 5 |
| `src/airad/attached.py` | 223 | 185 | 38 |

- Each missed bug was tried on projects that the gate should refuse. None gave a false
  `ALLOW`. That covers only the projects that were tried, and one bug at a time; it
  does not show that a missed bug is harmless.
- **The other source files have not been checked this way:** `cli.py`, `execution.py`,
  `project.py`, `spec.py`, `storage.py`, `__init__.py`, and the JSON schemas and templates
  under `resources/`.
- Other kinds of bug, such as a deleted line or a wrong constant, were not planted in any file.

## Operator responsibility

Operators remain responsible for selecting adequate requirements, reviewing
scope, protecting control state, trusting the execution environment, and making
the final organizational release decision.
