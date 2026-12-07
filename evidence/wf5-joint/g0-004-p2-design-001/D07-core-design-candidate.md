# D07 · CORE-DESIGN-CANDIDATE *(Track A — Independent Design for `REVIEW004-F01`)*

- **Task ID**: `WF5-G0-004-P2-DESIGN-001` | **Reference**: `WF5-JOINT-G0-027`

---

## 7.1 Target Defect & Non-Regression Constraints (`VERIFIED FACT`)

In Track A `FIX04` (`87b94eff015c24b626a8ef51102901607fc1d9a2`), [`Core._persist_evidence`](https://github.com/waynewayne893/ai-workflow/blob/87b94eff015c24b626a8ef51102901607fc1d9a2/prototypes/g0-003-atomic-state-mock/mock.py#L296-L307) only adds `key` to `_unconfirmed_evidence` on `except (StoreUnavailable, CommitUnknown)`. When an ordinary processing exception (`RuntimeError`) occurs before `db.commit()` inside `_observe` or `_event`, SQLite rolls back (`atomic_state.py`), `_unconfirmed_evidence` remains empty, and `finally: _end_evidence(token)` clears `_active_evidence`, permitting subsequent `release()` to commit `RELEASED` and launch `attempt=2` across `reconcile_external`, `cancel`, and `record_event` (`REVIEW004-F01`).

---

## 7.2 Candidate Fix Design (`FIX05` Candidate — Storage-Backed Pre-Reduction Barrier) **[CANDIDATE DESIGN]**

Without widening `_evidence_lock` across external calls and without touching Bridge or Shared Contract:

1. **Durable `evidence_barrier` Table in `AtomicState`** (alongside existing `ownership`, `intent`, `event_receipt`, `journal`):
   - Schema concept: `evidence_barrier(barrier_id TEXT PRIMARY KEY, dispatch_id TEXT NOT NULL, entry_point TEXT NOT NULL, payload_digest TEXT NOT NULL, state TEXT NOT NULL CHECK(state IN ('PENDING','COMMITTED','ADJUDICATED')), created_seq INTEGER)`.
2. **Two-Phase Admission Protocol in `Core` (`mock.py`) + `AtomicState` (`atomic_state.py`)**:
   - **Pre-Acquisition Phase (`reconcile_external`, `cancel`)**: Call `FakeStarter.observe(grant)` / `FakeStarter.cancel(grant)` while holding only a lightweight in-flight observation token (`_active_evidence`). If an exception occurs *before* a trusted observation returns (`C04-before-acquisition-control`), pop the token and exit cleanly with zero `evidence_barrier` row created → liveness 100% preserved!
   - **Admission Phase (`LP-1` / `T_admit`)**:
     - For `reconcile_external` / `cancel`: Immediately after `FakeStarter` returns an authentic `Observation` (or ambiguous post-invocation `CancelUnknown`), call `state.admit_evidence_barrier(dispatch_id, entry_point, payload_digest)` in its own **minimal, zero-callback, auto-committed SQLite write transaction**.
     - For `record_event`: Immediately after authenticating event structure/provenance (before `_event()` reduction), call `state.admit_evidence_barrier(dispatch_id, 'record_event', payload_digest)`.
     - **Double-Fault Fail-Closed Rule**: If `admit_evidence_barrier` itself raises **any** `BaseException` (`StoreUnavailable`, `CommitUnknown`, `RuntimeError`, etc.), immediately record `key` in `Core._unconfirmed_evidence` (in-memory fail-closed quarantine) before re-raising!
   - **Reduction & Atomic Barrier Closure (`LP-2` / `T_persist`)**:
     - Execute `_observe(..., barrier_id=bid)` / `_event(..., barrier_id=bid)`.
     - Inside the **same** SQLite reduction transaction that commits the state update / conflict / stale classification, execute `UPDATE evidence_barrier SET state='COMMITTED' WHERE barrier_id=?` (and log `EVIDENCE_BARRIER_COMMITTED`).
     - In `Core._persist_evidence`, catch **`except BaseException:`** (not merely `(StoreUnavailable, CommitUnknown)`!): on **ANY** exception after `T_admit` before `LP-2` commit confirmation, retain `key` in `_unconfirmed_evidence` **in addition to** the durable `evidence_barrier(state='PENDING')` that survived SQLite rollback!
3. **Hardened Release Gate (`LP-3` in `AtomicState._release` & `Core.release`)**:
   - `Core.release()` continues rejecting if `key` is in `_active_evidence` OR `_unconfirmed_evidence`.
   - `AtomicState._release()` adds an authoritative SQLite check inside its `BEGIN IMMEDIATE` transaction: if `SELECT 1 FROM evidence_barrier WHERE dispatch_id=? AND state='PENDING' LIMIT 1` returns any row, raise `Denied("unreconciled admitted evidence barrier pending")`.
   - Consequently, even if `_active_evidence` is cleaned up, even if `Core` is restarted (`os._exit` after `T_admit`), and even if a second `Core` instance opens the same SQLite DB (`AGY2-P03` single-store), Release is deterministically blocked!
4. **Controlled Barrier Reconciliation / Recovery**:
   - A subsequent successful `reconcile_external` (or deterministic replay of the staged event/observation) that commits cleanly through `LP-2` may transition prior `PENDING` barriers for the reconciled observation/event to `COMMITTED` **only if** the fresh committed state either persists the conflict (`blocked=1`) or proves non-conflicting reconciled consistency; conflicting barriers keep `blocked=1` and require explicit authorized adjudication (`state='ADJUDICATED'`).

---

## 7.3 Core Control Invariants & Exception-Recovery Requirements **[CANDIDATE DESIGN]**

- **`C-INV-1` (Zero Silent Rollback Erasure)**: No post-admission exception of any Python exception class may leave `release()` permitted on stale pre-admission proof.
- **`C-INV-2` (Pre-Acquisition Liveness)**: Pre-acquisition exceptions (`C04-before-acquisition-control`) never create durable barriers or permanently taint `_unconfirmed_evidence`.
- **`C-INV-3` (Lock-DAG Preservation)**: `_evidence_lock` is never held across external `FakeStarter` calls or SQLite transactions; deadlock freedom is preserved.
- **`C-INV-4` (Historical Evidence Immutability)**: Existing `journal` and `event_receipt` rows are append-only; reconciliation and adjudication append new records without overwriting prior failure/conflict evidence.
- **`C-INV-5` (Non-Regression)**: Preserves all 88 existing Core tests (`50` original + `18` FIX02 + `8` FIX03 + `12` FIX04) plus closes `REVIEW004-F01` across all 3 entries.
