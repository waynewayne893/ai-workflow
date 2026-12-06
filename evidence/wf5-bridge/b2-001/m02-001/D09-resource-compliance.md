# D09 — Resource and Compliance Record

## Research delivery (M02-001, HAR-001)

- Research messages: 16 / 20 (15 tool-execution messages + 1 final report).
- Read-only tool calls: 15 / 24 (including 1 failed `web_fetch`; no repeated failures).
- New source reads: `packages/sdk/protocol/src/types.ts`; `packages/sdk/client/src/{types.ts,client.ts,dispose.ts}`; `packages/sdk/server/src/server.ts` (all within authorized directories).
- Reused M01 evidence: SDK client/protocol/server README, sdk-app README, checkpoint policy README, agent-lifecycle, etc.
- No new source research beyond authorized paths. No credentials, private repos, S1, PAT, local host config or app.asar.
- No Runtime experiment; no commands, file creation, clone, install, Cordis injection, plugin loading, GitHub writes during research.
- Extra models/subagents/AgentTeams/paid APIs: 0.
- Experimental.3 Schema: not provided -> compatibility UNVERIFIED.
- Evidence grades: DOCUMENTED / STATIC_VERIFIED / UNVERIFIED; RUNTIME_VERIFIED = 0.
- Original research status: PARTIAL; Human Acceptance PENDING.

## GitHub delivery (M02-001, HAR-002)

- Authorized repository: `waynewayne893/ai-workflow`; Issue #5.
- Authorized branch: `research/wf5-bridge-b2-m02-001`.
- Fixed parent commit: `eac9b7de9497e35da0b24c8c9f00693256d4e5cc`.
- Authorized directory: `evidence/wf5-bridge/b2-001/m02-001/`.
- Preflight: GitHub token/SSH valid as `waynewayne893`; parent commit fetched by SHA; branch created at parent; remote branch absent at preflight.
- Allowed actions: create branch, commit archive, push, remote readback, one Issue #5 receipt comment.
- Not performed: Force Push, PR, merge, issue close, other branches/files, other repositories, credential creation, paid resources, Runtime.
- Sensitive/JSON checks and SHA-256 manifest are performed before commit; actual remote SHA/tree/parent/file list are recorded in the final delivery receipt and Issue #5 comment.
- D10 execution field records delivery at archive time; commit SHA is recorded after push in the final receipt (a file cannot contain its own resulting commit SHA without a second commit).
