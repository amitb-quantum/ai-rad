# Repository policy

Repository policy defines what Git and filesystem state is acceptable when
attached-project evidence is captured and evaluated.

Tracked modifications, staged changes, unexpected untracked files, changed Git
links, or submodule mismatch deny release. A reviewer may classify a narrowly
defined untracked path as release-irrelevant, record a reason and reviewer, and
explicitly approve the exception. An exception never converts a release-relevant
artifact into irrelevant state.

Generated caches, logs, compiler products, model-training state, raw inputs, and
processed datasets are not classified from directory names alone. The attached
scope must reflect each repository's native assurance model and distinguish:

- governed implementation or experiment logic;
- authoritative design/specification inputs;
- governed data inputs;
- derived evidence or reproducible outputs; and
- local or disposable state.

The detailed M5 policy design is preserved in
[M5_REPOSITORY_POLICY.md](M5_REPOSITORY_POLICY.md). Current gate behavior is also
summarized in [ASSURANCE_INVARIANTS.md](ASSURANCE_INVARIANTS.md).
