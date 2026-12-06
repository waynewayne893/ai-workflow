# D07 — Transactional Release & SQLite Persistence Review

- **Verification Evidence**: [d05_d07_results.json](./D05-D07-regression-suite/d05_d07_results.json) (`D07-1`, `D07-2..5,7,8`, `D07-6`)
- **Audited Functions**: `atomic_state.py`: `_observe()`, `_terminal_facts()`, `_record_terminal_conflict()`, `_record_run()`, `_stop_history()`, `_check_release_consistency()`, `_release()`, `_record_event()`

---

## 1. Section 10 Verification Matrix (8 / 8 Tested via Real SQLite & Subprocess)

| # | Check Item | Test Mechanism | Observed Outcome | Status |
| --- | --- | --- | --- | --- |
| 1 | Release transaction re-reads committed contradictory facts | `D07-1` (*Explicitly tagged `FAULT_INJECTED / LEGACY_STATE_SIMULATION`*: direct SQLite insert of unprojected `event_receipt` `FAILED@3` or `EXTERNAL_MATCHED` `RUNNING` before `core.release()`) | `_check_release_consistency()` queries `_terminal_facts()` & `_stop_history()` inside `BEGIN IMMEDIATE`, writes conflict journal + `blocked=1`, refuses `release()`. | **PASS** |
| 2 | Persist `blocked=1` + journal BEFORE raising `Denied` | `D07-1` / `D07-2` (`_release` calls `self._transaction` context exit before raising `Denied(denied)` at line 525) | Independent RO SQLite connection observes `blocked=1` and conflict journal immediately after `Denied` catch. | **PASS** |
| 3 | Conflict journal insert failure does not erroneously release | `D07-3`: SQLite `BEFORE INSERT ON journal WHEN NEW.kind='CROSS_SOURCE_TERMINAL_CONFLICT' BEGIN SELECT RAISE(ABORT, ...)` | Raises `StoreUnavailable`, rolls back transaction (`ownership` stays `RELEASE_PENDING`, `blocked=0`, 0 `RELEASED`); after `DROP TRIGGER`, retry `release()` persists conflict + `blocked=1` and raises `Denied`. | **PASS** |
| 4 | `RELEASED` journal insert failure does not change ownership | `D07-4`: SQLite `BEFORE INSERT ON journal WHEN NEW.kind='RELEASED' BEGIN SELECT RAISE(ABORT, ...)` | Raises `StoreUnavailable`; `ownership` rolls back cleanly to `RELEASE_PENDING` (not `RELEASED`). | **PASS** |
| 5 | `CommitUnknown` vs genuine non-commit distinguished | `D07-5`: `fault="after_commit"` vs trigger rollback `StoreUnavailable` | Independent RO readback shows `RELEASED` after `CommitUnknown` vs `RELEASE_PENDING` after `StoreUnavailable`. | **PASS** |
| 6 | Persisted conflict survives process restart | `D07-6`: `subprocess.run` spawns fresh Python process reading same SQLite file | New `AtomicState` / `Core` sees `blocked=1`, rejects `release()`, keeps `RELEASE_PENDING`. | **PASS** |
| 7 | Lost release ack (`CommitUnknown`) does not restore send eligibility | `D07-7`: Attempt `core.start(permit)` and `core.consume(grant)` after `CommitUnknown` on `release` | Both raise `Denied`; `FakeStarter` counts remain `(1, 1)`. | **PASS** |
| 8 | Legal release still completes cleanly | `D05-CTL-MATCH`, `D06-A`, `D06-B`, `D09-P02-OrderB` | `ownership` transitions to `RELEASED` and successor `Attempt 2` launches `run-2` (`2 / 2`). | **PASS** |

> **Scope Caveat**: All 8 checks hold within SQLite committed write transactions (`D07`). Interaction between **uncommitted / failed in-memory counterevidence on the same `Core` instance** and `release()` (`mock.py:273-309`) fails concurrently as documented in [D08](./D08-same-core-concurrency/D08-same-core-concurrency.md).
