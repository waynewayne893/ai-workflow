# D05 — DEFECT-1 & DEFECT-2 Independent Regression and `INT-FIX01-F01` (`WF5-BR-B2-INTEGRATION-AGY-002`)

> **Dimension Verdict**: `DEFECT-1`: **`PASS_IN_MOCK`** (`R01`) · `DEFECT-2`: **`PARTIAL`** (`R02` closed on known instance; **`INT-FIX01-F01` REPRODUCED** in `R03`)  
> **Machine Evidence**: [`independent-results.json`](D08-boundary-tests/independent-results.json) (`R01`, `R02`, `R03`)

---

## 1. `R01` — `DEFECT-1` Known-Instance Cross-Source Terminal Consistency (`PASS_IN_MOCK`)

`R01` independently exercised all `6` ordered contradictory terminal pairs (`SUCCEEDED`/`FAILED`/`CANCELLED`) × `5` ordering routes = **`30` combinations**, including premature `reconcile()` while `RUNNING`, ledger-first vs event-first, low-sequence (`seq=2` after `RUNNING@8`), and disk reopen checks (`x.reopen()`):
- Every combination persisted `TERMINAL_EVIDENCE_CONFLICT`, set `receipt.conflict = true`, forced `decideRelease` to `false`, held `core` state at `HELD`, and blocked successor claims/starts (`side_effect_count = 1`).
- Positive matching controls across all `3` legal terminal states (`SUCCEEDED`, `FAILED`, `CANCELLED`) released cleanly (`RELEASED`) and allowed authorized checkpointed resume (`start_request_count = 2`).
- **Conclusion**: `DEFECT-1` is closed in the synchronous single-instance mock model (subject to concurrency/snapshot findings in [D08](D08-boundary-tests/D08-independent-boundary-report.md)).

---

## 2. `R02` — `DEFECT-2` Lost-Ack Pre-Association Evidence Retention (`PASS_IN_MOCK` on Known `instance-1`)

`R02` verified `12` cross-source combinations (`response-lost` / `instance-1` absent prior to `reconcile()`) plus `6` isolation dispositions:
- Unmatched `response-lost` trusted terminal events enter `PENDING_INSTANCE_ASSOCIATION`, are reconciled by `associatePending` once `reconcile()` discovers `instance-1`, trigger `TERMINAL_EVIDENCE_CONFLICT` across all contradictory pairs, and block `RELEASED` & successor launch.
- Isolation checks confirmed `HISTORY_STALE` (wrong epoch/run/binding/duplicate) and `HISTORY_UNVERIFIED_SOURCE` remain cleanly isolated while valid current `ASSOCIATED_TERMINAL_EVIDENCE` is preserved.

---

## 3. `R03` — **`INT-FIX01-F01`**: Pending/In-Flight Trust Gaps Permitting Uncheckpointed Successor & Cross-Replay Binding (`DEFECT REPRODUCED`)

`R03` executed three independent probes (`probeA`, `probeB`, `probeC`) against FIX01 `src/bridge.ts` and reproduced three failure paths under `INT-FIX01-F01`:

1. **`probeA` (`PENDING_INSTANCE_ASSOCIATION` `FAILED` vs `NOT_STARTED_CONFIRMED` -> Uncheckpointed Successor)**:
   - Setup: `start(..., { launch: 'drop-before-runtime' })`, deliver a trusted `FAILED` event for the bound dispatch (`pending_consume_status = "PENDING_INSTANCE_ASSOCIATION"`), then `sealUnstarted(t, true)` + `reconcile(t.dispatch_id)`.
   - **Verified Failure**:
     - `reconcile_status`: `"NOT_STARTED_CONFIRMED"`
     - `receipt_execution`: `"NOT_STARTED"`, `receipt_conflict`: `false`
     - `pending_disposition_left`: `"PENDING_INSTANCE_ASSOCIATION"` (never reconciled)
     - `release()` returns `true` (`released_despite_trusted_pending_failed = true`, `predecessor_started_flag = false`)
     - **`successor_started_without_checkpoint = true`** (`start_request_count = 2`, `active_instance_count = 1`, `dispatch_instances = ["r03-succ"]`) despite trusted runtime `FAILED` evidence!
2. **`probeB` (`PENDING_INSTANCE_ASSOCIATION` `FAILED` Cross-Bound After `replay()`)**:
   - Setup: `drop-before-runtime` + trusted `PENDING_INSTANCE_ASSOCIATION` `FAILED` event + `sealUnstarted(t, true)` + `replay(...)`.
   - **Verified Failure**: `replay()` still launches `"RUNNING"`, assigns `instance-1` to the same `dispatch_id`, and subsequent `reconcile()` (`SUCCEEDED` ledger) triggers `associatePending` which binds the **pre-replay `FAILED` event to the post-replay `instance-1`** (`conflict_after_replay_bound_to_instance_1 = true`, `pending_event_disposition_after_replay = "ASSOCIATED_TERMINAL_EVIDENCE"`).
3. **`probeC` (`in-flight` Trusted `identity_correlation: 'CONFLICT'` Discarded as `HISTORY_STALE`)**:
   - Setup: `start(..., { launch: 'in-flight' })`, consume trusted `identity_correlation: 'CONFLICT'` event (`ev-id-conflict`).
   - **Verified Failure**: `Bridge.consume` returns **`HISTORY_STALE`** (`receipt_conflict = false`), then after ledger completes `SUCCEEDED`, `reconcile() -> MATCHED`, `verify_stop() -> STOP_CONFIRMED`, and `release()` returns **`true`** (`released_despite_prior_trusted_conflict = true`).
