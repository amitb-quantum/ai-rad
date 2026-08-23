# M6 Second-Project Pilot: tnbench

## Target and boundary

- Real target: `/home/manager/tnbench`
- Scratch target: `/home/manager/tnbench-airad-pilot`
- Project ID: `tnbench-58ff3a1d9f21`
- Target commit: `473fad49ee5604c8da61087a3ee85c6d4d094318`
- Pinned QAT gitlink: `29bf4d07fa3a16c8d280e717780633299da84c27`
- Runtime: conda `tn`, Python 3.12.13, 60-package inventory
- Environment attestation: `a8236c3df45bbc3be14b0118c11422a4d38e0af00bcb8539dd8bcd2071ff238d`
- Approved scope: `ee8d8e1d9f02d028ca50ae4824a020848b4017d1b7f0c9695496cb0080c999f3`
- Governed snapshot: `352e15694bb62309c0499808434c1eb180334c391db89d261434887b7ddbd403`

The real initial attach was external and read-only: HEAD, index tree, tracked status, and submodule status were identical before and after.

## Explicit tracked classification

All 16 tracked paths are explicitly governed; no tracked path is excluded or unknown.

| Class | Paths and treatment |
| --- | --- |
| Implementation/experiment logic | `scripts/verify_floquet_geometry.py`; governed executable verifier. |
| Tests | No test directory. Assertions embedded in the native verifier are executed and converted into four external JUnit cases. |
| Configuration/provenance | `.gitmodules`, `instances/UPSTREAM_SHA`, `env/requirements.txt`, `.gitignore`; governed. |
| Pinned dependency | `instances/qat` gitlink; governed by pointer plus initialized, exact-HEAD, clean-worktree semantics. |
| Derived evidence | `analysis/floquet_geometry_verification.json`, both environment verification JSON records; governed because they are committed load-bearing evidence. |
| Design/adjudication | `README.md`, `notes/PROJECT_BRIEF.md`, `notes/ADJUDICATION_LEDGER.md`, `notes/DRAFT_COMMENTS.md`; governed to preserve claim boundaries and corrections. |
| Tooling | `env/verify_env.py`, `env/patch_memory_model.py`; governed but not executed during bounded M6 validation because they include GPU work. |
| Non-release metadata | `LICENSE`; governed for complete tracked coverage. |
| Unknown | None at approval. Any new tracked or untracked path fails closed. |

The tracked backup files are ignored and absent from Git classification. No pattern was used to excuse unknown untracked state.

## Baseline requirements and native evidence

Three baseline-origin requirements cover:

1. exact reconstruction of 56 edges, the 10/41 degree split, 86 distance-three pairs, README agreement, and full support by cycle 10;
2. exact, initialized, clean QAT dependency identity across declaration, gitlink, and submodule HEAD;
3. preservation of the bounded adjudication that identifies missing convergence evidence without claiming the comparator is wrong or quantum advantage is established.

AI-RAD references rather than replaces native artifacts. The committed analysis JSON supports requirement 1, `instances/UPSTREAM_SHA` supports requirement 2, and the governed README plus human review supports requirement 3. Their content-addressed copies are evidence bindings; tnbench remains authoritative for their domain meaning.

## Bounded real validation

`scripts/m6_tnbench_adapter.py` ran the native verifier under `conda run -n tn` and produced four passing cases:

- native verifier exit zero;
- deterministic committed result with unchanged HEAD/index/status and bytes;
- every research assertion and cycle-10 boundary matches committed evidence;
- declared SHA, gitlink, submodule HEAD, and clean submodule state agree.

Real receipt: `40f44fd4fef3013be38c32b60b08a81f2232af3db20bd100dd1fc57895b9bd8e`.

The real gate returns `ALLOW` with all 16 checks passing and all three criteria covered. The run used no QPU, cloud service, paid API, dependency install, or expensive tensor-network/GPU workload.

## Scratch adversarial matrix

Scratch receipt: `dffa427a736c591e84f35860d3787ca9a0a25246ed3883c536c45f36188296c5`. The machine-readable record is `provenance/M6_PILOT_SCENARIOS.json`.

| # | Scenario | Expected | Actual |
| ---: | --- | --- | --- |
| 1 | Clean baseline | ALLOW | ALLOW |
| 2 | Source changed after receipt | DENY | DENY |
| 3 | Environment attestation changed | DENY | DENY |
| 4 | Test artifact substituted | DENY | DENY |
| 5 | Receipt mutated | DENY | DENY |
| 6 | Governed scope changed | DENY | DENY |
| 7 | Unknown tracked implementation file | DENY | DENY; unclassified tracked path observed |
| 8 | Unknown untracked file | DENY | DENY |
| 9 | Missing native environment | `UNABLE_TO_EVALUATE`, never ALLOW | matched |
| 10 | Repeated unchanged evaluation | semantically deterministic ALLOW | matched |
| 11 | Explicit repository relocation | stable ID; old receipt stale | matched |
| 12 | Dirty pinned QAT submodule | DENY | DENY; submodule semantic check failed |

False allows: 0. False denials: 0. Semantic mismatches: 0. Scratch main/submodule state was restored clean, and real main/submodule status was unchanged.
