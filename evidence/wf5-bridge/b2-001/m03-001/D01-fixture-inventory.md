# D01 — Fixture Inventory

- Task: WF5-BR-B2-M03-001
- Baselines: DSH 0.2.2-rc.5 / 9c2670d3bce5275e0d1610272958121af87787bb; input SHA ed637c00109c206803b13dba512c190bf22c820f; M02 accepted evidence 2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030.
- Evidence basis: reviewed native facts in M03-HAR-001 §3 and M02 accepted evidence. No new source reads in the research phase.
- All observations are synthetic (`kind: SYNTHETIC`). No `CONTROL_DECISION` was generated. Synthetic fixtures are not real Runtime evidence.

| Fixture ID | Group | File | Native inputs | Representative fact | Key unknown | Assertion refs |
|---|---|---|---|---|---|---|
| fx01-handshake-ready | FX01 Normal Lifecycle | D02 | capabilities | initialize handshake completed | dispatch acceptance | B2-T01, B2-T17 |
| fx01-input-enqueued | FX01 Normal Lifecycle | D02 | start | messageId returned (input enqueued) | model execution | B2-T01, B2-T03 |
| fx01-running-terminal | FX01 Normal Lifecycle | D02 | status | running then native terminal observed | whole-dispatch completion | B2-T04, B2-T06 |
| fx02-ack-lost-known-instance | FX02 Launch Response Loss | D03 | start | runtime ledger shows an instance created | initial acknowledgement | B2-T03, B2-T15, B2-T16 |
| fx02-ack-lost-unknown-execution | FX02 Launch Response Loss | D03 | reconcile | no native evidence of execution | actual execution | B2-T03, B2-T16 |
| fx05-cancel-no-native-rpc | FX05 Cancellation and Stop | D04 | cancel | no native per-session cancel RPC; adapter candidate only | stop | B2-T06, B2-T07 |
| fx05-stop-partial-observation | FX05 Cancellation and Stop | D04 | verify_stop | instance stopped; process tree active; background unknown | complete stop | B2-T07 |
| fx06-process-tree-jobs-unknown | FX06 Downstream Activity | D04 | verify_stop | process tree stopped; background jobs unknown | downstream stop | B2-T07 |
| fx06-remote-other-writers | FX06 Downstream Activity | D04 | verify_stop | remote runs active; other writers unknown | downstream stop | B2-T07, B2-T18 |
| fx03-duplicate-late-event | FX03 Event Ordering | D05 | status | duplicate and late event observed | event validity | B2-T04, B2-T11 |
| fx03-conflicting-terminal | FX03 Event Ordering | D05 | verify_stop | same-instance contradictory terminal facts preserved | current valid terminal | B2-T04, B2-T14 |
| fx04-unassociable-instance | FX04 Identity and Lineage | D05 | status | event with no trusted instance binding | execution instance | B2-T01, B2-T14 |
| fx04-subagent-lineage | FX04 Identity and Lineage | D05 | status | local subagent started/finished | non-local lineage | B2-T07, B2-T14 |
| fx04-trusted-binding-conflict | FX04 Identity and Lineage | D05 | status | two dispatch ids bound to one session | ownership binding | B2-T01, B2-T14 |
| fx07-session-resume-vs-checkpoint | FX07 Recovery and Handoff | D05 | resume | session restored without new input | checkpoint continuation | B2-T08, B2-T12 |
| fx08-error-resource-unknown | FX08 Errors and Resource Unknown | D05 | quota | RequestTimeoutError and quota unavailable | execution and cost | B2-T15, B2-T18 |

## Coverage summary

- 16 fixtures; at least one per FX01–FX08.
- All `observations[].kind` are `SYNTHETIC`.
- No fixture claims `STOP_CONFIRMED`; stop-observation unknowns are explicit.
- No real Runtime instance id, dispatch id or ownership version was fabricated; such fields remain in `unknowns` or fixture facts only.
- Formal JSON Schema validation is NOT automated here; structural checks only. Codex owns formal validation.
