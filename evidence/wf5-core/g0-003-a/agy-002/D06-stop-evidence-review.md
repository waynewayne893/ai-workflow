# D06 — Stop Evidence & Credible Active Counterevidence Review (`FIX02-R04`)

- **Verification Evidence**: [d05_d07_results.json](./D05-D07-regression-suite/d05_d07_results.json) (`D06-A`, `D06-B`, `D06-C`, `D06-SPLIT-EDGE`) · [before-after-28-comparison.json](./D04-original-28-scenario-replay/before-after-28-comparison.json) (`D06-C2`)
- **Audited Code**: `atomic_state.py:454-495, 527-548`
- **Protocol Constraint**: Analysis remains strictly bounded to FIX02 Mock behavior; **does NOT freeze formal `J03` stop-evidence lifecycle**.

---

## 1. Case A / B / C Verification Summary

| Category | Measured Behavior | Facts vs Uncertainty vs Blocking | Verdict |
| --- | --- | --- | --- |
| **A · Ordinary Query Unavailability** (`D06-A`) | After valid `(SUCCEEDED, STOP_CONFIRMED, drained=1)`, replacement `FakeStarter` returns `UNKNOWN` (counts `(0, 0)`). | Valid prior stopping fact retained; ordinary `UNKNOWN` query unavailability does **not** revoke valid proof; `release()` succeeds (`RELEASED`). | **PASS** |
| **B · Incomplete Same-Terminal Evidence** (`D06-B`) | Same-terminal observation with `(STOP_UNKNOWN, closed_and_drained=False)` arrives after complete stop proof. | Prior `STOP_CONFIRMED` & `drained=1` preserved (`intent.blocked=0`); `STOP_EVIDENCE_UNCERTAIN` logged; `release()` suspended (`RELEASE_STOP_EVIDENCE_UNCERTAIN` -> `Denied`); subsequent `UNKNOWN` does **not** clear uncertainty; fresh complete bound observation (`SUCCEEDED, STOP_CONFIRMED, True`) restores legal `release()` (`RELEASED`). | **PASS** |
| **C · Credible Current Activity (`RUNNING`)** (`D06-C`) | Bound active-epoch `Observation(execution="RUNNING", stop=None, drained=False)` arrives after complete stop proof. | Persists `ACTIVE_AFTER_STOP_CONFLICT` with `previous_execution`/`previous_stop`/`previous_drained`/`incoming`; sets **`blocked=1`**; preserves historical `SUCCEEDED`, `STOP_CONFIRMED`, `drained=1`; rejects `release()` and successor `claim`/`start`; subsequent consistent complete observation still returns `CONFLICT` and stays blocked. Distinct from ordinary late historical `Event(seq=3, RUNNING)` (`D05-CTL-LATERUN`: `IGNORED`, `blocked=0`). | **PASS** |

---

## 2. Independent Edge Characterization (`D06-SPLIT-EDGE`)

- **Scenario**: Initial observation arrives with `(execution="SUCCEEDED", stop="STOP_CONFIRMED", closed_and_drained=False)`, followed by a second bound observation `(execution="RUNNING", stop=None, closed_and_drained=True)`.
- **Observed Outcome**: `_record_run()` sets `drained=1` (`max(0, 1)`) without firing `ACTIVE_AFTER_STOP_CONFLICT` (because line 454 requires `row["stop"] == "STOP_CONFIRMED" and row["drained"]` BEFORE `obs`), and `_stop_history()` (`atomic_state.py:488-495`) only flags `obs.execution == "RUNNING"` when `seen_stop and seen_drain` was ALREADY true before that observation. Thus `_release()` returns `RELEASED` (`blocked=0`).
- **Assessment (`CHARACTERIZED LIMITATION`)**: Under `FakeStarter`, `drain` (`closed_and_drained`) only flips true after `fence`, while `finish` sets stop permanently and cannot subsequently emit `RUNNING`, so this split arrival cannot arise from unmodified `FakeStarter` unless `Starter.observe` delivers split `STOP_CONFIRMED`/`drained` facts alongside late `RUNNING`. Documented for G0-004 `J03` evidence ordering rules.
