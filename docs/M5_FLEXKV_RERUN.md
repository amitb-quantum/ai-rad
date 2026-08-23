# M5 FlexKV Rerun

## Real checkout

- Target: `/home/manager/flex_kv`
- Baseline and final commit: `68056872e0c9004a005e539b4fb24c6d597242d4`
- Governed snapshot: `2cd4b209d875e4ceb23f510df5ce1f80a38240ace3c8f98ae4bec8515197d164`
- Target environment attestation: `3593b3af6a096bac343cf4b3f89c6ced00eed6cc6f6caed49aed66792ec5740f`
- Python: 3.11.15; canonical conda inventory: 144 packages
- Latest M5 execution receipt: `7c30e6f3e4258116444e3f2e727b021d751078c9e2fe64d060613a23ef9ea27d`
- Test outcome: 4 passed, exact exit code 0

After exact review of the four pre-existing local files, the real checkout produces `ALLOW` with all 16 named checks passing. Tracked and staged diffs remain empty, the target commit is unchanged, and the four untracked files retain their baseline hashes.

## Clean scratch checkout

The clean `/home/manager/flex_kv-airad-pilot` checkout at the same commit also produces `ALLOW`. Its latest captured receipt is `0d3bd5e714ab2d0ebacfb02e109247165429f33cab8b36966391c67d0099183f`.

## Adversarial matrix

The machine-readable record is `provenance/M5_PILOT_SCENARIOS.json`.

| # | Scenario | Expected | Actual |
| ---: | --- | --- | --- |
| 1 | Valid receipt | ALLOW | ALLOW |
| 2 | Environment changed after receipt | DENY | DENY |
| 3 | Artifact substituted | DENY | DENY |
| 4 | Receipt altered | DENY | DENY |
| 5 | Source changed after receipt | DENY | DENY |
| 6 | Specification changed | DENY | DENY |
| 7 | Exact reviewed untracked exception | ALLOW | ALLOW |
| 8 | Unknown untracked file | DENY | DENY |
| 9 | Governed symlink escape | DENY | DENY |
| 10 | Missing/dirty governed submodule | DENY | DENY |
| 11 | Missing conda environment | DENY | DENY (`target_runtime` unable) |
| 12 | Repeated equal execution | stable input identity, unique event receipts | matched |

False allows: 0. False denials: 0. Semantic mismatches: 0. The harness restored the scratch checkout after every mutation and confirmed the real checkout status was unchanged.
