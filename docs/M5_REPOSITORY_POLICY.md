# M5 Repository Policy

## Reviewed untracked exceptions

Untracked content denies by default. A review can authorize one exact relative path only when it records category, reason, reviewer, review time, content hash, and an explicit declaration that the file is not release-relevant. Absolute paths, traversal, and blanket patterns such as `*`, `**`, and `**/*` are rejected.

At evaluation time exactly one applicable review must match the current path and bytes. Release-relevant content always blocks. The repository policy hash is bound into scope approval, receipts, evidence, and gate evaluation, so policy edits stale earlier authorization.

## Symlink semantics

Git mode `120000` is hashed as link-target metadata; AI-RAD does not follow it while snapshotting. A governed symlink is allowed only when its target is relative, stays inside the repository, and resolves directly to one tracked, governed regular file. Absolute, escaping, missing, directory, untracked, excluded, or chained-link targets deny.

## Submodule semantics

Git mode `160000` is hashed as its gitlink commit. A governed submodule requires an initialized checkout whose `HEAD` equals that gitlink and whose worktree is clean. Missing, mismatched, or dirty submodule state denies.

## FlexKV local-file review

The real FlexKV checkout retained four pre-existing untracked files. M5 reviewed them by exact path without adding them to release scope:

| Path | Category | Basis for non-release relevance |
| --- | --- | --- |
| `README.md:Zone.Identifier` | `os_metadata` | Windows download-zone metadata; not imported, packaged, or referenced. |
| `GEMINI.md` | `local_configuration` | Local assistant/architecture guidance; not part of package, tests, demo, or CI. |
| `gemini_assistant.py` | `tooling` | Standalone local Google GenAI example with no tracked references. |
| `scripts/review_scheduler.py` | `tooling` | Standalone local review helper with no tracked references. |

These are narrow local exceptions, not a general permission for untracked content. A fifth unknown path still denies. Their content hashes are recorded in the external policy, and any byte change requires a new review.
