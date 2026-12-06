# D08 — Independent Boundary, Atomicity & Concurrency Report (`WF5-BR-B2-INTEGRATION-AGY-002`)

> **Dimension Verdict: `FAIL` (Blocking defects `INT-FIX01-F01`..`F04` reproduced cleanly by deterministic boundary probes)**  
> **Run Metadata**: [`independent.meta.json`](independent.meta.json) · **TAP**: [`independent.tap`](independent.tap) · **Results JSON**: [`independent-results.json`](independent-results.json)

---

## 1. Execution Summary

- **Command**: `bash evidence/wf5-bridge/b2-001/integration-agy-002/D08-boundary-tests/run_independent_tests.sh ../repo-ro`
- **Window**: `2026-12-06T16:18:15Z` – `2026-12-06T16:18:26Z` (`exit_code: 0`, `duration_ms: 10646.986787`, `stderr: 0 bytes`)
- **Node**: `v22.23.5`
- **Tests**: **`10 / 10` executed assertions PASS** (`fail: 0`, `skipped: 0`)
- **Candidate Integrity**: `candidate_files_unchanged: true`, `candidate_file_count: 31`

| Suite | Focus | Probe Outcome | Review Finding Raised |
| --- | --- | --- | --- |
| `R01` | `DEFECT-1` 6 terminal pairs × 5 routes (`30`) + `3` legal controls | `PASS` | Closed in sync mock |
| `R02` | `DEFECT-2` `response-lost` `12` pairs + `6` isolation dispositions | `PASS` | Closed on known `instance-1` |
| `R03` | `PENDING_INSTANCE_ASSOCIATION` vs `NOT_STARTED_CONFIRMED` / `replay` / `in-flight` `CONFLICT` | `PASS` (reproduces defect) | **`INT-FIX01-F01`** |
| `R04` | Expired pre-issued `BLOCKED` capability revocation auto-restoration (`WF5-JOINT-G0-021/022`) | `PASS` (reproduces defect) | **`INT-FIX01-F02`** |
| `R05` | DSH capability sources, roles, 4-dimension preservation, START/RESUME/REPLAY gating | `PASS` | Local registry != prod auth |
| `R06` | `DEFECT-4` sessionless frames, `shutdown` empty payload, `DshRequestResponses` + 1-to-N probe | `PASS` | Notes `M03-F02` & 1-to-N reuse |
| `R07` | `FIX-R05` `6` stop scopes × `2` (`12`) + `epoch` mismatch + clean control | `PASS` | Keeps `J03` policies non-frozen |
| **`R08`** | **`RV01` Concurrency & Stale Snapshot Interleavings (`A1`, `A2`, `B1`, `B2`)** | `PASS` (reproduces **P0** defects) | **`INT-FIX01-F03`** |
| `R09` | `RV03` Pre-intake mutations (`START`, `RESUME`, `REPLAY`) + `RV03-D` post-submit gap | `PASS` | Premature `replay_used` burn + post-submit gap |
| `R10` | `RV04` Caller-constructed registries & `dshDescriptor` mutability | `PASS` (reproduces defect) | **`INT-FIX01-F04`** |

---

## 2. Deep Dive: `R08` (`INT-FIX01-F03`) — Stale Snapshot Release & `journal.write(journal)` Clobber (**P0**)

1. **`RV01_A1` (`Bridge.releaseEvidence` Stale In-Memory Journal vs `verify_stop` Callback)**:
   - `Bridge.releaseEvidence` (`src/bridge.ts:349-385`) reads `journal` at line `351`, then invokes external `runtime.verify_stop()`.
   - Consuming a trusted contradictory `FAILED` event (`native_sequence: 9`) during `verify_stop` writes the conflict to disk (`bridge_journal_conflict_flag_on_disk: true`), yet `releaseEvidence` returns non-null release evidence from its stale local `journal` object and `core.decideRelease` commits **`RELEASED`** (`released_despite_conflict_in_journal: true`).
2. **`RV01_A2` (`journal.write(journal)` at `src/bridge.ts:371` Destroys Concurrent Journal Events)**:
   - Triggered `associatePending` (`associated === true`) via `runtime.reconcile()` inside `releaseEvidence` after `read()` (`351`), while injecting a trusted late `FAILED` event (`rv01-a2-late-fail`) into `consume()`.
   - Because `releaseEvidence` executes `this.journal.write(journal)` (`371`) with its pre-callback in-memory snapshot, it **clobbers `journal.json` on disk**:
     - `injected_fail_event_survived_on_disk`: **`false`**
     - `bridge_journal_conflict_on_disk`: **`false`**
     - `released_after_clobber`: **`true`**
     - **`successor_status`: `"RUNNING"`**, **`successor_launched`: `true`** (`checkpoint` resume succeeded while erasure left no durable trace of the `FAILED` event!).
3. **`RV01_B1` (`SyntheticCore.decideRelease` `src/core.ts:59-94` Stale Evidence Window)**:
   - `core.decideRelease()` obtains `evidence = getEvidence()` (`Bridge.releaseEvidence()`), then calls `runtime.reconcile()` (`reconcile_calls: 2`). Injecting a contradictory `FAILED` event during that `runtime.reconcile()` sets `bridge_conflict_flag: true`, yet `core.decideRelease` still commits **`RELEASED`** (`core_released_despite_conflict_event: true`).
4. **`RV01_B2` (Post-`verify_stop` Active Scope Flip Inside `decideRelease`)**:
   - Flipping ledger `background_jobs` to `'ACTIVE'` (`ledger_background_jobs_state: "ACTIVE"`) right after `decideRelease()` checks `runtime.verify_stop()` still commits **`RELEASED`** (`released_while_ledger_background_jobs_active: true`).

---

## 3. Deep Dive: `R09` (`RV03`) — Pre-Intake Revocations, `replay_used` Burn & Post-Submit Window

- **`RV03-A` (`START` mid-commit)**: Mutating `dshCapabilities` to `BLOCKED` inside `INTENT_DURABLE` (`journal.write`) is caught by `BEFORE_RUNTIME_SUBMIT`, returning `"DSH_EXECUTION_INELIGIBLE"` (`start_request_count: 0`).
- **`RV03-B` (`RESUME` in checkpoint `reader()`)**: Mutating `resume` decision to `BLOCKED` inside checkpoint reader returns `"DSH_EXECUTION_INELIGIBLE"` (`start_request_count: 1`).
- **`RV03-C` (`REPLAY` in `runtime.reconcile()`)**: Caught by `BEFORE_REPLAY_SUBMIT` -> `"DSH_EXECUTION_INELIGIBLE"`, **however** `replay_used` was already persisted as `true` (`replay_used_prematurely_burned: true`), causing subsequent retry after capabilities restore to reject permanently with `"REPLAY_BINDING_OR_STATE"`.
- **`RV03-D` (Post-`BEFORE_RUNTIME_SUBMIT` synchronous gap)**: Revoking capability right as `runtime.start()` begins still yields `rv03_d_post_submit_gap_status: "RUNNING"` (`rv03_d_post_submit_start_requests: 1`).
