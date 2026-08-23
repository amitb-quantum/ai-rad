# Known limitations

AI-RAD 0.1.0 has deliberately narrow claims.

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
- Human acceptance is recorded, not independently authenticated.
- Git repository identity and remote normalization are useful provenance, not a
  substitute for signed commits or a trusted software-supply-chain service.
- No public repository, PyPI distribution, release, or `v0.1.0` tag exists yet.
- GitHub Actions uses the Ubuntu 26.04 hosted image while it is in public preview;
  local Ubuntu 26.04 validation remains the release authority for this candidate.

Operators remain responsible for selecting adequate requirements, reviewing
scope, protecting control state, trusting the execution environment, and making
the final organizational release decision.
