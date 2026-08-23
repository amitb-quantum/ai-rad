# M7 public release-candidate adjudication

## Decision: RELEASE CANDIDATE READY WITH LIMITATIONS

AI-RAD 0.1.0 is locally prepared for independent public-release review. The
candidate preserves the M3–M6 assurance history, presents conservative public
claims, installs from a wheel in a clean Python 3.12 virtual environment, and
demonstrates a real `ALLOW -> DENY -> ALLOW` stale-source-evidence workflow.

This decision authorizes no external action. M7 did not create a GitHub repository,
push, tag `v0.1.0`, publish to PyPI, create a release, or make an announcement.

## Validation result

| Surface | Result |
| --- | --- |
| Platform | Ubuntu 26.04 LTS; Ubuntu 24.04 was not used or modified |
| Version | 0.1.0, untagged |
| Tests | 59 passed; warnings strict; 84.63% coverage |
| Compile | `src`, `tests`, `scripts`, and example bytecode compilation passed |
| Distribution | Wheel and sdist built; license, schemas, templates, docs, examples, and selected provenance inspected |
| Clean install | Wheel installed with `pip` into a new Python 3.12 venv; `pip check` and `airad --help` passed |
| Public demo | Real installed-wheel run produced `ALLOW -> DENY -> ALLOW` with two passing tests throughout the drift scenario |
| FlexKV real/scratch | Fresh receipts; both gates `ALLOW` with 16/16 checks |
| tnbench real/scratch | Fresh receipts; both gates `ALLOW` with 16/16 checks |
| False ALLOW | 0 in the final declared scenarios |
| Public audit | Passed; no credential, private-data, unsafe-symlink, or oversized-artifact blocker |
| Documentation | Public hierarchy complete; local links and actual CLI wording checked |
| OSS hygiene | Apache-2.0 license, contributing, security, conduct, and changelog files present |
| CI definition | Ubuntu 26.04/Python 3.12 workflow parsed and its commands were reproduced locally |

The exact commands, artifact hashes, receipt identities, path counts, and source
commit are in `provenance/M7_FINAL_RUN.yaml`.

## Evaluator migration behavior

The M7 runtime portability cleanup changed the evaluator package identity. Each
inherited attached state correctly returned `DENY` with a failed
`evaluator_binding` before migration. The evaluator was then explicitly rebound,
the specification re-frozen, native validation re-executed, JUnit re-imported,
and acceptance evidence rebound. Only then did all four gates return `ALLOW`.
That expected failure-and-recapture sequence demonstrates that evaluator changes
do not silently inherit release authority.

## Public repository audit

Every tracked path was inventoried. The automated policy checks credential
signatures, sensitive filenames, symlink containment, file size, and unexplained
machine-specific paths. Manual review also covered URLs, email-like values,
environment data, generated state, handoff text, and private dataset or hostname
references. Detailed findings and classifications are in
[M7_PUBLIC_REPOSITORY_AUDIT.md](M7_PUBLIC_REPOSITORY_AUDIT.md).

Historical milestone docs, provenance records, and pilot scripts intentionally
retain local `/home/manager/...` paths. They are safe reproducibility metadata,
not installation defaults or private dependencies. Reserved `example.invalid`
fixtures and the public FlexKV provenance URL are also retained.

## Public claim boundary

AI-RAD is an evidence-driven development assurance framework for AI-assisted
software. It separates generation authority from release authority and performs
deterministic adjudication against declared claims and current evidence. It does
not prove correctness, security, test adequacy, absence of malicious code, or
production fitness, and it does not replace code review or CI/CD.

## Known limitations

- Release-candidate support is Ubuntu 26.04 LTS with Python 3.12.
- Attached execution attestation supports named conda environments only.
- The runner executes with the invoking user's permissions and is not a sandbox.
- Receipts and evaluator identities are content-addressed but not cryptographically signed.
- Environment inventories are not bit-for-bit reproducibility guarantees.
- JUnit is the only gate-eligible test-result representation.
- GitHub's Ubuntu 26.04 hosted image is in public preview; this workflow has been
  validated locally but has not run on GitHub because no public repository exists.
- No independent security review has yet been completed.

These limitations are public and do not create a known false-`ALLOW` path in the
declared M7 scenarios. They warrant the “with limitations” adjudication.

## Remaining pre-publication actions

1. Independently review the final diff, threat model, license choice, and M7 evidence.
2. Choose the public repository owner/name; do not infer it from local provenance.
3. Create the repository only with explicit authority and enable private vulnerability reporting.
4. Run the prepared Ubuntu 26.04 GitHub workflow and require it to pass.
5. Configure protected branches and PyPI trusted publishing/recovery controls.
6. Review artifacts built from the chosen tag and compare their hashes.
7. Tag, publish, and announce only after those hold points are approved.

A launch diagram or screenshot may improve a later announcement, but it is not a
release-assurance requirement and did not block M7.
