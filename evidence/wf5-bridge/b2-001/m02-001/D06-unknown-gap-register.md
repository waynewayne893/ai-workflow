# D06 — Unknown and Gap Register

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
