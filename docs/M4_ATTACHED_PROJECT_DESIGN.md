# M4 Attached-Project Design

## Boundary

AI-RAD is the control plane. An attached repository remains an independently operated data plane. Attach, status, snapshot, and gate do not write into the target repository. Project execution remains in the target environment and produces a machine-readable result that AI-RAD imports.

The default external state root is `~/.local/state/airad/attached`. Tests and isolated pilots can override the parent with `AIRAD_STATE_HOME` or `--state-home`.

```text
<state-home>/attached/<stable-project-id>/
  manifest.yaml
  intent/INTENT.md
  intent/VALUE_HYPOTHESIS.md
  requirements/REQUIREMENTS.yaml
  requirements/ACCEPTANCE_CRITERIA.yaml
  evidence/EVIDENCE.json
  evidence/sources/
  freezes/SPEC_FREEZE.json
  adjudications/GATE_RESULT.json
  adjudications/RELEASE_REPORT.md
```

## Identity and relocation

For a Git repository with an `origin`, the identity seed and project slug come from the normalized origin URL. Otherwise the seed is the repository's resolved path and the display name supplies the slug. The ID combines that slug and the first twelve hexadecimal characters of a SHA-256 digest of the typed seed. Reattaching the same root is idempotent even if a different display name is supplied. A matching stable identity at another root requires `--relocate`; this prevents both duplicate identities and silent target substitution.

## Scope model

Discovery produces a draft proposal. A draft or incomplete scope always denies. Approval records a hash over the governed and excluded patterns. Editing either list invalidates approval and all evidence captured under its earlier hash.

The pilot proposal governs FlexKV implementation, tests, benchmarks, configuration, build metadata, release documentation, CI, and its supported demo entry point. Generated caches, bytecode, build products, distribution products, egg metadata, virtual environments, Git internals, and Windows zone metadata are excluded.

All tracked files must match either a governed or excluded pattern. A newly tracked, unclassified file denies. Untracked files are handled by the clean-tree policy; they are not silently classified as excluded. This closes the dangerous blind spot where an implementation-relevant file could live outside the governed snapshot.

## Reproducible adjudication context

An attached decision binds:

- the governed file snapshot and target Git commit;
- the approved scope hash;
- the intent, requirements, and acceptance specification freeze;
- imported JUnit and acceptance-evidence content;
- AI-RAD version, deterministic package-content digest, development Git SHA when available, schema version, and policy version;
- availability of the declared target runtime and the clean-tree policy.

Evaluator identity is captured at attach and repeated in evidence, freezes, and gate results. Compatibility requires the AI-RAD version, executable package-content digest, attached schema version, and policy version to match. The development Git SHA is also recorded for traceability, but it is informational: a documentation-only AI-RAD commit does not invalidate an identical executable package. A compatibility mismatch fails closed until the project is explicitly rebound and new evidence is captured.

## Baseline requirements

Attached repositories can receive requirements directly with `origin: baseline`. Stable `BR-NNN` requirements and `TEST-BR-NNN` criteria are generated without inventing discovery history. Requirements retain class, severity, state, verification text, and acceptance-evidence linkage.

## Execution trust boundary

M4 does not introduce a general task runner. The target environment executes independently, for example with `conda run -n flexkv ... --junitxml <external-path>`. AI-RAD copies and hashes the bounded JUnit artifact into its external state, imports totals, and binds it to the current source, specification, scope, evaluator, commit, and runtime declaration.

## Fail-closed statuses

Checks use `PASS`, `FAIL`, or `UNABLE_TO_EVALUATE`. The overall decision is `ALLOW` only when every check is `PASS`; both other statuses produce `DENY`. A missing target conda environment is explicitly `UNABLE_TO_EVALUATE`, never a test pass.

## Concise workflow

```bash
airad attach /home/manager/flex_kv --conda-env flexkv
airad attached
airad status flex_kv
airad approve-scope flex_kv
airad baseline-requirement flex_kv "..." \
  --class reliability --severity critical --verification "..."
airad verify-requirement BR-001 --project flex_kv
airad freeze-spec --project flex_kv

# Executed independently in the target environment; result is external.
conda run -n flexkv pytest ... --junitxml=<external-state>/pytest.xml

airad import-junit <external-state>/pytest.xml --command "..." --project flex_kv
airad record-evidence TEST-BR-001 --result PASS --source <evidence> --project flex_kv
airad gate flex_kv
```

`attach`, `status`, `snapshot`, and `gate` only inspect the target. Controlled writes go to the external state tree. `bind-evaluator` and `--relocate` are explicit administrative transitions; neither silently reauthorizes old evidence.
