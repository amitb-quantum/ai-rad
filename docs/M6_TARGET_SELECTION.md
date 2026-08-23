# M6 Target Selection

## Decision

M6 selected `/home/manager/tnbench` at `473fad49ee5604c8da61087a3ee85c6d4d094318`, using conda environment `tn`.

tnbench is materially different from FlexKV: it is a research/adjudication repository, has no `src/` package or `tests/` directory, uses a standard-library executable verifier with assertions and committed JSON, and depends on a pinned real Git submodule. Its bounded verification reconstructs evidence from frozen upstream artifacts without QPU, cloud, paid API, or large simulation.

## Candidates inspected

| Candidate | Read-only finding | Selection disposition |
| --- | --- | --- |
| `/home/manager/falcon` | Two commits and six tracked files; valuable design/evidence corpus is untracked beside a 6.3 GB in-repository conda tree. | Rejected as a repository-root pilot because the clone boundary omits the material project state. |
| `/home/manager/Xentra` | Clean, 16 commits, 111 tracked files, conventional Python package/tests and a broader high-value runtime surface. | Suitable later, but less heterogeneous than tnbench and unnecessarily broad for M6. |
| `/home/manager/tnbench` | Clean, 11 commits, 16 tracked paths, initialized pinned submodule, native research verifier, bounded standard-library run. | Selected. |
| `/home/manager/cudaq-algorithm` | Clean, two commits, 30 tracked files, source/tests but a CUDA-Q/QPU-oriented domain. | Rejected: shallow history and avoidable accelerator/QPU execution risk. |
| `/home/manager/quantum_entropic_qkd` | Directory exists but is not a Git repository. | Ineligible for attached Git-repository assurance. |
| `/home/manager/qec-bench` | Path does not exist. | Ineligible. |

## Falcon amendment findings

Falcon was inspected first and was not attached. Its native assurance model is thoughtful, but its current Git boundary is not suitable for honest M6 adjudication:

- Git contains two commits and tracks only six files: one smoke runner, three environment records, and two environment evidence files.
- `.conda/` is untracked, occupies 6.3 GB, and contains 82,913 files.
- all five experiment-design files, all candidate-project assessments, 56 evidence files, 333 external-checkout files, 417 work files, and the root `.gitignore` are untracked;
- a scratch clone would therefore omit the design, candidate assessments, inputs, work, and most evidence that make Falcon attractive;
- blanket-reviewing those trees would weaken M5's exact untracked-file policy and conceal future decision-critical additions.

### Falcon-native classification

| Material | Correct role if committed/frozen | Current finding |
| --- | --- | --- |
| `scripts/environment_smoke_test.py` | Governed validation logic | Tracked; writes tracked evidence and CatBoost state when run. |
| `design/FALCON_PRELIMINARY_EXPERIMENT_v0.1.*`, requirements trace, risk register | Authoritative design/specification inputs | Untracked; cannot be commit-bound by AI-RAD. |
| `inputs/governing/**` | Authoritative external/governing inputs with source and rights provenance | Untracked. |
| `evidence/**` | Derived evidence and repository assessments | Mostly untracked; the tracked environment checksum manifest was independently verified successfully. |
| `catboost_info/` | Generated CatBoost runtime state, not implementation | Four untracked generated files. It should be ignored or externally captured, never treated as source. |
| `datasets/raw/` | Governed input only when materialized with rights/source/hash records | Currently empty and ignored by the untracked `.gitignore`. |
| `datasets/processed/` | Derived artifact requiring transformation and input provenance | Currently empty. A mixed tree would require per-path classification. |
| `.conda/`, `work/`, `external/` | Local runtime, disposable validation copies, and independent nested repositories | Untracked operational state; not a Falcon root source scope. |

Falcon's `SHA256SUMS`, provenance JSON, environment records, and test evidence should remain native. A future AI-RAD attachment should reference their exact paths, roles, content hashes, governing commit, and verification result rather than copy or replace their semantics. `CAPABILITY_CLAIMS.md`, `DP2_ADMISSIBILITY.md`, `GAP_REGISTER.md`, `PROJECT_ASSESSMENT.md`, `REPRODUCTION_PLAN.md`, and `TEST_EVIDENCE.json` can support baseline requirements and acceptance evidence only after they are inside a stable repository boundary. Labels such as `ESTABLISHED`, `GAP`, and `INFERRED` must not be collapsed into AI-RAD `PASS` without preserving their native meaning.

Read-only bounded Falcon checks are possible: `sha256sum -c evidence/environment/SHA256SUMS` passed. The full smoke runner is not appropriate for initial real validation because it rewrites `evidence/environment/environment-smoke-test.json`, creates `catboost_info/`, and includes a GPU exercise. The `falcon` environment exists with Python 3.11, but environment availability does not repair the source-control boundary.

## tnbench safety and boundedness

The real initial attach preserved:

- HEAD `473fad49ee5604c8da61087a3ee85c6d4d094318`;
- index tree `3887d1cdaa4eaee7870193909bfe34a36de81479`;
- clean main and submodule status;
- zero target installs and zero target index/source changes.

The primary native verification uses only Python's standard library, completes in about one second, and writes deterministic JSON identical to the committed bytes. The `tn` environment was inspected, not modified. The QAT submodule is initialized, clean, and exactly at gitlink `29bf4d07fa3a16c8d280e717780633299da84c27`.
