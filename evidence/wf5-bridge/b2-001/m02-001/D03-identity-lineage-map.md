# D03 — Identity and Lineage Map

Extracted from the original in-session M02 report. Baseline: DSH 0.2.2-rc.5 / 9c2670d3bce5275e0d1610272958121af87787bb.

| Identity | Wire representation | Created by | Stability | Bindable to Dispatch ID | Bindable to Execution Instance ID | Evidence |
|---|---|---|---|---|---|---|
| Session ID | `sessionId` | `agents.create/resume`; unknown id lazily creates | Persisted store; resumable | No (Bridge binding required) | No | `server.ts#SessionRecord`, `createSession` |
| Message ID | `messageId` | `createUserMessage` | Per queued prompt only; not assistant/turn | No | No | `server.ts#prompt`; comment “Queue one identified prompt without assigning later activity to it” |
| Turn ID | Not on wire | `SessionEvent` internal | UNKNOWN | No | No | `SessionEvent` imported from `dsh-session`; outside authorized path |
| Agent ID | `agentId` (only `subagent.finished`) | `subagent/end` `info.id` | Local run equals `childSessionId` (types comment) | No | No | `types.ts#SubagentFinishedNotification` |
| Parent/Child Session | `parentSessionId`, `childSessionId` | `session/created` header + `subagent.started` | Persisted header | No (lineage clue only) | No | `server.ts#ctx.on('session/created')` |
| Command ID | `commandId` | command execution / `session.query.completed` | Per command | No | No | `CommandExecution` type (definition not read) |
| Request ID | `requestId` | user question | Process-local; not durable | No | No | protocol README “question waits process-local” |
| Approval Call ID | `callId?` | native approval | Optional tool-call clue | No | No | `types.ts#ApprovalRequestParams` |
| Runtime Instance ID | None | None | — | No | No | Only external Supervisor can provide |
| Execution Instance ID | None | None | — | No | No (Core/Bridge must assign) | Do not substitute PID/session/agent |
| Ownership Version | None | None | — | No | No | Core only |

## Lineage facts

- `subagent.started` is emitted on `session/created` only when `header.origin === 'subagent'` and `header.parentSession` exists; ordinary forks do not emit it.
- `subagent.finished` is emitted on `subagent/end` only when `info.local === true`; parent lineage, provider name or matching ids do not establish locality.
- `subscribeSessionTree(sessionId)` filters client-side using `subagent.started` lineage edges. The server broadcasts `session.event` for every session in the runtime (unfiltered).
- Session, Message and Turn MUST NOT be equated with Dispatch ID or Execution Instance ID; DSH has no native identity for either.

## UNKNOWN / PARTIAL

- Turn ID and assistant message identity at the wire level: UNKNOWN (SessionEvent schema outside scope).
- Non-local/remote subagent lineage and completion: PARTIAL; no finished notification.
- Event ordering across reconnects/restarts: UNVERIFIED.
