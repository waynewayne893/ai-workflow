# WF5-BR-B2-M03-001 — Original Delivery Report (Reconstructed)

> Reconstruction note: assembled from the original in-session M03 report sections D01–D07 and D09. Marked as reconstructed; NOT claimed byte-identical to an unretrieved historical file. All UNKNOWN/PARTIAL states preserved. All fixtures are synthetic; no real Runtime evidence.

- Research authorization: WF5-BR-B2-M03-HAR-001
- Delivery authorization: WF5-BR-B2-M03-HAR-002
- DSH baseline: 0.2.2-rc.5 / 9c2670d3bce5275e0d1610272958121af87787bb
- Formal input SHA: ed637c00109c206803b13dba512c190bf22c820f
- M02 accepted evidence: 2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030
- Experimental interface: 0.2.0-experimental.3 (schema provided; formal validation NOT performed here)
- Shared Contract: 0.3.0-draft / NOT FROZEN (not modified)
- Native facts basis: reviewed facts in M03-HAR-001 §3; no new source reads in research phase.

---

## D01-fixture-inventory

# D01 鈥?Fixture Inventory

- Task: WF5-BR-B2-M03-001
- Baselines: DSH 0.2.2-rc.5 / 9c2670d3bce5275e0d1610272958121af87787bb; input SHA ed637c00109c206803b13dba512c190bf22c820f; M02 accepted evidence 2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030.
- Evidence basis: reviewed native facts in M03-HAR-001 搂3 and M02 accepted evidence. No new source reads in the research phase.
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

- 16 fixtures; at least one per FX01鈥揊X08.
- All `observations[].kind` are `SYNTHETIC`.
- No fixture claims `STOP_CONFIRMED`; stop-observation unknowns are explicit.
- No real Runtime instance id, dispatch id or ownership version was fabricated; such fields remain in `unknowns` or fixture facts only.
- Formal JSON Schema validation is NOT automated here; structural checks only. Codex owns formal validation.


---

## D02-normal-lifecycle-fixtures

```json
[
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 1000,
    "fixture_id": "fx01-handshake-ready",
    "synthetic": true,
    "native_inputs": [
      { "operation": "capabilities", "payload": { "handshake": "initialize", "dispatch_id": "dispatch-fx01-01" } }
    ],
    "injected_faults": [],
    "observations": [
      { "kind": "SYNTHETIC", "source": "SDK_TRANSPORT", "fact": "initialize handshake completed and returned serverInfo", "evidence_ref": "fixture:fx01-handshake-ready/obs-1", "observed_at": 1000 }
    ],
    "unknowns": [
      { "field": "dispatch_acceptance", "reason": "initialize does not accept a WF5 engineering task" },
      { "field": "model_execution", "reason": "no prompt was enqueued" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T01", "test/b2.test.ts#B2-T17" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 1010,
    "fixture_id": "fx01-input-enqueued",
    "synthetic": true,
    "native_inputs": [
      { "operation": "start", "payload": { "dispatch_id": "dispatch-fx01-02", "prompt": "synthetic prompt" } }
    ],
    "injected_faults": [],
    "observations": [
      { "kind": "SYNTHETIC", "source": "SDK_TRANSPORT", "fact": "session/prompt returned a messageId receipt (input enqueued)", "evidence_ref": "fixture:fx01-input-enqueued/obs-1", "observed_at": 1010 }
    ],
    "unknowns": [
      { "field": "model_execution", "reason": "an admission receipt does not prove the model ran" },
      { "field": "dispatch_completion", "reason": "no terminal fact observed" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T01", "test/b2.test.ts#B2-T03" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 1020,
    "fixture_id": "fx01-running-terminal",
    "synthetic": true,
    "native_inputs": [
      { "operation": "status", "payload": { "run_id": "run-fx01-03" } }
    ],
    "injected_faults": [],
    "observations": [
      { "kind": "SYNTHETIC", "source": "RUNTIME_LEDGER", "fact": "session.status observed as running", "evidence_ref": "fixture:fx01-running-terminal/obs-1", "observed_at": 1020 },
      { "kind": "SYNTHETIC", "source": "RUNTIME_LEDGER", "fact": "native terminal observed after running", "evidence_ref": "fixture:fx01-running-terminal/obs-2", "observed_at": 1030 }
    ],
    "unknowns": [
      { "field": "dispatch_completion", "reason": "a native terminal is not a causal whole-dispatch completion" },
      { "field": "stop_scope", "reason": "no stop observation provided" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T04", "test/b2.test.ts#B2-T06" ]
  }
]

```

---

## D03-launch-reconciliation-fixtures

```json
[
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 2000,
    "fixture_id": "fx02-ack-lost-known-instance",
    "synthetic": true,
    "native_inputs": [
      { "operation": "start", "payload": { "dispatch_id": "dispatch-fx02-01", "prompt": "synthetic prompt" } }
    ],
    "injected_faults": [
      { "boundary": "after durable runtime intake", "behavior": "response-lost" }
    ],
    "observations": [
      { "kind": "SYNTHETIC", "source": "RUNTIME_LEDGER", "fact": "an instance was created and recorded", "evidence_ref": "fixture:fx02-ack-lost-known-instance/obs-1", "observed_at": 2000 },
      { "kind": "SYNTHETIC", "source": "BRIDGE_JOURNAL", "fact": "dispatch intent persisted before launch", "evidence_ref": "fixture:fx02-ack-lost-known-instance/obs-2", "observed_at": 1999 }
    ],
    "unknowns": [
      { "field": "initial_acknowledgement", "reason": "injected response loss" },
      { "field": "dispatch_completion", "reason": "only instance creation is known" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T03", "test/b2.test.ts#B2-T15", "test/b2.test.ts#B2-T16" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 2010,
    "fixture_id": "fx02-ack-lost-unknown-execution",
    "synthetic": true,
    "native_inputs": [
      { "operation": "reconcile", "payload": { "dispatch_id": "dispatch-fx02-02" } }
    ],
    "injected_faults": [
      { "boundary": "after bridge-to-runtime send", "behavior": "response-lost" }
    ],
    "observations": [
      { "kind": "SYNTHETIC", "source": "BRIDGE_JOURNAL", "fact": "no native acknowledgement or execution fact was received", "evidence_ref": "fixture:fx02-ack-lost-unknown-execution/obs-1", "observed_at": 2010 }
    ],
    "unknowns": [
      { "field": "actual_execution", "reason": "response loss prevents proof of execution or non-execution" },
      { "field": "retry_eligibility", "reason": "automatic retry is not authorized" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T03", "test/b2.test.ts#B2-T16" ]
  }
]

```

---

## D04-stop-downstream-fixtures

```json
[
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 3000,
    "fixture_id": "fx05-cancel-no-native-rpc",
    "synthetic": true,
    "native_inputs": [
      { "operation": "cancel", "payload": { "dispatch_id": "dispatch-fx05-01", "run_id": "run-fx05-01" } }
    ],
    "injected_faults": [
      { "boundary": "adapter boundary", "behavior": "native-cancel-unavailable" }
    ],
    "observations": [
      { "kind": "SYNTHETIC", "source": "ADAPTER", "fact": "fixed SDK exposes no per-session close or prompt-cancel RPC; cancellation is an adapter-level candidate scenario", "evidence_ref": "fixture:fx05-cancel-no-native-rpc/obs-1", "observed_at": 3000 }
    ],
    "unknowns": [
      { "field": "stop", "reason": "no native cancel means stop cannot be inferred" },
      { "field": "coverage", "reason": "runtime close is not a per-session cancel" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T06", "test/b2.test.ts#B2-T07" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 3010,
    "fixture_id": "fx05-stop-partial-observation",
    "synthetic": true,
    "native_inputs": [
      { "operation": "verify_stop", "payload": { "execution_instance_id": "inst-fx05-02" } }
    ],
    "injected_faults": [
      { "boundary": "supervisor observation", "behavior": "partial-stop-evidence" }
    ],
    "observations": [
      { "kind": "SYNTHETIC", "source": "SUPERVISOR", "fact": "runtime instance process stopped", "evidence_ref": "fixture:fx05-stop-partial-observation/obs-1", "observed_at": 3010 },
      { "kind": "SYNTHETIC", "source": "SUPERVISOR", "fact": "process tree still active", "evidence_ref": "fixture:fx05-stop-partial-observation/obs-2", "observed_at": 3011 }
    ],
    "unknowns": [
      { "field": "background_jobs", "reason": "supervisor returned no observation" },
      { "field": "complete_stop", "reason": "process tree is still active" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T07" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 3020,
    "fixture_id": "fx06-process-tree-jobs-unknown",
    "synthetic": true,
    "native_inputs": [
      { "operation": "verify_stop", "payload": { "execution_instance_id": "inst-fx06-01" } }
    ],
    "injected_faults": [],
    "observations": [
      { "kind": "SYNTHETIC", "source": "SUPERVISOR", "fact": "process tree reported stopped", "evidence_ref": "fixture:fx06-process-tree-jobs-unknown/obs-1", "observed_at": 3020 },
      { "kind": "SYNTHETIC", "source": "SUPERVISOR", "fact": "background jobs scope not observed", "evidence_ref": "fixture:fx06-process-tree-jobs-unknown/obs-2", "observed_at": 3021 }
    ],
    "unknowns": [
      { "field": "background_jobs", "reason": "observation missing; cannot claim stopped" },
      { "field": "stop_confirmed", "reason": "any unknown scope retains STOP_UNKNOWN" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T07" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 3030,
    "fixture_id": "fx06-remote-other-writers",
    "synthetic": true,
    "native_inputs": [
      { "operation": "verify_stop", "payload": { "execution_instance_id": "inst-fx06-02" } }
    ],
    "injected_faults": [],
    "observations": [
      { "kind": "SYNTHETIC", "source": "SUPERVISOR", "fact": "remote run reported active", "evidence_ref": "fixture:fx06-remote-other-writers/obs-1", "observed_at": 3030 },
      { "kind": "SYNTHETIC", "source": "SUPERVISOR", "fact": "other writer scope not observed", "evidence_ref": "fixture:fx06-remote-other-writers/obs-2", "observed_at": 3031 }
    ],
    "unknowns": [
      { "field": "other_writers", "reason": "no observation" },
      { "field": "stop_confirmed", "reason": "remote activity is active" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T07", "test/b2.test.ts#B2-T18" ]
  }
]

```

---

## D05-event-identity-recovery-fixtures

```json
[
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 4000,
    "fixture_id": "fx03-duplicate-late-event",
    "synthetic": true,
    "native_inputs": [
      { "operation": "status", "payload": { "run_id": "run-fx03-01" } }
    ],
    "injected_faults": [
      { "boundary": "transport", "behavior": "duplicate-and-late-delivery" }
    ],
    "observations": [
      { "kind": "SYNTHETIC", "source": "SDK_TRANSPORT", "fact": "duplicate event with a lower sequence was observed", "evidence_ref": "fixture:fx03-duplicate-late-event/obs-1", "observed_at": 4000 },
      { "kind": "SYNTHETIC", "source": "BRIDGE_JOURNAL", "fact": "late event appended to history; current state not overwritten", "evidence_ref": "fixture:fx03-duplicate-late-event/obs-2", "observed_at": 4001 }
    ],
    "unknowns": [
      { "field": "event_validity", "reason": "low sequence alone does not prove invalidity" },
      { "field": "cross_connection_order", "reason": "transport ordering is only local" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T04", "test/b2.test.ts#B2-T11" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 4010,
    "fixture_id": "fx03-conflicting-terminal",
    "synthetic": true,
    "native_inputs": [
      { "operation": "verify_stop", "payload": { "execution_instance_id": "inst-fx03-02" } }
    ],
    "injected_faults": [
      { "boundary": "event stream", "behavior": "contradictory-terminals" }
    ],
    "observations": [
      { "kind": "SYNTHETIC", "source": "RUNTIME_LEDGER", "fact": "terminal A (succeeded) observed for the current instance", "evidence_ref": "fixture:fx03-conflicting-terminal/obs-1", "observed_at": 4010 },
      { "kind": "SYNTHETIC", "source": "RUNTIME_LEDGER", "fact": "terminal B (failed) observed for the same current instance", "evidence_ref": "fixture:fx03-conflicting-terminal/obs-2", "observed_at": 4011 }
    ],
    "unknowns": [
      { "field": "current_valid_terminal", "reason": "trusted contradictory terminals are preserved as conflict material" },
      { "field": "stop_confirmed", "reason": "terminal events are not stop observations" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T04", "test/b2.test.ts#B2-T14" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 4020,
    "fixture_id": "fx04-unassociable-instance",
    "synthetic": true,
    "native_inputs": [
      { "operation": "status", "payload": { "run_id": "run-fx04-01" } }
    ],
    "injected_faults": [],
    "observations": [
      { "kind": "SYNTHETIC", "source": "SDK_TRANSPORT", "fact": "session.event arrived for a session with no trusted execution-instance binding", "evidence_ref": "fixture:fx04-unassociable-instance/obs-1", "observed_at": 4020 }
    ],
    "unknowns": [
      { "field": "execution_instance_id", "reason": "runtime instance identity must come from independent binding evidence" },
      { "field": "dispatch_id", "reason": "no trusted dispatch binding" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T01", "test/b2.test.ts#B2-T14" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 4030,
    "fixture_id": "fx04-subagent-lineage",
    "synthetic": true,
    "native_inputs": [
      { "operation": "status", "payload": { "run_id": "run-fx04-02" } }
    ],
    "injected_faults": [],
    "observations": [
      { "kind": "SYNTHETIC", "source": "RUNTIME_LEDGER", "fact": "in-process subagent.started observed with parent/child session lineage", "evidence_ref": "fixture:fx04-subagent-lineage/obs-1", "observed_at": 4030 },
      { "kind": "SYNTHETIC", "source": "RUNTIME_LEDGER", "fact": "in-process subagent.finished observed for the same child", "evidence_ref": "fixture:fx04-subagent-lineage/obs-2", "observed_at": 4031 }
    ],
    "unknowns": [
      { "field": "non_local_lineage", "reason": "subagent.finished covers local in-process runs only" },
      { "field": "remote_child_state", "reason": "no native notification" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T07", "test/b2.test.ts#B2-T14" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 4040,
    "fixture_id": "fx04-trusted-binding-conflict",
    "synthetic": true,
    "native_inputs": [
      { "operation": "status", "payload": { "run_id": "run-fx04-03" } }
    ],
    "injected_faults": [
      { "boundary": "control binding", "behavior": "two-dispatches-one-session" }
    ],
    "observations": [
      { "kind": "SYNTHETIC", "source": "CORE_BINDING", "fact": "dispatch A and dispatch B both reference the same session id as a trusted current binding", "evidence_ref": "fixture:fx04-trusted-binding-conflict/obs-1", "observed_at": 4040 }
    ],
    "unknowns": [
      { "field": "ownership", "reason": "trusted binding conflict must be preserved; native has no conflict detection" },
      { "field": "current_attempt", "reason": "cannot choose a winner from native events" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T01", "test/b2.test.ts#B2-T14" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 4050,
    "fixture_id": "fx07-session-resume-vs-checkpoint",
    "synthetic": true,
    "native_inputs": [
      { "operation": "resume", "payload": { "session_id": "sess-fx07-01", "checkpoint_ref": "checkpoint-fx07-01" } }
    ],
    "injected_faults": [],
    "observations": [
      { "kind": "SYNTHETIC", "source": "RUNTIME_LEDGER", "fact": "session/resume restored persisted session without submitting new input", "evidence_ref": "fixture:fx07-session-resume-vs-checkpoint/obs-1", "observed_at": 4050 }
    ],
    "unknowns": [
      { "field": "checkpoint_continuation", "reason": "native session resume is not a WF5 engineering checkpoint continuation" },
      { "field": "interrupted_effect_outcome", "reason": "effect completion is not established" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T08", "test/b2.test.ts#B2-T12" ]
  },
  {
    "interface_version": "0.2.0-experimental.3",
    "input_sha": "ed637c00109c206803b13dba512c190bf22c820f",
    "host_os": { "name": "synthetic", "version": null },
    "runtime_version": "mock-runtime/0.2",
    "observed_at": 4060,
    "fixture_id": "fx08-error-resource-unknown",
    "synthetic": true,
    "native_inputs": [
      { "operation": "quota", "payload": { "account": "synthetic", "window": "day" } }
    ],
    "injected_faults": [
      { "boundary": "request timeout", "behavior": "RequestTimeoutError" }
    ],
    "observations": [
      { "kind": "SYNTHETIC", "source": "SDK_TRANSPORT", "fact": "RequestTimeoutError observed; runtime work is not proven rolled back", "evidence_ref": "fixture:fx08-error-resource-unknown/obs-1", "observed_at": 4060 },
      { "kind": "SYNTHETIC", "source": "ADAPTER", "fact": "no native quota/cost observation available", "evidence_ref": "fixture:fx08-error-resource-unknown/obs-2", "observed_at": 4061 }
    ],
    "unknowns": [
      { "field": "execution_after_timeout", "reason": "timeout does not prove rollback or stop" },
      { "field": "cost", "reason": "resource data unknown" }
    ],
    "formal_assertion_refs": [ "test/b2.test.ts#B2-T15", "test/b2.test.ts#B2-T18" ]
  }
]

```

---

## D06-evidence-and-unknown-register

# D06 鈥?Evidence and Unknown Register

- Task: WF5-BR-B2-M03-001
- Baselines: DSH 0.2.2-rc.5 / 9c2670d3bce5275e0d1610272958121af87787bb; input SHA ed637c00109c206803b13dba512c190bf22c820f; M02 accepted evidence 2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030.
- Research phase used the reviewed native facts in M03-HAR-001 搂3; no new source reads were needed. No real Runtime experiment.

## Schema validation status

- Formal JSON Schema engine validation: **NOT PERFORMED**.
- Manual structural checks only (required keys, enum values, `synthetic: true`, all observations `SYNTHETIC`, no `CONTROL_DECISION`, non-empty evidence refs/assertion refs, UTF-8 no BOM).
- Codex owns formal validation against the provided `0.2.0-experimental.3` fixture schema and formal Envelope conversion.

## Evidence sources used

| Source | Use | Status |
|---|---|---|
| M03-HAR-001 搂3 approved native facts | lifecycle, identity, error/termination semantics | Provided/reviewed |
| M02 accepted evidence commit `2c1e7afd鈥 | M02 native event mapping and corrections | Accepted evidence |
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


---

## D07-engineering-handoff

# D07 鈥?Engineering Handoff

- Task: WF5-BR-B2-M03-001
- Deliverables: 16 synthetic fixtures across FX01鈥揊X08, grouped in D02鈥揇05.
- All observations are `SYNTHETIC`; no `CONTROL_DECISION`; no real Runtime evidence.
- Research status: PARTIAL. Formal schema validation and Envelope conversion remain for Codex.

## Codex tasks (not implemented here)

1. Validate every fixture object against the provided `0.2.0-experimental.3` schema using a real JSON Schema validator.
2. Convert selected fixtures to the formal Native Event Envelope excerpt semantics (interface version, identity correlation, launch/stop observation, binding).
3. Implement/verify the candidate B2 assertions referenced by the fixtures; do not treat references as existing passing tests.
4. Confirm `launch_observation` and `stop_observation` handling: no native observation directly grants `STOP_CONFIRMED`; any unknown scope keeps `STOP_UNKNOWN`.
5. Add formal negative tests for identity conflicts, conflicting terminals, late/duplicate events, launch response loss, and downstream stop unknowns.
6. Review `unknowns` and keep explicit UNKNOWN/PARTIAL states; do not synthesize missing identity.
7. Keep formal DB-02 execution enum normalization in Codex; D10 is a raw receipt only.

## Fixture usage contract

- `native_inputs` are synthetic scenario labels/parameters; they do not represent a complete method list.
- `observations` are synthetic facts; `source` labels distinguish Supervisor/Bridge/Core/transport roles only within the synthetic scenario.
- `unknowns` must remain visible in any downstream Envelope; do not silently drop or fill.
- `formal_assertion_refs` are traceability labels (B2-Txx), not evidence that assertions exist or pass.
- `fixture_id` is stable within the archive; do not reuse for a different scenario.
- `observed_at` is a synthetic integer clock, not wall-clock time.

## Handoff boundaries

- No Native Adapter implementation, no standalone authority, no shared-contract modification, no B3 runtime.
- No claim of experimental.3 compatibility or Human acceptance.
- D08 is reconstructed from the session report; not byte-identical to an unretrieved historical file.

## Suggested next authorization

- Codex independent schema validation + formal assertion implementation.
- M03 independent acceptance review.
- B3 real-runtime planning only after separate Human authorization.


---

## D09-resource-compliance

# D09 鈥?Resource and Compliance Record

## Research phase (HAR-001)

- Research messages: within the 16-message limit; final counts in the delivery receipt.
- Read-only source tool calls: 0 (used the reviewed facts in M03-HAR-001 搂3 and M02 accepted evidence).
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


---

## Stop Point

READY FOR M03 INDEPENDENT ACCEPTANCE REVIEW. Synthetic fixtures only; no Runtime evidence; experimental.3 schema validation and formal assertions remain for Codex. Human acceptance PENDING. M03 not self-accepted; Codex Native Adapter implementation, Standalone Authority, shared-contract modification, and B3 are NOT started.
