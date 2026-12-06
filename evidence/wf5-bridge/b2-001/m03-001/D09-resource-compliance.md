# D09 — Resource and Compliance Record

## Research phase (HAR-001)

- Research messages: within the 16-message limit; final counts in the delivery receipt.
- Read-only source tool calls: 0 (used the reviewed facts in M03-HAR-001 §3 and M02 accepted evidence).
- No new source reads; no private repository, S1, PAT, credentials, local host config or app.asar.
- No Runtime experiment; no commands, installs, plugins, Cordis injection, subagents or external model APIs.
- Fixtures are SYNTHETIC; no `CONTROL_DECISION`; no claim of experimental.3 schema validation.
- Original research status: PARTIAL; Human acceptance PENDING.

## Delivery phase (HAR-002)

- Repository: `waynewayne893/ai-workflow`; Issue #5.
- Branch: `research/wf5-bridge-b2-m03-001`; fixed parent `2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030`.
- Directory: `evidence/wf5-bridge/b2-001/m03-001/`.
- Allowed: one candidate commit, push, remote readback, one Issue #5 receipt comment.
- Not performed: Force Push, PR, merge, issue close, other branches/files, credentials, paid resources, Runtime.
- Pre-delivery checks: JSON structural validation, UTF-8 without BOM, sensitive-information scan, SHA-256 manifest.
- Actual delivery message/tool counts and remote SHA/tree readback are recorded in the final delivery receipt and Issue #5 comment.
- D10 is a raw engineering receipt; `commit_sha` is null by design (a file cannot contain its own resulting commit SHA without a second commit). The final receipt carries the commit/tree.
