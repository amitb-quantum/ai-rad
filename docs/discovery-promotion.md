# Discovery Promotion

AI-RAD treats prototype observations as candidates, not specifications. The promotion workflow is explicit:

`observation -> DISC-nnn -> BR-nnn -> TEST-BR-nnn`

Record a discovery:

```bash
airad discover "A submitter MUST NOT approve their own expense." \
  --class authorization --severity critical --during prototype
```

Promote it only after choosing a concrete verification:

```bash
airad promote DISC-001 \
  --verification "Attempt self-approval and assert that authorization is denied."
```

Discovery and requirement IDs are monotonically allocated within a project and never renumbered. Promotion records the discovery ID, source artifact, originating activity, and timestamp. A discovery can be promoted only once. The requirement starts as `active`; it does not become verified merely by promotion.

Supported classes are `authorization`, `behavior`, `data`, `operations`, `performance`, `reliability`, `security`, `usability`, and `value`. Severities are `low`, `medium`, `high`, and `critical`.

