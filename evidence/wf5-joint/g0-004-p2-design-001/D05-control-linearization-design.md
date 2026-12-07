# D05 · CONTROL-LINEARIZATION-DESIGN *(Workstream C)*

- **Task ID**: `WF5-G0-004-P2-DESIGN-001` | **Reference**: `WF5-JOINT-G0-027`

---

## 5.1 Why Widening Locks / Critical Sections Fails (`VERIFIED FACT` + Architectural Principle)

**[VERIFIED FACT]** In Core `FIX04` ([`mock.py:218-340`](https://github.com/waynewayne893/ai-workflow/blob/87b94eff015c24b626a8ef51102901607fc1d9a2/prototypes/g0-003-atomic-state-mock/mock.py#L218-L340)), `_evidence_lock` guards `_active_evidence` and `_unconfirmed_evidence`, and `AtomicState._transaction` uses SQLite `BEGIN IMMEDIATE`. Yet `REVIEW004-F01` proved that an ordinary `RuntimeError` raised *after* `FakeStarter.observe()` / `cancel()` / event validation and *before* `db.commit()` unwinds the stack, **rolls back SQLite**, skips `except (StoreUnavailable, CommitUnknown)`, pops `_active_evidence` in `finally`, and releases all locks — leaving `release()` free to commit `RELEASED` on stale `STOP_CONFIRMED`.

**Architectural Conclusion**: Widening locks or serializing threads CANNOT solve `REVIEW004-F01`, because **locks only prevent concurrent overlap; they do not survive stack unwinding, exception rollback, or process crashes**, and holding locks across external I/O introduces deadlock/liveness hazards.

---

## 5.2 Candidate Linearization Points **[CANDIDATE DESIGN]**

Control safety requires **four distinct, explicitly ordered Linearization Points**:

1. **`LP-1` — Evidence Admission Barrier (`T_admit`)**:
   - **Semantics**: The atomic transition proving "an authentic current/pending external fact has entered the control domain."
   - **Mechanism**: Strictly **decoupled from the state-reduction transaction**. Recorded in a durable **Pre-Reduction Admission Barrier** (e.g., an independent committed `evidence_barrier(barrier_id, dispatch_id, entry_point, evidence_digest, state='PENDING')` row or append-only WAL entry) **PLUS** a fail-closed in-memory quarantine fallback if writing the barrier itself raises `StoreUnavailable`/`CommitUnknown`.
   - **Invariant**: Once `T_admit` succeeds (or its write outcome is unknown), local rollback of `LP-2` **CANNOT** erase the existence of the barrier.
2. **`LP-2` — Evidence Reduction & Persistence Commit (`T_persist`)**:
   - **Semantics**: Atomic durable commit applying the admitted fact to the control projection (`intent`, `event_receipt`, `journal`, `blocked=1` / `PENDING_BINDING` / `PERSISTED_CONFLICT`) **AND atomically closing the matching `evidence_barrier` (`state='COMMITTED'`) in the same commit**.
   - **Failure Semantics**: If **ANY** exception (`RuntimeError`, `ValueError`, `TypeError`, `StoreUnavailable`, `CommitUnknown`, `OSError`, etc.) aborts `LP-2` before commit confirmation, the rollback reverts *both* the partial projection *and* the barrier closure — **leaving `evidence_barrier.state='PENDING'` durably intact on disk** (and keeping the grant quarantined in memory).
3. **`LP-3` — Claim / Release Conditional Commit (`T_decide`)**:
   - **Semantics**: Core's single authoritative conditional state transition (`HELD` / `RELEASE_PENDING` → `RELEASED` or new `HELD`).
   - **Mandatory Atomic Preconditions Checked Inside `T_decide`**:
     1. Current ownership matches `(global_ownership_key, dispatch_id, ownership_version, state)`;
     2. **Zero pending/quarantined admission barriers** (`SELECT COUNT(*) FROM evidence_barrier WHERE dispatch_id=? AND state='PENDING'` == 0 **AND** in-memory quarantine set empty for `dispatch_id`);
     3. Witness authenticity verified + `evidence_set_revision` unchanged + `authority_generation` & `revocation_revision` unchanged;
     4. Complete consistency re-check: zero `PERSISTED_CONFLICT`, zero `PENDING_BINDING` (including trusted `RUNNING`), zero uncertain stop gaps, valid `STOP_CONFIRMED` (6 scopes + drained) OR valid `NOT_STARTED_CONFIRMED`.
4. **`LP-4` — Permit Consumption (`T_consume`) vs Runtime Intake (`T_intake`)**:
   - **Semantics**: One-shot execution permit consumption commits durably (`T_consume`) *strictly before* calling external Runtime; Runtime acceptance commits independently (`T_intake`) inside the Runtime ledger. No cross-system atomicity is assumed; response loss between `T_consume` and `T_intake` yields `RUNTIME_RESULT_UNKNOWN`, retaining ownership until reconciliation (`WF5-INV-003`, `RV09`).

---

## 5.3 Mandatory Coverage of All Three `REVIEW004-F01` Entry Points **[CANDIDATE DESIGN]**

| Core Entry Point | Phase 1: Pre-Acquisition (Safe Abort Allowed) | `LP-1` (`T_admit`): Admission Crossing Point | Phase 2 / `LP-2` (`T_persist`): Reduction & Rollback Isolation | Outcome on Ordinary `RuntimeError` Before SQLite Commit |
| --- | --- | --- | --- | --- |
| **`reconcile_external(grant)`** | Validate grant structure; call `starter.observe(grant)`. Exception *before* observation returns (`C04-before-acquisition-control`) aborts cleanly (`ABORTED_NO_FACT`). | Immediately upon receiving an authentic `Observation` from `starter.observe()`, durably commit `evidence_barrier(state='PENDING', entry='reconcile_external')` before calling `AtomicState._observe()`. | `_observe()` reduces state/conflict & flips `evidence_barrier` to `'COMMITTED'` in one TX. Any `BaseException` leaves barrier `'PENDING'` + marks in-memory quarantine. | SQLite rolls back `_observe()`, **barrier remains `'PENDING'` on disk** + quarantine set populated → subsequent `release()` **DENIED** (fail-closed); `attempt=2` blocked. |
| **`cancel(grant)`** | Validate grant; invoke `starter.cancel(grant)`. Pre-call failure before calling external starter aborts cleanly. *(If `starter.cancel` fails after external mutation with `CancelUnknown`, treat as `ADMITTED_UNCONFIRMED_QUARANTINE`.)* | Immediately upon receiving an authentic post-cancel `Observation` (e.g., `RUNNING` / `STOP_UNKNOWN`) or ambiguous cancel outcome, durably commit `evidence_barrier(state='PENDING', entry='cancel')` before `AtomicState._observe()`. | Same as above: `_observe()` commits reduction + barrier closure atomically. Any `BaseException` leaves barrier `'PENDING'` + marks in-memory quarantine. | SQLite rolls back `_observe()`, **barrier remains `'PENDING'` on disk** → subsequent `release()` **DENIED**; `attempt=2` blocked. |
| **`record_event(event)`** | Verify event authenticity/provenance (`EL-INV-1`). Untrusted/forged events fail immediately (`REJECTED_UNTRUSTED`) without creating a barrier. | Once event passes authenticity check, payload is **already acquired**! Durably commit `evidence_barrier(state='PENDING', entry='record_event', event_id=...)` **BEFORE** executing `AtomicState._event()`. | `_event()` classifies (`APPLIED` / `DUPLICATE` / `CONFLICT` / `IGNORED` / `STALE`) & flips `evidence_barrier` to `'COMMITTED'` in one TX. Any `BaseException` before commit leaves barrier `'PENDING'` + marks quarantine. | SQLite rolls back `_event()`, **barrier remains `'PENDING'` on disk** → subsequent `release()` **DENIED**; `attempt=2` blocked. |

---

## 5.4 Semantic Isolation: Local SQLite/Store Rollback vs External Execution Reality

**Core Principle**: *Rolling back a local database transaction reverts local memory/disk writes, NEVER physical external execution.* An external runtime that was observed `RUNNING` or that emitted a conflicting `FAILED` terminal event remains an external fact regardless of whether a local wrapper threw `RuntimeError` during projection formatting or SQLite rolled back. Therefore:
- Local rollback MUST NEVER decrement `admitted_barrier_seq` or delete an already-committed `evidence_barrier(state='PENDING')`.
- Any unconfirmed/quarantined barrier MUST fail-closed on Release (`LP-3`) until either (a) a retry of deterministic reduction (`LP-2`) commits the persisted evidence payload cleanly, or (b) authorized adjudication resolves the barrier with an immutable audit record.

---

## 5.5 Exception & Recovery Responsibility Matrix **[CANDIDATE DESIGN]**

| Failure Scenario | Timing Relative to `LP-1` (`T_admit`) | Durable & Memory State After Failure | Release / Takeover Permitted? | Required Legal Recovery Responsibility |
| --- | --- | --- | :---: | --- |
| Local argument / pre-call error (`C04-before-acquisition-control`) | **Before `T_admit`** (no external fact obtained) | No barrier created; prior committed state unchanged | **YES** (if prior complete proof valid) | Caller fixes pre-call bug and retries; no quarantine needed. |
| Untrusted / forged envelope or spoofed caller | **Rejected at Authenticity Gate** | Logged in security audit; no barrier on target grant | **YES** (no DoS from untrusted input) | Security audit review; target task unaffected. |
| Ordinary processing exception (`RuntimeError`, `TypeError`, serialization error) | **After `T_admit`, before `T_persist`** | `evidence_barrier='PENDING'` durable on disk + in-memory quarantine active; projection TX rolled back | **NO (BLOCKED)** | Re-run reduction from staged evidence payload OR re-reconcile external runtime; clear barrier ONLY inside committed `LP-2` or authorized `ADJUDICATED_RESOLVED`. |
| Storage unavailable / Commit unknown during `T_admit` write | **At `T_admit` boundary** | In-memory quarantine active (durable barrier state unknown) | **NO (BLOCKED)** | Re-verify store availability + re-reconcile external runtime on live Core; on restart without durable barrier, see `AGY2-P04` residual gap. |
| Storage unavailable / Commit unknown during `T_persist` write | **After `T_admit`, at `T_persist`** | `evidence_barrier='PENDING'` on disk (or already committed) + in-memory quarantine active | **NO (BLOCKED)** | Re-read store to reconcile whether `LP-2` committed; if still `PENDING`, re-apply reduction or re-reconcile. |
| Process crash (`SIGKILL` / `os._exit`) **after** `T_admit` | **After `T_admit`, before `T_persist`** | `evidence_barrier='PENDING'` survives on disk! | **NO (BLOCKED)** | On restart, Core sees `PENDING` barrier on disk and blocks `release()` until reconciliation/adjudication closes it. |
| Process crash (`SIGKILL` / `os._exit`) **between** external return & `T_admit` (`AGY2-P04`) | **Before durable `T_admit` completes** | RAM observation lost; store shows prior state | **UNRESOLVED RESIDUAL GAP** | Requires mandatory fresh runtime reconciliation prior to release OR external runtime-side fencing (Option C). |
| Concurrent `release()` racing with active evidence ingestion | **Between `T_admit` and `T_persist`** | `T_decide` sees `evidence_barrier='PENDING'` (and/or revision bump) | **NO (BLOCKED)** | `release()` fails closed; caller retries release ONLY after evidence ingestion commits cleanly without conflict. |
