# Attached projects

Attached mode applies AI-RAD assurance to an existing Git repository without
forcing a generated-project layout.

```bash
airad attach /path/to/repository --conda-env project-env --name example
airad attached
airad status example
```

Attach is read-only against the target and creates external draft state. Review
the generated source classification, resolve unknown or mixed paths, and only
then approve the scope:

```bash
airad approve-scope example
airad snapshot example
```

Baseline requirements must describe actual existing claims and preserve
`origin=baseline` provenance. They must not be presented as discoveries made by
AI-RAD.

```bash
airad baseline-requirement example \
  "The verifier MUST reject an invalid result." \
  --class reliability --severity critical \
  --verification "Run the repository-native negative test."
airad verify-requirement BR-001 --project example
airad freeze-spec --project example
```

Capture one bounded command through the declared environment, then import only
the receipt-bound JUnit artifact. Exact commands vary by repository; AI-RAD does
not assume `src/` or `tests/`.

An attached `ALLOW` is scoped to the repository identity, approved governed
files, target commit, repository policy, evaluator, environment attestation,
execution context, imported artifacts, and requirement/evidence set. It is not a
claim about ungoverned files or behavior the tests did not exercise.
