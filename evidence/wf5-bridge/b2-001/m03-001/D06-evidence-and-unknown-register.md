# D06 — Evidence and Unknown Register

- Task: WF5-BR-B2-M03-001
- Baselines: DSH 0.2.2-rc.5 / 9c2670d3bce5275e0d1610272958121af87787bb; input SHA ed637c00109c206803b13dba512c190bf22c820f; M02 accepted evidence 2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030.
- Research phase used the reviewed native facts in M03-HAR-001 §3; no new source reads were needed. No real Runtime experiment.

## Schema validation status

- Formal JSON Schema engine validation: **NOT PERFORMED**.
- Manual structural checks only (required keys, enum values, `synthetic: true`, all observations `SYNTHETIC`, no `CONTROL_DECISION`, non-empty evidence refs/assertion refs, UTF-8 no BOM).
- Codex owns formal validation against the provided `0.2.0-experimental.3` fixture schema and formal Envelope conversion.

## Evidence sources used

| Source | Use | Status |
|---|---|---|
| M03-HAR-001 §3 approved native facts | lifecycle, identity, error/termination semantics | Provided/reviewed |
| M02 accepted evidence commit `2c1e7afd…` | M02 native event mapping and corrections | Accepted evidence |
| M02 source references (`packages/sdk/protocol/`, `client/`, `server/`, `sdk-app/README.md`, checkpoint policy README) | Traceability only; no new reads | Referenced |
| Provided fixture schema and envelope excerpt | Fixture structure and semantics | Provided in authorization |

## M02 review corrections applied

| Correction | Application |
|---|---|
| M02-F01 | FX01 separates handshake ready, input enqueued, execution observed, and final result. |
| M02-F02 | FX05 stop materials do not omit best-effort protocol shutdown; native cancel is explicitly absent. |
| M02-F03 | FX03 keeps low-sequence/duplicate/late events as history; conflicting trusted terminals are preserved as conflict material. |
| M02-F04 | FX fixtures are native-mapping material; they are NOT validated experimental.3 Envelopes. |
| M02-F05 | Reports/observations distinguish Supervisor, Bridge and Core roles. |
| M02-F06 | No claim of complete wire-protocol coverage; 11 operations are scenario labels, not a complete method list. |
| M02-F07 | Files are written UTF-8; BOM check performed before delivery. |
| M02-F08 | D10 is a raw engineering receipt, not a formal DB-02 execution enum. |

## Unknown register

| ID | Unknown | Reason | Impact |
|---|---|---|---|
| U01 | Formal schema validity | No JSON Schema engine run | Codex must validate before acceptance |
| U02 | Envelope conversion | Envelope excerpt only; no formal Envelope schema | Fixtures remain pre-Envelope material |
| U03 | Real Runtime behavior | No Runtime experiment | All observations are SYNTHETIC |
| U04 | Runtime instance identity | Native has no instance id | `execution_instance_id` must come from independent binding |
| U05 | Stop scope | No runtime/OS observation | Fixtures keep `STOP_UNKNOWN` where scope is unknown |
| U06 | Non-local subagent behavior | Only local `subagent.finished` known | Remote child state UNKNOWN |
| U07 | Resource/cost truth | No quota/account API used | UNKNOWN |
| U08 | `SessionEvent` full schema | Outside reviewed facts | Turn-level fields not asserted |
| U09 | experimental.3 formal compatibility | Only provided schema/excerpt | PARTIAL; no compatibility claim |
| U10 | Formal test assertions | B2-T refs are traceability labels only | No new tests implemented |

## Candidate test mapping (traceability, not implemented)

| Fixture group | Candidate B2 refs |
|---|---|
| FX01 | B2-T01, B2-T03, B2-T04, B2-T06, B2-T17 |
| FX02 | B2-T03, B2-T15, B2-T16 |
| FX03 | B2-T04, B2-T11, B2-T14 |
| FX04 | B2-T01, B2-T07, B2-T14 |
| FX05/FX06 | B2-T06, B2-T07, B2-T18 |
| FX07 | B2-T08, B2-T12 |
| FX08 | B2-T15, B2-T18 |
