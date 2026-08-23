# M5 Execution Attestation

## Trust boundary

AI-RAD now captures attached-project test execution itself. It invokes an argument vector through `conda run -n <environment>` from the fixed target root, never through a shell. Receipt artifacts and captured output must live in external AI-RAD state and cannot be written into the target repository. The runner does not install packages or modify target source.

This is a deliberately narrow execution boundary: conda environments and direct argv execution are supported; arbitrary shell workflows and user-supplied working directories are not.

## Environment identity

`airad attest-environment` records:

- canonical, name-sorted `conda list -n <environment> --json` inventory and its content hash;
- target Python version, implementation, executable, and host/platform facts;
- a semantic environment hash and content-addressed attestation;
- evaluator package and policy identity.

Capture compares environment, governed source, commit, and repository policy before and after execution. Gate evaluation re-attests the current environment. Missing or uninspectable runtime state is `UNABLE_TO_EVALUATE`, never a pass.

## Receipt semantics

Each JSON receipt binds source snapshots, scope, specification, repository state, policy, exact argv, invocation mechanism, working directory, interpreter, start/end time, exit code, declared artifacts, environment before/after, and evaluator identity. The receipt includes:

- `execution_inputs_sha256`, stable for equal decision inputs;
- `execution_context_sha256`, binding the exact event outcome and artifact bytes;
- `receipt_sha256`, a self-hash over the complete receipt except that field.

Consequently, repeated equal executions have a stable decision-input identity but distinct event receipts. This distinction prevents timestamps from masquerading as changed inputs while retaining an auditable event record.

## Evidence admission

Attached JUnit import requires a valid receipt with exit code zero. The imported file must be one of the receipt's declared artifacts and must match its recorded hash and size. The gate rechecks receipt integrity, artifact integrity, evaluator compatibility, source/spec/scope/policy binding, current environment identity, and before/after stability.

A failed command remains receipted for diagnosis but cannot authorize acceptance evidence. A changed artifact, receipt, specification, source snapshot, environment, evaluator, or policy makes prior evidence unusable.

## Known limitations

- The conda inventory is semantic provenance, not a bit-for-bit environment image, SBOM, or signature.
- Drivers, services, hardware state, network dependencies, and most ambient environment variables are not comprehensively captured.
- AI-RAD trusts conda and the operating system to report process and package facts correctly.
- JUnit is integrity-bound, but test adequacy and assertion quality remain review questions.
- External signed build-service receipts and non-conda runners are deferred.
