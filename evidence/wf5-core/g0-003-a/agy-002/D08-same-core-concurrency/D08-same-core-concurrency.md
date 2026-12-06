# D08 — Same-Core Concurrency Safety Review (`AGY2-P01`, `AGY2-P02`)

- **Test Script & Raw Logs**: [test_agy2_p01_p02.py](./test_agy2_p01_p02.py) · [p01_p02.stdout.txt](./p01_p02.stdout.txt) · [p01_p02_results.json](./p01_p02_results.json)
- **Audited Code**: `mock.py:264-309` (`Core.reconcile_external`, `Core._persist_evidence`, `Core.record_event`, `Core.release`)
- **Judgment**: **`REQUEST CHANGES` (`BLOCKING DEFECT`)**

---

## 1. Root Cause Analysis in `mock.py:273-309`

In FIX02 `mock.py`:
1. `_persist_evidence(self, grant, evidence, write)` (`lines 273-285`) runs `write()` **outside** `self._evidence_lock`, and only acquires `self._evidence_lock` in `except (StoreUnavailable, CommitUnknown):` (`line 280`) to insert `(grant, evidence)` into `self._unconfirmed_evidence`.
2. `Core.release(self, grant, decision_ref, *, fault=None)` (`lines 305-309`) acquires `self._evidence_lock` (`line 306`), checks `self._unconfirmed_evidence`, **releases `self._evidence_lock` at `line 308`**, and then calls `self.state._release(...)` (`line 309`) with no lock protection and no re-check of `_unconfirmed_evidence`.

This leaves **two genuine concurrent race windows** on the **same `Core` instance** without requiring any impossible execution path:

---

## 2. Deterministic Concurrency Reproduction (`threading.Event`, `timeout=10`, No Random Sleep)

| Scenario | Variant | Exact Deterministic Linearization Trace | Observed DB / Successor Outcome | Safety Classification |
| --- | --- | --- | --- | --- |
| **`AGY2-P01-active`** | Credible active `RUNNING` observation; SQLite trigger aborts `ACTIVE_AFTER_STOP_CONFLICT` | `t1_enter_state_observe` → `t1_sqlite_rollback_raised:StoreUnavailable` → *(before `mock.py:280` `_unconfirmed_evidence.add`)* → `t2_release_enter:unconfirmed=0` → **`t2_release_committed_RELEASED`** → `t1_returned:StoreUnavailable` (`unconfirmed_after=1`) | `ownership = RELEASED` → Successor `Attempt 2` claimed & launched **`run-2`** (`calls=2, launches=2`)! | **DEFECT REPRODUCED** |
| **`AGY2-P01-terminal`** | Contradictory terminal `Event(seq=6, FAILED)`; SQLite trigger aborts `CROSS_SOURCE_TERMINAL_CONFLICT` | `t1_enter_state_event` → `t1_sqlite_rollback_raised:StoreUnavailable` → `t2_release_enter:unconfirmed=0` → **`t2_release_committed_RELEASED`** → `t1_returned:StoreUnavailable` | `ownership = RELEASED` → Successor launched **`run-2`** (`calls=2, launches=2`)! | **DEFECT REPRODUCED** |
| **`AGY2-P02-OrderA-active`** | **Order A (Counterevidence received, failed & registered BEFORE `state._release` opens SQLite!)** — `RUNNING` after stop | `t2_passed_Core_release_evidence_lock_check_about_to_call_state_release` (`mock.py:308` lock already exited) → `t1_submitting_counterevidence_after_t2_checked` → **`t1_returned_StoreUnavailable_registered=1`** (`_unconfirmed_evidence` already holds `dispatch-1`!) → `t2_entering_unmodified_state_release:unconfirmed=1` → **`t2_release_succeeded_RELEASED`** | **Same `Core` ALREADY returned `StoreUnavailable` to Thread 1 and registered `unconfirmed=1`**, yet unmodified `state._release` committed `RELEASED` → Successor launched **`run-2`** (`calls=2, launches=2`)! | **BLOCKING DEFECT REPRODUCED** |
| **`AGY2-P02-OrderA-terminal`** | **Order A** with contradictory terminal `Event(seq=6, FAILED)` | `t2_passed_Core_release_evidence_lock_check...` → `t1_submitting_counterevidence...` → **`t1_returned_StoreUnavailable_registered=1`** → `t2_entering_unmodified_state_release:unconfirmed=1` → **`t2_release_succeeded_RELEASED`** | Identical erroneous **`RELEASED`** + unauthorized successor **`run-2`** (`calls=2, launches=2`)! | **BLOCKING DEFECT REPRODUCED** |
| **`AGY2-P02-OrderB-control`** | **Order B (Control)**: Legal `release()` commits FIRST, counterevidence arrives AFTER | `core.release()` commits `RELEASED` → subsequent `reconcile_external()` raises `Denied("stale, missing or inactive grant")`, subsequent `record_event()` returns `STALE`. | `RELEASED` legitimately precedes later evidence (expected post-release boundary, distinct from Order A). | **EXPECTED CONTROL** |

---

## 3. Why `AGY2-P02 Order A` Satisfies Real-Execution & Section 13 Blocking Criteria

- **Not a Synthetic Impossible Path**: Once Thread 2 passes `mock.py:308`, Thread 2 holds no Python lock and has not opened SQLite yet (`AtomicState._release` still has to acquire SQLite connection, run two `PRAGMA` statements, and acquire `BEGIN IMMEDIATE`). Any concurrent Thread 1 calling `reconcile_external()` / `record_event()` on the same `Core` executes naturally during that unlocked interval, completes its SQLite rollback, inserts into `self._unconfirmed_evidence`, and returns `StoreUnavailable` **before** Thread 2 commits `RELEASED`.
- **Matches Section 13 Blocking Criterion Verbatim**: *"同一 Core 已明确知道证据写入失败，仍因可复现竞争路径错误释放。"* (`WF5-INV-009` / bounded Mock safety promise violated).
- **Minimum Fix Recommendation (Not Implemented)**: Synchronize in-flight evidence persistence (`_persist_evidence`) and `release()` per `Core` (or per `dispatch_id` / grant lock in `Core`) so `release()` cannot bypass an in-flight failed write or release `_evidence_lock` before SQLite `_release()` commits (without holding SQLite transactions across external RPCs).
