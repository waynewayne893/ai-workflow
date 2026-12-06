# D02 — Root Cause Analysis and Minimal Concurrency Fix (`CORE-REV2-F01`)

- **Defect Addressed**: `CORE-REV2-F01` (from `2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e/evidence/wf5-core/g0-003-a/agy-002/D08-same-core-concurrency/D08-same-core-concurrency.md`)
- **Modified Source**: `prototypes/g0-003-atomic-state-mock/mock.py` lines `273–285` (`Core._persist_evidence`) and lines `305–309` (`Core.release`)

---

## 1. Root Cause in Development Baseline (`a51aa63165a86c26e1b4c079e9cc9647b130c199`)

In `mock.py` prior to FIX03:

1. **`AGY2-P01` window (`_persist_evidence` lines `277–282`)**: `result = write()` executed **outside** `self._evidence_lock`, and `self._evidence_lock` was only acquired afterwards in `except (StoreUnavailable, CommitUnknown):` to insert `key = (grant, evidence)` into `self._unconfirmed_evidence`. A concurrent `Core.release()` running after `write()` failed—but before `_unconfirmed_evidence.add(key)` ran—observed `_unconfirmed_evidence` empty and committed `RELEASED` in SQLite.
2. **`AGY2-P02 Order A` window (`Core.release` lines `306–309`)**: `Core.release()` acquired `self._evidence_lock` solely to inspect `_unconfirmed_evidence`, **released `self._evidence_lock` immediately**, and then called `self.state._release(...)` unlocked. A concurrent evidence call (`reconcile_external` or `record_event`) could enter `_persist_evidence`, fail its SQLite write, register `(grant, evidence)` in `_unconfirmed_evidence`, and return `StoreUnavailable` to its caller **before** Thread 2 entered `AtomicState._release`, letting Thread 2 commit `RELEASED` against an older pre-counterevidence SQLite snapshot.

---

## 2. Minimal Fix in `mock.py`

1. In `Core._persist_evidence(self, grant, evidence, write)`: hold `with self._evidence_lock:` across the entire `try` (`write()`), `except (StoreUnavailable, CommitUnknown):` (`self._unconfirmed_evidence.add(key); raise`), `self._unconfirmed_evidence.discard(key)`, and `return result`.
   - Any non-storage exception (e.g. `Denied` from `_observe`/`_event`) still propagates straight out without touching `_unconfirmed_evidence`, while automatically releasing `self._evidence_lock` on context exit.
2. In `Core.release(self, grant, decision_ref, *, fault=None)`: keep `with self._evidence_lock:` held across **both** the `_unconfirmed_evidence` check **and** `self.state._release(grant, decision_ref, fault=fault)`.

---

## 3. Lock Ordering & Absence of Deadlock Cycles

All mutex acquisitions in `Core`, `FakeStarter`, and `AtomicState` form a strict DAG:

| Entry Point | Python Lock Order | SQLite Transaction | Notes |
| --- | --- | --- | --- |
| `Core.start` | `Core._permit_lock` (dropped) -> `FakeStarter._lock` | Leaf (`BEGIN`) | Never acquires `_evidence_lock` |
| `Core.reconcile_external` | `FakeStarter._lock` (line `268`, dropped before line `269`) -> `Core._evidence_lock` | Leaf | `self._starter.observe(grant)` finishes **before** `_persist_evidence` enters `_evidence_lock` |
| `Core.cancel` | `FakeStarter._lock` (line `289`, dropped) -> `reconcile_external` | Leaf | `FakeStarter._lock` dropped before `_persist_evidence` |
| `Core.record_event` | `Core._evidence_lock` | Leaf | Never touches `FakeStarter._lock` or `_permit_lock` |
| `Core.release` | `Core._evidence_lock` | Leaf | Never acquires `FakeStarter._lock` or `_permit_lock` (`_permits` cleared outside locks) |

Because `FakeStarter._lock` is never acquired inside `_evidence_lock`, `_permit_lock` is never nested with `_evidence_lock`, and SQLite (`AtomicState._transaction`) acquires no Python locks, **zero lock-order cycle** exists.

---

## 4. Linearization Consequence for Prior AGY-002 P01/P02 Hooks

In `AGY-002`'s unmodified audit script (`test_agy2_p01_p02.py`), the `P01` and `P02 Order A` test wrappers injected a blocking two-way handshake:
- `P01`: Thread 1 paused inside `store._observe` / `store._event` waiting for Thread 2 (`core.release`) to finish before Thread 1 raised and released.
- `P02 Order A`: Thread 2 paused inside `store._release` waiting for Thread 1 (`_persist_evidence`) to fail and register.

Under FIX03, `_persist_evidence` and `Core.release` execute strictly sequentially under `self._evidence_lock`. Therefore, any test hook that attempts to hold Thread 1 inside `_persist_evidence` while waiting on Thread 2 to complete `Core.release` (or vice versa) cannot overlap concurrently; instead, whichever thread enters `_evidence_lock` first completes SQLite commit/rollback and `_unconfirmed_evidence` bookkeeping completely before the second thread can enter `_evidence_lock`:
- If Thread 1 (`_persist_evidence`) acquires `_evidence_lock` first and fails with `StoreUnavailable`/`CommitUnknown`, Thread 1 adds `key` to `_unconfirmed_evidence` before releasing `_evidence_lock`; Thread 2 (`Core.release`) then sees `key` and raises `Denied("an evidence write needs reconciliation before release")`.
- If Thread 1 (`_persist_evidence` retry) acquires `_evidence_lock` first and commits a conflict in SQLite, SQLite durability is committed before Thread 2 enters `self.state._release`, so Thread 2 reads the committed conflict / `blocked=1` and raises `Denied`.
- If Thread 2 (`Core.release`) acquires `_evidence_lock` first with no unconfirmed evidence or persisted conflict, it commits `RELEASED` (`Order B`), and Thread 1 entering afterwards sees `RELEASED` (raising `Denied` on `reconcile_external` or returning `"STALE"` on `record_event`).

`test_fix03.py` (`F03_01`–`F03_07`) deterministically verifies both the non-overlap of `_evidence_lock` (using a non-blocking `acquire(blocking=False)` probe before signaling release) and every linearization outcome without circular waits.
