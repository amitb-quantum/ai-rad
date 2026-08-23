# M7 public repository audit

## Result

**PASS — no release-blocking credential or private-data finding.**

The audit covers every tracked path, including symlinks. It combines a
deterministic high-confidence scanner (`scripts/check_public_repo.py`) with manual
review of filenames, URLs, email-like values, absolute paths, environment data,
large files, generated artifacts, and release-facing documentation.

## Findings and disposition

| Finding | Classification | Disposition |
| --- | --- | --- |
| `/home/manager/...` paths in M3–M7 evidence | Safe reproducibility metadata | Preserved in milestone docs and `provenance/`; not used as public defaults. |
| Absolute target/state paths in M4–M6 pilot scripts | Historical bounded-pilot configuration | Preserved for reproducibility and separated from public installation. |
| A named-user Miniforge fallback in runtime code | Machine-specific public-runtime assumption | Replaced with home-relative Miniforge/Miniconda and `PATH` discovery. |
| `airad-pilot@example.invalid` and `example.invalid` URLs | Reserved test fixtures | Preserved; they cannot identify a real mailbox or service. |
| Public FlexKV GitHub URL in M4 evidence | Public provenance | Preserved. It is evidence, not a private dependency. |
| `schemas` and `templates` symlinks | Public convenience links | Verified to resolve inside the repository to tracked package resources. |
| Build, coverage, cache, venv, and local assurance-state paths | Generated/local state | Ignored and not tracked. |
| Historical environment package inventories and hashes | Safe technical provenance | Preserved; no credentials or private service endpoints found. |

No Windows username, Windows home path, private hostname, API key, access token,
private key, password assignment, private dataset location, internal handoff file,
tracked environment, or oversized generated artifact was found.

## Automated policy

The check fails for high-confidence private-key or common token signatures,
sensitive credential filenames, files larger than 1 MB, unsafe/broken tracked
symlinks, and machine-specific home paths outside explicitly classified historical
evidence. Historical path retention is counted and reported rather than silently
ignored.

The final tracked-path count and exact scanner result are recorded in
`provenance/M7_FINAL_RUN.yaml` after the release-candidate commit is assembled.
Pattern scanning cannot prove that a repository contains no secret, so the
promotion hold point still requires an independent human diff review.
