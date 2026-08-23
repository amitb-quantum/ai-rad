# M6 External Receipt Model

## Implemented now

AI-RAD produces local receipts through its own bounded runner. The receipt binds project ID, governed snapshot, target commit, approved scope, specification freeze, repository policy, exact argv and working directory, conda runtime and environment attestation, before/after repository state, exit status, produced artifacts, evaluator compatibility, timestamps, stable input identity, exact event identity, and receipt self-hash.

M6 remains local-authority only. No externally produced receipt is admitted and no signature, CI identity, or remote trust root is implemented.

## Minimum future contract

An external receipt should use canonical encoding and include:

- contract/schema version and unique event ID;
- AI-RAD project identity and normalized repository identity;
- exact target commit, governed source snapshot, scope approval, and specification freeze;
- repository policy and symlink/submodule assessment;
- exact command argv, working directory, runner type, start/end time, and exit status;
- runtime/environment identity with an inventory or immutable image/lock reference;
- content hashes, sizes, media types, and roles for test and optional coverage artifacts;
- producer identity, runner software identity, evaluator compatibility claim, and trust-policy ID;
- stable decision-input hash, exact execution-context hash, and receipt payload hash;
- signature envelope, certificate/key reference, and transparency/timestamp evidence where policy requires them.

Project A evidence must never authorize project B, even when source bytes and command are identical. An external producer cannot redefine scope, specification, repository policy, or acceptance semantics; it can attest only to execution facts within an already approved contract.

## Future admission flow

1. Parse and canonicalize without granting meaning to unknown fields.
2. Verify payload hash, signature envelope, producer authorization, validity time, and replay policy.
3. Match project/repository identity, target commit, governed snapshot, scope, specification, and repository policy.
4. Verify environment identity under the configured runner policy.
5. Verify every artifact hash/size/type and exact exit status.
6. Enforce evaluator/schema compatibility and transform results through an explicitly versioned adapter.
7. Re-evaluate current source, policy, and environment constraints before using the evidence.

Signing could later use a standard envelope and keyless or managed-key identity tied to a CI workload. The important property is policy-verifiable producer identity and immutable payload binding, not a bespoke AI-RAD cryptosystem. Key custody, revocation, transparency, trusted timestamps, offline verification, and authorization mapping must be designed together.

## Out of scope for M6

- PKI, certificate issuance, key management, or a transparency service;
- GitHub Actions, GitLab, Jenkins, or cloud integration;
- network receipt retrieval;
- federated trust or cross-organization policy;
- coverage semantics or a universal workflow/result schema;
- accepting unsigned remote JSON merely because its hashes are internally consistent.
