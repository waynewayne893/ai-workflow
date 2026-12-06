# D03 — Verification & Reproduction Report (`EXECUTOR SELF-TEST`)

> **ROLE NOTICE — EXECUTOR SELF-TEST**: All tests and replays recorded below were executed by **Antigravity** acting as **Engineering Implementation** (`WF5-DEC-20261206-008`). They demonstrate deterministic reproducibility and executor self-verification of the FIX03 patch; independent regression verification (`review`) and Human acceptance (`acceptance`) remain **`pending`**.

---

## 1. Environment & Two-Round Isolated Reproduction (`76/76 PASS` per round)

- **Command**: `bash evidence/wf5-core/g0-003-a/fix03/reproduce.sh <git_repo> <FIX03.patch> <fresh_run_dir>`
- **Runtime**: Python `3.12.16`, SQLite `3.45.1` (`PYTHONDONTWRITEBYTECODE` via `-B`, zero `__pycache__` generated)
- **Patch Integrity**: `FIX03.patch` (`d4d63a3d9bc09af54853b17da3bab166e5928fe62c48c4759302a30996e63da9`) applies cleanly onto `a51aa63165a86c26e1b4c079e9cc9647b130c199` (`prototypes/g0-003-atomic-state-mock/`), and `sha256sum -c SHA256SUMS` passes `11/11`.

| Round | Exit | Tests Run | Result | Duration (s) | `diff -ruN` vs Source | `stdout` SHA-256 |
| --- | --- | --- | --- | --- | --- | --- |
| Round 1 (`repro-1`) | `0` | `76` | `OK` | `10.6763` | `0` (exact match) | `4d511d76d6eee7b11ff6e6bd66801baaae7e2feca5eafaab22a35c982e6ea79a` |
| Round 2 (`repro-2`) | `0` | `76` | `OK` | `10.3865` | `0` (exact match) | `4d511d76d6eee7b11ff6e6bd66801baaae7e2feca5eafaab22a35c982e6ea79a` |

### Parsed Suite Group Counts (Identical Across Round 1 & Round 2)

| Group | Source File | Tests | FakeStarter Calls | FakeStarter Launches | Drift vs FIX02 (`a51aa631`) |
| --- | --- | --- | --- | --- | --- |
| Original suite (`N01`/`N02` included) | `test_atomic_state.py` | `50` | `35` | `31` | `0` (exact match across all 50 cases) |
| FIX02 suite (`max_active <= 1`) | `test_fix02.py` | `18` | `20` | `20` | `0` (exact match across all 18 cases) |
| **FIX03 self-test** (`max_active <= 1`) | `test_fix03.py` | `8` | `8` | `8` | New executor self-tests (`F03_01`–`F03_08`) |
| **Total per Round** | — | **`76`** | **`63`** | **`59`** | Verified in `test-results.json` |

---

## 2. FIX03 Executor Self-Test Matrix (`test_fix03.py`) & Mutation Check

| Case ID | Scenario Verified | Outcome Logged (`calls=1, launches=1, max_active<=1`) |
| --- | --- | --- |
| `test_F03_01` | `AGY2-P01` active-after-stop `reconcile_external` trigger failure vs concurrent `release` (proves `_evidence_lock` held across SQLite write; blocks concurrent `release`) | `active_after_stop_failure_blocked_concurrent_release` |
| `test_F03_02` | `AGY2-P01` contradictory terminal `record_event` trigger failure vs concurrent `release` | `terminal_event_failure_blocked_concurrent_release` |
| `test_F03_03` | `AGY2-P02 Order A` (`reconcile_external`): Part A proves `Core.release` holds `_evidence_lock` across `state._release`; Part B proves concurrent retry holds `_evidence_lock` across SQLite commit and blocks `release` | `order_a_reconcile_release_and_retry_serialized` |
| `test_F03_04` | `AGY2-P02 Order A` (`record_event`): Part A proves `Core.release` holds `_evidence_lock` across `state._release`; Part B proves concurrent event retry holds `_evidence_lock` across SQLite commit and blocks `release` | `order_a_event_release_and_retry_serialized` |
| `test_F03_05` | `CommitUnknown` after SQLite write blocks concurrent `release` until exact retry reconciles; durable conflict still denies `release`, clean stop proof permits `release` | `commit_unknown_blocks_until_reconciled` |
| `test_F03_06` | Multi-thread `Barrier(2)` stress: 6 counterevidence races + 4 clean stop retry races against concurrent `release` | `multi_thread_barrier_invariants_preserved` |
| `test_F03_07` | Lock-order verification (`FakeStarter.observe` runs outside `_evidence_lock`), concurrent multi-op zero-deadlock check, and `Order B` control | `no_lock_cycle_and_order_b_control_clean` |
| `test_F03_08` | External boundaries preserved: `AGY2-P03` (multi-`Core` local lock isolation), `AGY2-P04` (committed conflict survives restart), `AGY2-P05` (post-`RELEASED` stale event does not pollute successor) | `external_boundaries_p03_to_p05_preserved` |

### Scratch Mutation Verification (Against Isolated Temp Copies Only)

- **FIX03 (`mock.py` fixed)**: `test_fix03` passes `8/8` (`OK`, `2.589s`).
- **`base-fix02` (`mock.py` at `a51aa631`)**: `test_fix03` deterministically fails `5/8` (`test_F03_01`–`test_F03_05` all FAIL).
- **`unindent-release` (`self.state._release` moved outside `_evidence_lock`)**: `test_fix03` deterministically fails `2/8` (`test_F03_03` and `test_F03_04` both FAIL, `2.412s`).

---

## 3. Isolated Read-Only Compatibility Replays (Unmodified Historical Probes)

All 4 read-only replays ran against an isolated copy of FIX03 `atomic_state.py` + `mock.py` via `python3 -B` with before/after SHA-256 checks verifying zero source mutations:

| Replay | Source Script SHA-256 | Exit | Verified Result | Artifact Prefix |
| --- | --- | --- | --- | --- |
| AGY-001 28-scenario script | `3cbb52861072d02b7e0ef79e800de88ddffd949328fb0dd8a516b6ffed10fa16` | `0` | `scenario_count=28`, `D05-02..04` (`calls=1, instances=1`), `D06-C2` both subcases held `RELEASE_PENDING` | `replay-agy001-28.*` |
| AGY-002 D05–D07 regression suite | `b2a40dd19fac0488f70d1f05ab256591961efb489a28fec7a51df553b81325de` | `0` | `COMPLETED 16 D05-D07 deep verification cases; target_unchanged=True` | `replay-d05-d07.*` |
| AGY-002 P03–P05 boundaries | `ac6c89fec92436cef7b9b7b495fe741c84bb8b9fac938b4ade420f06a7d71051` | `0` | `P03`, `P04`, `P05` preserved expected out-of-scope boundary behavior (`target_unchanged=True`) | `replay-p03-p05.*` |
| AGY-002 Order B control (`run_p02_order_b`) | `0d22bd466f89ed21f061b254ae724ecfa0b48776db6c44c8aff479bc9341bf61` | `0` | Legal `release()` first (`RELEASED`); post-release `reconcile_external` -> `Denied`, `record_event` -> `"STALE"` | `replay-order-b.*` |
