# Assurance invariants

AI-RAD's release decision follows these public invariants:

1. Missing, malformed, ambiguous, failing, or unevaluable required evidence denies.
2. Generation authority is not release authority.
3. File existence alone never establishes artifact completeness.
4. Requirements, criteria, and evidence use stable reciprocal identifiers.
5. Gate-eligible tests come from a parseable, unchanged JUnit artifact, not manual totals.
6. Evidence is bound to the current specification and governed source snapshot.
7. Attached evidence is additionally bound to repository identity, approved scope,
   target commit, repository policy, evaluator, environment, and execution receipt.
8. A reviewer can classify an exception but cannot silently weaken a required check.
9. Repeated evaluation of unchanged decision inputs has identical decision semantics.
10. `ALLOW` is bounded to the declared claims and evidence; it is not certification.

The implementation-level M3–M6 records remain available in
[DEVELOPMENT_ASSURANCE_INVARIANTS.md](DEVELOPMENT_ASSURANCE_INVARIANTS.md) and the
milestone adjudications. Where historical language differs, this document and the
current code define the 0.1.2 public framing.
