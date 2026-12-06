# D01 — Native Event Inventory

- Task: WF5-BR-B2-M02-001
- Baseline: DSH 0.2.2-rc.5 / upstream commit 9c2670d3bce5275e0d1610272958121af87787bb
- Evidence grades: DOCUMENTED / STATIC_VERIFIED / UNVERIFIED. No RUNTIME_VERIFIED.
- Extracted from the original in-session M02 report; not byte-identical to any separate historical file.

## Wire notifications and requests (SDK stdio JSON-RPC)

| Native name | Direction/type | Produced when | Native source | Identity | Ordering | Grade |
|---|---|---|---|---|---|---|
| `session.event` | S->C notification; `SessionEventNotification` | `ctx.on('session/event')` for every session event in the runtime; also clears internal failure on `turn/end` when `seq >= failure.atOffset` | `packages/sdk/protocol/src/types.ts#SessionEventNotification`; `packages/sdk/server/src/server.ts#ctx.on('session/event')` | `sessionId`; `event` (has `type`, `seq`; full schema imported from dsh-session = UNKNOWN) | stdio wire order; event-level `seq` | STATIC_VERIFIED |
| `session.status` | S->C notification; `SessionStatusNotification` | `ctx.on('agent/status')`; no ownership filter | same types.ts; server.ts#ctx.on('agent/status') | `sessionId`; `status: idle|running` | stdio wire order | STATIC_VERIFIED |
| `session.query.completed` | S->C notification | command query completion (including model activity/goal rounds) | types.ts#HarnessSdkNotificationMap; server README “The SDK methods” | `sessionId`; `commandId`; `finishReason` | command lifecycle notifications precede `session/query` response | DOCUMENTED / PARTIAL |
| `subagent.started` | S->C notification; `SubagentStartedNotification` | `ctx.on('session/created')` with `header.origin === 'subagent'` and parent defined | types.ts; server.ts#ctx.on('session/created') | `parentSessionId`; `childSessionId` | stdio wire order | STATIC_VERIFIED |
| `subagent.finished` | S->C notification; `SubagentFinishedNotification` | `ctx.on('subagent/end')` with `info.local === true` only | types.ts; server.ts#ctx.on('subagent/end') | `provider`; `agentId`; parent/child ids; `status ok|error`; `stopReason`; `lastAssistantMessage?` | stdio wire order; local only | STATIC_VERIFIED |
| `approval/request` | S->C request | `approvalRequests` enabled and `ownsAgent`; otherwise `next()` | types.ts#ApprovalRequestParams; server.ts#ctx.on('approval/request') | `sessionId`; `toolName`; `callId?`; `reason?` | per-request; only `allowed-once` grants one operation | STATIC_VERIFIED |
| `user-question/ask` | S->C request | `capabilities.userQuestions === true`; native question pending | types.ts#SdkUserQuestionRequest; server README | `requestId`; `sessionId`; `questions` | request/response; cancel correlates by `requestId` | STATIC_VERIFIED / PARTIAL |
| `user-question.cancelled` | S->C notification | pending host question stops waiting | types.ts#SdkUserQuestionCancelled | `requestId`; `sessionId` | stdio wire order | STATIC_VERIFIED |
| `initialize` | C->S request | SDK handshake; validates route; optional DeepSeek fallback | types.ts#InitializeParams/Result; server.ts#initialize | `serverInfo.name/version` | must complete before prompts | STATIC_VERIFIED |
| `session/prompt` | C->S request | low-level queued input | types.ts#SessionPromptParams/Result; server.ts#prompt | `sessionId` -> `messageId` (admission only) | receipt immediate | STATIC_VERIFIED |
| `session/query` | C->S request | high-level input; command routing or prompt fallback | types.ts#SessionQueryParams/Result; server.ts#query | `sessionId`; prompt=`messageId`; command=`execution` | command notifications precede response | STATIC_VERIFIED |
| `session/resume` | C->S request | restore persisted session; rejects subagent/missing/owned | types.ts#SessionResumeParams; server.ts#resume | `sessionId` | no new input; history not replayed | STATIC_VERIFIED |
| `session/wait` | C->S request | wait for owned Agent and managed descendants | types.ts#SessionWaitParams; server.ts#wait | `sessionId` | notifications during wait precede response | STATIC_VERIFIED |
| `session/working-directory/get|set` | C->S request | read/change Session directory; unknown id creates Session without a model turn | types.ts; server.ts#getWorkingDirectory/setWorkingDirectory | `sessionId`; `cwd` | request/response | STATIC_VERIFIED |
| `shutdown` | C->S request | protocol close; root fiber/persistence quiesce | types.ts#HarnessSdkRequestMap; server README “Shutdown and exit” | none | flush response before dispose | DOCUMENTED |

## Internal Cordis events that feed the wire

| ctx event | Handling | Output |
|---|---|---|
| `session/event` | clear failure on `turn/end` + `seq`; forward `session.event` | all sessions |
| `agent/error` | record `SessionRecord.failure = {error, atOffset: agent.session.seq}` | no wire notification |
| `agent/status` | forward `session.status` (no ownership check) | all agents |
| `session/created` | subagent origin + parent -> `subagent.started` | child sessions |
| `subagent/end` | `info.local` -> `subagent.finished` | local only |
| `approval/request` | `approvalRequests` + `ownsAgent` -> wire request; else next | SDK-owned agents |
| `schedule/resolve-agent` | wait for initialization; restore/create; reject when shutting down | reminder sessions |

## Status fields

- `session.status`: `idle | running` (whole-agent).
- `SdkRunStatus`: `ok | error`.
- `RunResult.finishReason`: `string | null`.
- `SessionRecord.failure.atOffset`: internal only; cleared by a later committed `turn/end` at `seq >= atOffset`.
- Full `SessionEvent` schema (turn/step/tool identities) is imported from `@deepseek-ai/dsh-session`; outside the authorized path -> UNKNOWN.

## Limitations

- `session.event` is broadcast for every session, not filtered to SDK-owned sessions.
- `subagent.finished` is local-only; non-local/remote subagents have no completion notification.
- No runtime instance id, PID, dispatch id or execution instance id exists on the wire.
