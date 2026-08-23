# M6 Runner Portability

## Finding

M6 did not need a new workflow engine or a change to AI-RAD's core receipt format. The M5 runner already accepts an arbitrary argv, resolves the declared conda runtime, fixes the working directory to the attached root, captures external artifacts and process logs, attests the environment before/after, and binds the event into a receipt. It does not require `pytest` in the command itself.

tnbench demonstrates this with no Python package and no test directory. Its native command is:

```text
python scripts/verify_floquet_geometry.py
```

The target-specific `scripts/m6_tnbench_adapter.py` executes that exact native verifier under the `tn` interpreter, checks the committed result and repository non-mutation, validates the upstream gitlink, and emits four JUnit cases into external AI-RAD state. AI-RAD then uses its existing receipt and evidence admission path.

## Separation observed

| Concern | M6 realization |
| --- | --- |
| Runtime resolution | AI-RAD resolves `conda run -n tn`; the adapter does not install or activate anything. |
| Working directory | AI-RAD fixes `/home/manager/tnbench`, preserving native relative-path behavior. |
| Command execution | Direct argv invokes a small target adapter, which invokes the exact native verifier without a shell. |
| Environment attestation | Canonical 60-package conda inventory plus Python 3.12.13 and platform identity before/after. |
| Artifact capture | Adapter-generated JUnit and AI-RAD stdout/stderr are external and content-addressed. |
| Receipt production | Existing M5 receipt binds project, 16-path snapshot, gitlink, spec, policy, command, runtime, exit, and artifacts. |

The native verifier rewrites its committed JSON output, but M6 requires the resulting bytes, Git status, HEAD, and index tree to remain exactly unchanged. This was an explicitly bounded validation operation, not source modification.

## Coupling review

| Coupling | Classification | M6 conclusion |
| --- | --- | --- |
| Python | Acceptable v0.1 limitation | AI-RAD itself and both pilots are Python, but target layout/package conventions are not assumed. |
| pytest | Successfully decoupled | tnbench uses an assertion-based native script, not pytest. |
| JUnit | Needs abstraction before broader release authority | A narrow adapter is still needed to translate native results into the only gate-eligible test format. |
| conda | Intentional current scope | Both real pilots use conda; failure remains `UNABLE_TO_EVALUATE`. Non-conda support is not yet evidenced. |
| single-repo layout | Partially generalized | Governed gitlinks work, but multi-repository receipt aggregation is not implemented. |
| simple Git trees | Successfully challenged | tnbench exercises a real initialized submodule and dirty-submodule denial. |
| FlexKV naming/layout | Successfully decoupled | No FlexKV path or command appears in tnbench state or the generic evaluator. |

The smallest future abstraction is a versioned result-adapter interface for command-exit, native JSON, and JUnit semantics. It should produce a canonical case/result document while leaving runtime execution and receipt integrity unchanged. M6 does not implement that interface because one second project does not justify choosing a universal schema prematurely.
