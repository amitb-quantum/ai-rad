# Contributing to AI-RAD

Thank you for improving AI-RAD. Changes to an assurance tool need both useful
behavior and evidence that the behavior fails safely.

## Development setup

The release-candidate development platform is Ubuntu 26.04 LTS with Python 3.12.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e ".[test]"
python -m pytest -W error --cov=airad --cov-report=term-missing --cov-fail-under=80
```

The complete attached-project test suite also expects a named conda environment
called `ai-rad`; `environment.yml` creates the reference environment.

## Change expectations

1. Keep release decisions deterministic and fail closed.
2. Add a regression test for any decision-relevant behavior change or bug fix.
3. Preserve explicit SHA-256 and provenance bindings; do not silently migrate
   old evidence to new specifications, source, policy, or evaluators.
4. Update the public docs and `CHANGELOG.md` when behavior or limitations change.
5. Do not commit credentials, private URLs, personal data, generated environments,
   local assurance state, or target-repository artifacts.
6. Run the public audit and docs-link checks before submitting a change:

```bash
python scripts/check_public_repo.py
python scripts/check_docs_links.py
```

Small, reviewable changes are preferred. A contribution is not accepted merely
because generated code or tests look plausible; reviewers need to understand the
claim, evidence, and failure behavior.

## Reporting bugs and vulnerabilities

Use an ordinary issue for reproducible non-sensitive bugs. Do not disclose a
suspected vulnerability in a public issue; follow [SECURITY.md](SECURITY.md).

By participating, you agree to [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Contributions
are licensed under the repository's [Apache License 2.0](LICENSE).
