# D04 — Lifecycle Semantics Report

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
