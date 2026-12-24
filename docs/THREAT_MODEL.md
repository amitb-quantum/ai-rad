# Threat model

## Scope and security objective

AI-RAD aims to prevent a release gate from returning `ALLOW` when required,
declared evidence is missing, invalid, stale, or bound to a different
specification, source snapshot, repository context, evaluator, environment, or
execution receipt. It also aims to make the resulting decision inspectable.

The objective is bounded. AI-RAD does not prove semantic correctness, eliminate
malicious code, authenticate every human action, or isolate executed programs.

## Protected assets

- authoritative requirements, specifications, acceptance criteria, and scope policy;
- generated-project and attached-project governed-source identities;
- JUnit, acceptance, environment, repository, and execution evidence;
- evaluator identity and decision semantics;
- external attached-project control state; and
- the accuracy of `ALLOW`, `DENY`, and `UNABLE_TO_EVALUATE` reporting.

## Actors and assumptions

The model includes accidental mistakes, stale automation, a compromised or
misconfigured AI coding agent, a contributor attempting to substitute evidence,
and target code or tests that may be hostile. The release reviewer and operating
system account are trusted to protect the AI-RAD installation and control state.
SHA-256 is assumed collision resistant. The local kernel, Python runtime, Git,
conda executable, and filesystem are not independently attested by AI-RAD.

## Trust boundaries

1. **Claim boundary:** human-reviewed specification and scope inputs cross into
   machine evaluation.
2. **Repository boundary:** potentially AI-generated or third-party target files
   are read and hashed.
3. **Execution boundary:** target commands run in a declared environment and emit
   evidence artifacts.
4. **Control-state boundary:** external attached-project records influence a gate
   without residing in the target repository.
5. **Evaluator boundary:** the installed AI-RAD package interprets every record
   and is therefore part of the trusted computing base.

## Threats and current controls

| Threat | Current control | Residual risk |
| --- | --- | --- |
| Missing or malformed evidence | Schema validation and fail-closed checks | A valid artifact may still make a weak claim. |
| Manual or invented test totals | Manual totals are never gate-eligible; JUnit bytes are parsed and hashed | Malicious tests can emit truthful-looking JUnit. |
| Specification changed after testing | Evidence binds the current specification freeze | A flawed frozen specification can still pass. |
| Source/tests changed after capture | Governed snapshots are hashed and compared | Snapshot scope must be correctly classified. |
| Evidence artifact replaced | Hash, size, and reparsed totals are checked | Same bytes do not prove an honest producer. |
| Attached target or Git state changed | Commit, tracked/index status, links, submodules, policy, and scope are checked | Git identity is not a signed supply-chain identity. |
| Unexpected untracked state | Unknown untracked files deny; explicit reviewed exceptions are recorded | A reviewer can make a bad classification. |
| Different evaluator interprets evidence | Evaluator package identity and explicit rebinding are recorded | The evaluator is content-addressed, not signed. |
| Different dependencies/interpreter | Conda package and interpreter inventory is content-addressed | Mutable external services, hardware, drivers, and kernel remain outside the record. |
| Receipt or artifact reused out of context | Execution context and artifact bindings are checked on import and gate | A compromised local account can alter code and recapture evidence. |
| Evidence from another project is substituted | Project identity, approved scope, commit, runtime, freeze, and receipt context are bound together | Incorrect initial repository identity or scope review can still misstate the boundary. |
| Shell injection through capture | Capture accepts an argv and does not invoke a shell | The invoked program can itself interpret unsafe arguments. |
| Path traversal or symlink escape | Project-relative regular-file validation and governed path checks | Races between validation and use are not eliminated by an OS sandbox. |
| Error accidentally treated as success | Required errors become `DENY` or `UNABLE_TO_EVALUATE`, never `ALLOW` | Denial-of-service remains possible and intentional. |
| Sensitive data committed publicly | High-confidence tracked-file audit and review | Pattern scans cannot find every secret or privacy issue. |

## Runner warning

`capture-execution` executes the requested target argv with the invoking user's
permissions. AI-RAD 0.1.2 does not isolate the filesystem, network, process tree,
devices, CPU, memory, or wall-clock use. A bounded argv is an auditability control,
not a containment control. Do not run untrusted repositories or commands on a
sensitive host. Use an independently configured container, VM, sandbox, network
policy, resource limit, and disposable credentials when those controls are needed.

## Explicit non-goals for 0.1.2

- cryptographic signing, trusted timestamps, or transparency-log publication;
- cryptographic remote-runner identity or admission;
- hermetic or reproducible build enforcement;
- malware detection, dependency vulnerability scanning, or secret management;
- identity-provider integration or authenticated human approvals;
- semantic proof that tests cover requirements; and
- replacement of human code review; and
- support guarantees beyond Ubuntu 26.04 LTS and Python 3.12.

## Operational guidance

Protect the AI-RAD environment and attached control-state directory, review scope
before approval, prefer disposable execution hosts for unfamiliar code, inspect
the complete gate report rather than only the final word, and treat any evaluator
upgrade as requiring explicit rebinding and fresh evidence. Keep native repository
provenance alongside AI-RAD references rather than replacing it.
