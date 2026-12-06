# D04 — Unmodified AGY-001 28-Scenario Replay (`FIX01` vs `FIX02`)

- **Replay Wrapper**: [replay_wrapper.py](./replay_wrapper.py) (original script `3cbb52861072d02b7e0ef79e800de88ddffd949328fb0dd8a516b6ffed10fa16` verified untouched before & after)
- **Raw Logs & Comparison**: [replay-fix01.stdout.txt](./replay-fix01.stdout.txt) · [replay-fix02.stdout.txt](./replay-fix02.stdout.txt) · [before-after-28-comparison.json](./before-after-28-comparison.json)

---

## 1. Overall Side-by-Side Replay Outcome

- **FIX01 (`523cd95a`) Replay**: Exit code `0`, `stderr` 0 bytes, `28/28` scenarios completed.
- **FIX02 (`a51aa631`) Replay**: Exit code `0`, `stderr` 0 bytes, `28/28` scenarios completed.
- **Normalized Equivalence**: **`24 / 28`** scenarios produced 100% normalized-equivalent outputs across `FIX01` and `FIX02` (`D04-01..08`, `D05-01`, `D05-05..08`, `D06-A`, `D06-B`, `D06-C1`, `D07-01..08`).
- **Exact Semantic Shifts (`4 / 28`)**: Exclusively `D05-02`, `D05-03`, `D05-04`, and `D06-C2` — the exact defect & stop-evidence counterexamples identified by AGY-001.

---

## 2. Changed Scenarios (`FIX01` Before → `FIX02` After)

| Scenario | Before (`FIX01: 523cd95a`) | After (`FIX02: a51aa631`) | Root Cause / Semantic Explanation |
| --- | --- | --- | --- |
| **`D05-02`** (`FAILED@3` + Runtime `SUCCEEDED`) | `reconcile=MATCHED`, `blocked=0`, `release=OK` (`RELEASED`), `run-2` launched (`2 calls / 2 launches`) | `reconcile=CONFLICT`, `blocked=1`, `ownership=RELEASE_PENDING`, `release=Denied`, successor `claim=Denied`, `1 call / 1 launch` | `_record_run()` now cross-checks `event_receipt` via `_terminal_facts()` / `_different_terminal()` and blocks on `CROSS_SOURCE_TERMINAL_CONFLICT`. |
| **`D05-03`** (`SUCCEEDED@3` + Runtime `FAILED`) | `reconcile=MATCHED`, `blocked=0`, `release=OK`, `run-2` launched (`2/2`) | `reconcile=CONFLICT`, `blocked=1`, `ownership=RELEASE_PENDING`, `release=Denied`, successor `claim=Denied`, `1/1` | Symmetric cross-source terminal contradiction caught at `_record_run()` (`CROSS_SOURCE_TERMINAL_CONFLICT`). |
| **`D05-04`** (`CANCELLED@3` + Runtime `SUCCEEDED`) | `reconcile=MATCHED`, `release=OK`, `run-2` launched (`2/2`) | `reconcile=CONFLICT`, `release=Denied`, successor `None`, `1/1` | `CANCELLED` retained terminal vs Runtime `SUCCEEDED` now blocked cleanly. |
| **`D06-C2` Sub1** (`(RUNNING, STOP_UNKNOWN, False)` after complete stop) | `obs2=MATCHED`, `blocked=0`, `release=OK` (`RELEASED`) | `obs2=CONFLICT`, `intent.blocked=1` (`SUCCEEDED`, `STOP_CONFIRMED`, `drained=1` preserved), `release_ok=False` (`RELEASE_PENDING`) | Credible `RUNNING` observation after `STOP_CONFIRMED` & `drained=1` now persists `ACTIVE_AFTER_STOP_CONFLICT` (`atomic_state.py:454-460`). |
| **`D06-C2` Sub2** (`(SUCCEEDED, STOP_UNKNOWN, False)` after complete stop) | `obs2=MATCHED`, `blocked=0`, `release=OK` (`RELEASED`) | `obs2=MATCHED`, `intent.blocked=0` (`STOP_CONFIRMED`, `drained=1` preserved), `release_ok=False` (`RELEASE_PENDING`) | Incomplete matched observation logs `STOP_EVIDENCE_UNCERTAIN`; `_stop_history()` sets `uncertain` so `_check_release_consistency()` denies `release()` with `RELEASE_STOP_EVIDENCE_UNCERTAIN`. |

*(Note: Full 28-row machine comparison covering `D04-01..08`, `D05-01..08`, `D06-A/B/C1/C2`, `D07-01..08` is recorded in [before-after-28-comparison.json](./before-after-28-comparison.json). Original script `exit 0` confirms observed behavior match, not an automated pass claim without assertions.)*
