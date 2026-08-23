# Architecture

AI-RAD separates fast code generation from release authority. The evaluator does
not decide whether a design is good; it decides whether a declared set of
release claims has the required, current, internally consistent evidence.

## Generated projects

`airad init` creates a lifecycle-oriented directory tree. Intent, value,
discoveries, specifications, acceptance criteria, implementation, tests, and
evidence are ordinary reviewable files. `freeze-spec` hashes the authoritative
specification. JUnit import binds a real report and a snapshot of governed
implementation/test files to that freeze. Acceptance evidence is separately
bound. Every required check must pass for `gate` to return `ALLOW`.

## Attached projects

An attached project remains in its native Git layout. AI-RAD writes control state
under an external state directory, records stable repository identity, classifies
governed files, and requires explicit scope approval. Requirements and evidence
can reference repository-native design and test artifacts without copying or
replacing them. This is important for research repositories and other projects
that do not use `src/` plus `tests/` conventions.

The attached workflow additionally binds repository policy, submodule state,
tracked/untracked status, evaluator package identity, environment inventory, and
a captured execution receipt. The target repository is not modified by attach,
snapshot, status, or gate evaluation.

## Trust boundaries

There are four distinct boundaries:

1. **Authoritative claims:** human-reviewed intent, requirements, specifications,
   policy, and scope classification.
2. **Generated or target source:** potentially AI-authored and not trusted merely
   because it compiles or tests pass.
3. **Evidence production:** a test runner and environment that can be stale,
   compromised, or misconfigured.
4. **Release evaluation:** the installed AI-RAD evaluator and its stored control
   state, which must themselves be protected and identified.

SHA-256 bindings detect change; they do not establish authorship, protect files
from deletion, or make a compromised runner honest. See [THREAT_MODEL.md](THREAT_MODEL.md).
