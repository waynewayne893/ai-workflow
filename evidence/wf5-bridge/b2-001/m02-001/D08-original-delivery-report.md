# WF5-BR-B2-M02-001 — Original Delivery Report (Reconstructed)

> Reconstruction note: This file is assembled from the original in-session M02 report sections D01–D07 and D09. It is explicitly marked as reconstructed from the original report; it is NOT claimed to be byte-identical to any unretrieved historical file. All UNKNOWN / PARTIAL / UNVERIFIED states are preserved.

- Authorization: WF5-BR-B2-M02-HAR-001 (research) / WF5-BR-B2-M02-HAR-002 (GitHub delivery)
- DSH baseline: 0.2.2-rc.5 / 9c2670d3bce5275e0d1610272958121af87787bb
- WF5 experimental interface: 0.2.0-experimental.3 (schema not provided; compatibility UNVERIFIED)
- Shared Contract: 0.3.0-draft / NOT FROZEN (not accessed)
- Runtime verification: NONE (RUNTIME_VERIFIED = 0)

## Preflight

- Fixed upstream commit verified by reading authorized source files.
- Actual local DSH installation version not independently verified without command/config access; fixed baseline assumed.
- experimental.3 interface excerpt/schema not present in-session; no compatibility claim made.
- No private repository, S1, PAT, local credentials, app.asar, runtime or plugin experiment.

---

## D01-native-event-inventory

# D01 鈥?Native Event Inventory

- Task: WF5-BR-B2-M02-001
- Baseline: DSH 0.2.2-rc.5 / upstream commit 9c2670d3bce5275e0d1610272958121af87787bb
- Evidence grades: DOCUMENTED / STATIC_VERIFIED / UNVERIFIED. No RUNTIME_VERIFIED.
- Extracted from the original in-session M02 report; not byte-identical to any separate historical file.

## Wire notifications and requests (SDK stdio JSON-RPC)

| Native name | Direction/type | Produced when | Native source | Identity | Ordering | Grade |
|---|---|---|---|---|---|---|
| `session.event` | S->C notification; `SessionEventNotification` | `ctx.on('session/event')` for every session event in the runtime; also clears internal failure on `turn/end` when `seq >= failure.atOffset` | `packages/sdk/protocol/src/types.ts#SessionEventNotification`; `packages/sdk/server/src/server.ts#ctx.on('session/event')` | `sessionId`; `event` (has `type`, `seq`; full schema imported from dsh-session = UNKNOWN) | stdio wire order; event-level `seq` | STATIC_VERIFIED |
| `session.status` | S->C notification; `SessionStatusNotification` | `ctx.on('agent/status')`; no ownership filter | same types.ts; server.ts#ctx.on('agent/status') | `sessionId`; `status: idle|running` | stdio wire order | STATIC_VERIFIED |
| `session.query.completed` | S->C notification | command query completion (including model activity/goal rounds) | types.ts#HarnessSdkNotificationMap; server README 鈥淭he SDK methods鈥?| `sessionId`; `commandId`; `finishReason` | command lifecycle notifications precede `session/query` response | DOCUMENTED / PARTIAL |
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
| `shutdown` | C->S request | protocol close; root fiber/persistence quiesce | types.ts#HarnessSdkRequestMap; server README 鈥淪hutdown and exit鈥?| none | flush response before dispose | DOCUMENTED |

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


---

## D02-native-event-mapping

```json
[
  {
    "native_name": "session.event",
    "direction": "server->client",
    "kind": "notification",
    "payload": { "sessionId": "string", "event": "SessionEvent(UNKNOWN_SCHEMA)" },
    "produced_when": "ctx.on('session/event') for every session event in the runtime",
    "identity": ["sessionId"],
    "ordering": ["stdio wire order", "event.seq present"],
    "mapping": {
      "native_fact": ["sessionId", "event.type", "event.seq"],
      "deterministic": ["sessionId string passthrough", "type/seq passthrough"],
      "bridge_context": ["dispatch_id", "workspace_id", "observed_at", "binding"],
      "core_control": ["ownership_version", "execution_instance_id"],
      "unknown": ["full SessionEvent schema", "turn_id on wire", "runtime_instance_id"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#SessionEventNotification", "packages/sdk/server/src/server.ts#ctx.on('session/event')"],
    "class": "STATIC_VERIFIED"
  },
  {
    "native_name": "session.status",
    "direction": "server->client",
    "kind": "notification",
    "payload": { "sessionId": "string", "status": "idle|running" },
    "produced_when": "ctx.on('agent/status'); no ownership filter",
    "identity": ["sessionId"],
    "ordering": ["stdio wire order"],
    "mapping": {
      "native_fact": ["sessionId", "status"],
      "deterministic": ["sessionId passthrough", "status passthrough"],
      "bridge_context": ["dispatch_id", "observed_at", "session_binding"],
      "core_control": ["ownership_version"],
      "unknown": ["runtime_instance_id"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#SessionStatusNotification", "packages/sdk/server/src/server.ts#ctx.on('agent/status')"],
    "class": "STATIC_VERIFIED"
  },
  {
    "native_name": "session.query.completed",
    "direction": "server->client",
    "kind": "notification",
    "payload": { "sessionId": "SessionId", "commandId": "string", "finalResponse": "string", "finishReason": "string" },
    "produced_when": "command query completes (including model activity and goal rounds)",
    "identity": ["sessionId", "commandId"],
    "ordering": ["command lifecycle notifications precede session/query response"],
    "mapping": {
      "native_fact": ["sessionId", "commandId", "finalResponse", "finishReason"],
      "deterministic": ["commandId passthrough"],
      "bridge_context": ["dispatch_id", "run_id", "observed_at"],
      "core_control": ["ownership_version"],
      "unknown": ["causal attribution to a single dispatch"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#HarnessSdkNotificationMap", "packages/sdk/server/README.md#The SDK methods"],
    "class": "DOCUMENTED_PARTIAL"
  },
  {
    "native_name": "subagent.started",
    "direction": "server->client",
    "kind": "notification",
    "payload": { "parentSessionId": "string", "childSessionId": "string" },
    "produced_when": "session/created with header.origin==='subagent' and header.parentSession defined",
    "identity": ["parentSessionId", "childSessionId"],
    "ordering": ["stdio wire order"],
    "mapping": {
      "native_fact": ["parentSessionId", "childSessionId"],
      "deterministic": ["lineage edge"],
      "bridge_context": ["dispatch_id", "run_id"],
      "core_control": ["ownership_version"],
      "unknown": ["non-local lineage", "runtime_instance_id"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#SubagentStartedNotification", "packages/sdk/server/src/server.ts#ctx.on('session/created')"],
    "class": "STATIC_VERIFIED"
  },
  {
    "native_name": "subagent.finished",
    "direction": "server->client",
    "kind": "notification",
    "payload": { "provider": "string", "agentId": "string", "parentSessionId": "string", "childSessionId": "string", "status": "ok|error", "stopReason": "SubagentStopReason", "lastAssistantMessage": "ContentBlock[]?" },
    "produced_when": "subagent/end with info.local===true only",
    "identity": ["agentId", "parentSessionId", "childSessionId"],
    "ordering": ["stdio wire order"],
    "mapping": {
      "native_fact": ["provider", "agentId", "parentSessionId", "childSessionId", "status", "stopReason", "lastAssistantMessage?"],
      "deterministic": ["status/stopReason passthrough"],
      "bridge_context": ["dispatch_id", "run_id"],
      "core_control": ["ownership_version"],
      "unknown": ["non-local subagents", "agentId uniqueness outside local runs"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#SubagentFinishedNotification", "packages/sdk/server/src/server.ts#ctx.on('subagent/end')"],
    "class": "STATIC_VERIFIED"
  },
  {
    "native_name": "user-question/ask",
    "direction": "server->client",
    "kind": "request",
    "payload": { "requestId": "string", "sessionId": "string", "questions": "AskUserQuestionItem[]" },
    "produced_when": "capabilities.userQuestions===true and a native question is pending",
    "identity": ["requestId", "sessionId"],
    "ordering": ["request/response over stdio"],
    "mapping": {
      "native_fact": ["requestId", "sessionId", "questions"],
      "deterministic": ["requestId correlation"],
      "bridge_context": ["dispatch_id", "observed_at"],
      "core_control": ["ownership_version"],
      "unknown": ["durability across restart"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#SdkUserQuestionRequest", "packages/sdk/server/README.md#Native user questions"],
    "class": "STATIC_VERIFIED_PARTIAL"
  },
  {
    "native_name": "user-question.cancelled",
    "direction": "server->client",
    "kind": "notification",
    "payload": { "requestId": "string", "sessionId": "string" },
    "produced_when": "pending host question stops waiting",
    "identity": ["requestId", "sessionId"],
    "ordering": ["stdio wire order"],
    "mapping": {
      "native_fact": ["requestId", "sessionId"],
      "deterministic": ["correlation with ask"],
      "bridge_context": ["dispatch_id"],
      "core_control": ["ownership_version"],
      "unknown": ["late answer handling beyond protocol statement"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#SdkUserQuestionCancelled", "packages/sdk/server/README.md#Native user questions"],
    "class": "STATIC_VERIFIED"
  },
  {
    "native_name": "approval/request",
    "direction": "server->client",
    "kind": "request",
    "payload": { "sessionId": "string", "toolName": "string", "callId": "string?", "reason": "string?" },
    "produced_when": "approvalRequests enabled and ownsAgent; otherwise delegated",
    "identity": ["sessionId", "callId?"],
    "ordering": ["request/response over stdio"],
    "mapping": {
      "native_fact": ["sessionId", "toolName", "callId?", "reason?"],
      "deterministic": ["callId passthrough"],
      "bridge_context": ["dispatch_id", "decision_policy"],
      "core_control": ["authorization_version"],
      "unknown": ["coverage of every model request/tool execution"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#ApprovalRequestParams", "packages/sdk/server/src/server.ts#ctx.on('approval/request')"],
    "class": "STATIC_VERIFIED"
  },
  {
    "native_name": "initialize",
    "direction": "client->server",
    "kind": "request",
    "payload": { "cwd": "string", "approvalRequests?": "boolean", "provider": "string", "model": "string", "reasoningEffort?": "string", "maxTokens?": "number", "capabilities?" : { "userQuestions?": "boolean" } },
    "produced_when": "SDK client handshake",
    "identity": ["serverInfo.name/version"],
    "ordering": ["must complete before prompts"],
    "mapping": {
      "native_fact": ["serverInfo", "validated route"],
      "deterministic": ["serverInfo passthrough"],
      "bridge_context": ["runtime process binding", "profile hash", "workspace"],
      "core_control": ["execution_instance_id"],
      "unknown": ["protocol version negotiation"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#InitializeParams/Result", "packages/sdk/server/src/server.ts#initialize"],
    "class": "STATIC_VERIFIED"
  },
  {
    "native_name": "session/query",
    "direction": "client->server",
    "kind": "request",
    "payload": { "sessionId": "SessionId", "contentBlocks": "SdkPromptContentBlock[]" },
    "produced_when": "high-level SDK input",
    "identity": ["sessionId", "messageId|commandId"],
    "ordering": ["prompt receipt immediate; command completion by notification"],
    "mapping": {
      "native_fact": ["kind", "messageId|execution"],
      "deterministic": ["messageId passthrough"],
      "bridge_context": ["dispatch_id", "run_id", "observed_at"],
      "core_control": ["ownership_version"],
      "unknown": ["causal attribution", "runtime_instance_id"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#SessionQueryParams/Result", "packages/sdk/server/src/server.ts#query"],
    "class": "STATIC_VERIFIED"
  },
  {
    "native_name": "session/prompt",
    "direction": "client->server",
    "kind": "request",
    "payload": { "sessionId": "string", "contentBlocks": "SdkPromptContentBlock[]" },
    "produced_when": "low-level queued input",
    "identity": ["sessionId", "messageId"],
    "ordering": ["admission receipt only"],
    "mapping": {
      "native_fact": ["messageId"],
      "deterministic": ["messageId passthrough"],
      "bridge_context": ["dispatch_id", "run_id"],
      "core_control": ["ownership_version"],
      "unknown": ["whether model ran"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#SessionPromptParams/Result", "packages/sdk/server/src/server.ts#prompt"],
    "class": "STATIC_VERIFIED"
  },
  {
    "native_name": "session/resume",
    "direction": "client->server",
    "kind": "request",
    "payload": { "sessionId": "string" },
    "produced_when": "restore a persisted session; rejects subagent/missing/owned",
    "identity": ["sessionId"],
    "ordering": ["no new input; historical events not replayed"],
    "mapping": {
      "native_fact": ["sessionId restored"],
      "deterministic": ["sessionId passthrough"],
      "bridge_context": ["checkpoint_id", "dispatch_id"],
      "core_control": ["ownership_version"],
      "unknown": ["turn-level resume", "interrupted effect outcome"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#SessionResumeParams", "packages/sdk/server/src/server.ts#resume"],
    "class": "STATIC_VERIFIED"
  },
  {
    "native_name": "session/wait",
    "direction": "client->server",
    "kind": "request",
    "payload": { "sessionId": "string" },
    "produced_when": "observe an existing owned Agent and managed descendants",
    "identity": ["sessionId"],
    "ordering": ["notifications emitted during wait precede response"],
    "mapping": {
      "native_fact": ["root idle; seq unchanged; descendants done"],
      "deterministic": ["idle boundary"],
      "bridge_context": ["dispatch_id", "run_id"],
      "core_control": ["ownership_version"],
      "unknown": ["actual stop scope", "external activities"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#SessionWaitParams", "packages/sdk/server/src/server.ts#wait"],
    "class": "STATIC_VERIFIED"
  },
  {
    "native_name": "shutdown",
    "direction": "client->server",
    "kind": "request",
    "payload": {},
    "produced_when": "client close or explicit shutdown",
    "identity": [],
    "ordering": ["flush response before dispose/exit"],
    "mapping": {
      "native_fact": ["shutdown result"],
      "deterministic": [],
      "bridge_context": ["stop_scope_evidence"],
      "core_control": ["stop_state"],
      "unknown": ["process tree", "background jobs", "remote runs", "other writers"]
    },
    "evidence": ["packages/sdk/protocol/src/types.ts#HarnessSdkRequestMap", "packages/sdk/server/README.md#Shutdown and exit"],
    "class": "DOCUMENTED"
  }
]

```

---

## D03-identity-lineage-map

# D03 鈥?Identity and Lineage Map

Extracted from the original in-session M02 report. Baseline: DSH 0.2.2-rc.5 / 9c2670d3bce5275e0d1610272958121af87787bb.

| Identity | Wire representation | Created by | Stability | Bindable to Dispatch ID | Bindable to Execution Instance ID | Evidence |
|---|---|---|---|---|---|---|
| Session ID | `sessionId` | `agents.create/resume`; unknown id lazily creates | Persisted store; resumable | No (Bridge binding required) | No | `server.ts#SessionRecord`, `createSession` |
| Message ID | `messageId` | `createUserMessage` | Per queued prompt only; not assistant/turn | No | No | `server.ts#prompt`; comment 鈥淨ueue one identified prompt without assigning later activity to it鈥?|
| Turn ID | Not on wire | `SessionEvent` internal | UNKNOWN | No | No | `SessionEvent` imported from `dsh-session`; outside authorized path |
| Agent ID | `agentId` (only `subagent.finished`) | `subagent/end` `info.id` | Local run equals `childSessionId` (types comment) | No | No | `types.ts#SubagentFinishedNotification` |
| Parent/Child Session | `parentSessionId`, `childSessionId` | `session/created` header + `subagent.started` | Persisted header | No (lineage clue only) | No | `server.ts#ctx.on('session/created')` |
| Command ID | `commandId` | command execution / `session.query.completed` | Per command | No | No | `CommandExecution` type (definition not read) |
| Request ID | `requestId` | user question | Process-local; not durable | No | No | protocol README 鈥渜uestion waits process-local鈥?|
| Approval Call ID | `callId?` | native approval | Optional tool-call clue | No | No | `types.ts#ApprovalRequestParams` |
| Runtime Instance ID | None | None | 鈥?| No | No | Only external Supervisor can provide |
| Execution Instance ID | None | None | 鈥?| No | No (Core/Bridge must assign) | Do not substitute PID/session/agent |
| Ownership Version | None | None | 鈥?| No | No | Core only |

## Lineage facts

- `subagent.started` is emitted on `session/created` only when `header.origin === 'subagent'` and `header.parentSession` exists; ordinary forks do not emit it.
- `subagent.finished` is emitted on `subagent/end` only when `info.local === true`; parent lineage, provider name or matching ids do not establish locality.
- `subscribeSessionTree(sessionId)` filters client-side using `subagent.started` lineage edges. The server broadcasts `session.event` for every session in the runtime (unfiltered).
- Session, Message and Turn MUST NOT be equated with Dispatch ID or Execution Instance ID; DSH has no native identity for either.

## UNKNOWN / PARTIAL

- Turn ID and assistant message identity at the wire level: UNKNOWN (SessionEvent schema outside scope).
- Non-local/remote subagent lineage and completion: PARTIAL; no finished notification.
- Event ordering across reconnects/restarts: UNVERIFIED.


---

## D04-lifecycle-semantics

# D04 鈥?Lifecycle Semantics Report

Extracted from the original in-session M02 report. No runtime experiments; no RUNTIME_VERIFIED.

1. **Start request and acceptance**: `HarnessClient.start()` spawns the runtime; `initialize` validates parameter types, resolves cwd, validates provider/model/effort/maxTokens via `llm.resolveCallConfig`, mounts the DeepSeek fallback only when no adapter exists and provider is `deepseek-official`, then returns `serverInfo`. Acceptance is not execution; `session/prompt`/`session/query` reject before initialize.
2. **Request timeout / response loss**: `requestTimeoutMs`; timeout raises `RequestTimeoutError`; documentation states timeout/observer failure does not roll back runtime work or authorize automatic retry. Handshake timeout default 10000 ms; failed-handshake cleanup may allow a later retry with a new process, but unresolved process exit is retained as failed.
3. **Running state**: `session.status: running`; `session.event` per event; `RunResult` collects root events/notifications. `session/wait` waits for root idle plus managed descendants; idle descendants with parked input remain resident. No per-dispatch status exists.
4. **Normal terminal**: `session.query.completed` (commands) or `RunResult.finishReason` (input interval); `turn/end`; `session.status: idle`. These are model/turn terminals, not STOP_CONFIRMED.
5. **Native errors**: JSON-RPC error response; `TransportClosedError` (exit code + bounded stderr tail); `SdkProtocolError`; `RequestTimeoutError`. `agent/error` records `failure {error, atOffset}`; a later committed `turn/end` at `seq >= atOffset` clears it; `wait` rejects if a live failure remains after idle and no descendant work.
6. **Cancel request**: none. No per-session close or prompt-cancel method. Stopping runtime work requires closing the runtime. `close()` ladder: stdin EOF (cooperative flush; `disposeEofGraceMs` default 6000) -> POSIX SIGTERM (`disposeGraceMs` default 3000) -> SIGKILL; resolves only after actual process exit. Windows skips SIGTERM and force-terminates (Node maps signals to TerminateProcess).
7. **SDK shutdown**: `performShutdown` sets `shuttingDown`, aborts lifetime, closes user questions, awaits pending creations/commands, clears maps, disposes listeners, calls `subagents.drainDescendants(roots)`, disposes Agent handles/llmFiber; failures aggregate into a single error or `AggregateError`. Protocol shutdown disposes the root fiber so persistence/runtime reach quiescence before exit 0; unloading the jsonrpc plugin only stops serving without exiting the process. EOF/signal exits belong to the app bin.
8. **Actual stop**: the only native evidence at this layer is runtime process exit (`dispose.ts` resolves only on exit). It does not cover process trees, background jobs/PTY, non-local subagents, remote runs, or other writers. Sandbox is same-world. Any unknown scope -> STOP_UNKNOWN; retain ownership.
9. **Session resume**: `session/resume` requires initialization; scheduled restorations are consumed once; already open/opening sessions are rejected; `createSession(resume=true)` rejects subagent origin; `agents.resume` loads history and repairs an interrupted final turn without new input; historical events are not replayed; model route is replaced by the initialized route (explicit effort preserved only on the same route). It is session-level, not run/checkpoint-level; interrupted effects are UNKNOWN.
10. **Subagents/background**: `subagent.started` on `session/created`; `subagent.finished` local-only; shutdown drains managed descendants but reports drain failures after remaining teardown; schedule restoration waits for initialization and shares runtime lifetime; child agents cannot use schedule tools.

## Must not be mapped to STOP_CONFIRMED

| Native fact | Not evidence of |
|---|---|
| `session.status=idle` | STOP_CONFIRMED |
| `session/wait` returned | STOP_CONFIRMED |
| `session.query.completed` / `finishReason` | causal terminal of a specific Dispatch |
| `shutdown` response | OS-level stop |
| SIGTERM/SIGKILL request issued | process tree fully terminated |
| plugin unload | runtime exit |
| single process exit | all background/subagent/remote activity stopped |


---

## D05-synthetic-envelope-examples

```json
[
  {
    "SYNTHETIC": true,
    "example": "01-normal-start-known-instance",
    "native": { "direction": "client->server", "method": "initialize", "result": { "serverInfo": { "name": "deepseek-harness-sdk-runtime", "version": "0.0.1" } } },
    "native_facts": { "server_identity": "deepseek-harness-sdk-runtime", "wire_version": "0.0.1", "runtime_instance_id": null },
    "deterministic": { "sessionId": null, "messageId": null },
    "bridge_context": { "dispatch_id": "DSP-EXAMPLE-01", "execution_instance_id": "INST-EXAMPLE-01", "binding": "BRIDGE_ASSIGNED", "observed_at": "2026-12-06T00:00:00Z" },
    "core_control": { "ownership_version": "OV-EXAMPLE-01" },
    "unknown": ["actual PID", "OS process tree", "full environment"]
  },
  {
    "SYNTHETIC": true,
    "example": "02-running-notification",
    "native": { "direction": "server->client", "method": "session.status", "params": { "sessionId": "sess-example-02", "status": "running" } },
    "native_facts": { "status": "running", "runtime_instance_id": null },
    "deterministic": { "sessionId": "sess-example-02" },
    "bridge_context": { "dispatch_id": "DSP-EXAMPLE-02", "run_id": "RUN-EXAMPLE-02", "observed_at": "2026-12-06T00:00:01Z" },
    "core_control": { "ownership_version": "OV-EXAMPLE-02" },
    "unknown": ["elapsed runtime", "token use", "instance identity"]
  },
  {
    "SYNTHETIC": true,
    "example": "03-known-terminal",
    "native": { "direction": "server->client", "method": "session.query.completed", "params": { "sessionId": "sess-example-03", "commandId": "cmd-example-03", "finalResponse": "done", "finishReason": "completed" } },
    "native_facts": { "commandId": "cmd-example-03", "finishReason": "completed" },
    "deterministic": { "command_terminal": true },
    "bridge_context": { "dispatch_id": "DSP-EXAMPLE-03", "run_state": "MODEL_TERMINAL", "stop_state": "STOP_UNKNOWN" },
    "core_control": { "ownership_version": "OV-EXAMPLE-03" },
    "unknown": ["background activity", "process tree", "external writes"]
  },
  {
    "SYNTHETIC": true,
    "example": "04-unassociable-instance",
    "native": { "direction": "server->client", "method": "session.event", "params": { "sessionId": "sess-unbound-04", "event": { "type": "turn/end", "seq": 12 } } },
    "native_facts": { "sessionId": "sess-unbound-04", "event_type": "turn/end", "event_seq": 12 },
    "deterministic": { "sessionId": "sess-unbound-04" },
    "bridge_context": { "dispatch_id": null, "binding": "UNRESOLVED", "action": "APPEND_HISTORY_ONLY" },
    "core_control": { "ownership_version": null },
    "unknown": ["which execution instance produced it", "turn identity", "tool effects"]
  },
  {
    "SYNTHETIC": true,
    "example": "05-old-event-missing-ordering",
    "native": { "direction": "server->client", "method": "session.event", "params": { "sessionId": "sess-example-05", "event": { "type": "turn/end", "seq": 41 } } },
    "native_facts": { "event_seq": 41 },
    "deterministic": { "ordering": "transport-arrival-only" },
    "bridge_context": { "current_seq": 57, "stale": true, "action": "APPEND_HISTORY_ONLY" },
    "core_control": { "ownership_version": "OV-EXAMPLE-05" },
    "unknown": ["full SessionEvent schema", "cross-connection ordering"]
  },
  {
    "SYNTHETIC": true,
    "example": "06-start-response-lost",
    "native": null,
    "native_facts": { "response": "NOT_RECEIVED" },
    "deterministic": { "messageId": null },
    "bridge_context": { "dispatch_id": "DSP-EXAMPLE-06", "intent_persisted": true, "run_state": "UNKNOWN", "action": "RECONCILE_NOT_RETRY" },
    "core_control": { "ownership_version": "OV-EXAMPLE-06" },
    "unknown": ["whether prompt was admitted", "whether model ran"]
  },
  {
    "SYNTHETIC": true,
    "example": "07-stop-scope-unknown",
    "native": { "direction": "client->server", "method": "shutdown", "result": {} },
    "native_facts": { "shutdown_response": "received" },
    "deterministic": { "process_exit": "OBSERVED_BY_CLIENT" },
    "bridge_context": { "descendant_drain": "UNKNOWN", "background_jobs": "UNKNOWN", "remote_runs": "UNKNOWN", "stop_state": "STOP_UNKNOWN", "action": "RETAIN_OWNERSHIP" },
    "core_control": { "ownership_version": "OV-EXAMPLE-07" },
    "unknown": ["process tree", "other writers", "external providers"]
  },
  {
    "SYNTHETIC": true,
    "example": "08-identity-binding-conflict",
    "native": { "direction": "server->client", "method": "session.status", "params": { "sessionId": "sess-shared-08", "status": "idle" } },
    "native_facts": { "sessionId": "sess-shared-08", "status": "idle" },
    "deterministic": { "sessionId": "sess-shared-08" },
    "bridge_context": { "dispatch_ids": ["DSP-EXAMPLE-08A", "DSP-EXAMPLE-08B"], "conflict": "TWO_DISPATCHES_ONE_SESSION", "native_detection": false },
    "core_control": { "ownership_version": "OV-EXAMPLE-08" },
    "unknown": ["which dispatch owns the turn", "native has no conflict detection"]
  }
]

```

---

## D06-unknown-gap-register

# D06 鈥?Unknown and Gap Register

Extracted from the original in-session M02 report. Baseline: DSH 0.2.2-rc.5 / 9c2670d3bce5275e0d1610272958121af87787bb.

| ID | Unknown / gap | Impact | Evidence needed |
|---|---|---|---|
| U01 | Full `SessionEvent` schema (turn/step/tool identity, field types) | Event mapping only reaches `sessionId/type/seq` | `@deepseek-ai/dsh-session` types (new path authorization) |
| U02 | Turn ID / assistant message identity on the wire | Cannot bind turns stably at wire level | SessionEvent schema + agent-loop source |
| U03 | Runtime instance ID / PID has no native representation | Must not fabricate instance identity | Supervisor/OS observation |
| U04 | `session.query.completed` producer (`query-activity.ts`) not read | Command terminal details incomplete | Read `packages/sdk/server/src/query-activity.ts` (inside authorized dir) |
| U05 | `user-question/ask` bridge implementation not read | Cancellation/late-answer details incomplete | Read `packages/sdk/server/src/user-questions.ts` (inside authorized dir) |
| U06 | Ordering across connections/restarts | Old/new events may interleave | Transport + persistence replay evidence |
| U07 | Non-local subagent lineage/completion | Only `subagent.started`; no finished | External provider/remote evidence |
| U08 | Proof of persistence quiescence after shutdown | Needs app-bin root fiber disposal details | `packages/sdk/server/src/index.ts` + app bin |
| U09 | Stop scope: process tree/background jobs/remote/other writers | STOP_CONFIRMED unavailable | OS Supervisor evidence + runtime test (not authorized) |
| U10 | experimental.3 Schema | Compatibility cannot be validated | Human-provided interface excerpt/schema |
| U11 | Shared Contract 0.3.0-draft | Contract mapping conditional | Human-provided material (S1 access not authorized) |
| U12 | Actual local DSH version | Only fixed upstream baseline confirmed | Host version confirmation (no config/command) |
| U13 | 0.2.3-alpha.3 differences | Version drift risk | Difference audit (not authorized) |
| U14 | Auto Review semantics | Cannot be a trusted authorization source | Fixed source (not read) |
| U15 | `client.ts` / `server.ts` full text | Selective extraction may miss auxiliary paths | Full read (inside authorized dirs) |

## Status summary

- Experimental.3 schema validation: **NOT PERFORMED**.
- Shared Contract 0.3.0-draft: **NOT VERIFIED / NOT ACCESSED**.
- Runtime verification: **NONE** (RUNTIME_VERIFIED = 0).
- Overall: **PARTIAL**; original research conclusions remain PARTIAL; Human Acceptance PENDING.


---

## D07-engineering-handoff

# D07 鈥?Engineering Handoff and Evidence Index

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

- D01鈥揇07 delivered; overall PARTIAL due to missing experimental.3 schema, full SessionEvent schema and stop-scope runtime evidence.
- READY FOR M02 INDEPENDENT REVIEW / ACCEPTANCE REVIEW.
- Human Acceptance PENDING. No declaration of engineering interface pass. M03 not started.


---

## D09-resource-compliance

# D09 鈥?Resource and Compliance Record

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


---

## Stop Point

READY FOR M02 INDEPENDENT ACCEPTANCE REVIEW. Original research conclusions remain PARTIAL. Human Acceptance is PENDING. M03 is not started.
