# D07 — Engineering Handoff and Evidence Index

Extracted from the original in-session M02 report. No capability normalizer, authorization guard, ownership controller or unified state machine was implemented.

## Evidence index

| File | Read scope | Symbols | Grade | Used by |
|---|---|---|---|---|
| `packages/sdk/protocol/src/types.ts` | Full (10,201 chars) + targeted | `InitializeParams/Result`, `SessionQueryParams/Result`, `SessionResumeParams`, `SessionWaitParams`, `SessionEventNotification`, `SessionStatusNotification`, `SubagentStartedNotification`, `SubagentFinishedNotification`, `HarnessSdkNotificationMap`, request maps, user-question/approval types | STATIC_VERIFIED | D01/D02/D03 |
| `packages/sdk/client/src/types.ts` | Full (4,532 chars) | `HarnessNotification`, `HarnessClientOptions`, `DeepSeekHarnessOptions`, `RunResult` | STATIC_VERIFIED | D02/D03/D04 |
| `packages/sdk/client/src/client.ts` | Symbols/methods (28,470-char file) | `HarnessClient`, `NotificationSubscription`, error classes, `subscribeSessionTree`, `close` | STATIC_VERIFIED (symbols); PARTIAL (bodies) | D01/D04 |
| `packages/sdk/client/src/dispose.ts` | Full (3,974 chars) | `disposeRuntimeProcess`, `forceTerminateWithin` | STATIC_VERIFIED | D04 |
| `packages/sdk/server/src/server.ts` | Selected sections (constructor, notifications, initialize/prompt/query/resume/wait, shutdown, createSession) | `SessionRecord`, `HarnessSdkJsonRpcServer` | STATIC_VERIFIED (read sections) | D01/D03/D04 |
| M01 reused: SDK client/protocol/server README, sdk-app README, checkpoint policy README, agent-lifecycle | Reused | Method table, limitations, shutdown, checkpoint barriers | DOCUMENTED | Cross-check |

## Handoff requirements for Codex

1. Envelope Normalizer: follow D02; only pass through `native_fact`/`deterministic`; `bridge_context` and `core_control` are injected by Bridge/Core, never inferred from native fields.
2. Identity Binder: `sessionId`/`messageId`/`commandId`/`callId` are correlation clues only; `dispatch_id`, `execution_instance_id`, `ownership_version` must be assigned by Core/Bridge.
3. History Store: append-only; stale/old-instance events get a `stale` marker, never overwrite current state.
4. Stop Verifier: accept Supervisor evidence for process tree/background jobs/subagents/remote scope; any unknown -> `STOP_UNKNOWN`; retain ownership.
5. Receipt Builder: bind `dispatch_id` + event interval + evidence hash; `finalResponse` is not a single causal result.
6. Conformance fixtures: use D05's eight SYNTHETIC samples; they are not real SDK results.
7. Not in scope: Capability Normalizer, Authorization Guard, Ownership Controller, unified state machine, runtime integration experiments (M03/B3 not authorized).

## Completion status

- D01–D07 delivered; overall PARTIAL due to missing experimental.3 schema, full SessionEvent schema and stop-scope runtime evidence.
- READY FOR M02 INDEPENDENT REVIEW / ACCEPTANCE REVIEW.
- Human Acceptance PENDING. No declaration of engineering interface pass. M03 not started.
