# D05 — Cross-Source Terminal Consistency Review (`FIX02-R01`, `FIX02-R02`)

- **Verification Script & Logs**: [verify_d05_d07.py](./D05-D07-regression-suite/verify_d05_d07.py) · [d05_d07.stdout.txt](./D05-D07-regression-suite/d05_d07.stdout.txt) · [d05_d07_results.json](./D05-D07-regression-suite/d05_d07_results.json)
- **Audited Code**: `atomic_state.py:405-478, 527-534, 576-590`

---

## 1. Minimum Acceptance Criteria Verification (`D05-02`, `D05-03`, `D05-04`)

Checked directly against persisted SQLite tables (`event_receipt`, `journal`, `intent`, `ownership`) and `FakeStarter.counts()` — never relying solely on returned `"CONFLICT"`:

| Criterion | `D05-R01-A` (`FAILED@3` vs Runtime `SUCCEEDED`) | `D05-R01-B` (`SUCCEEDED@3` vs Runtime `FAILED`) | `D05-R01-C` (`CANCELLED@3` vs Runtime `SUCCEEDED`) |
| --- | --- | --- | --- |
| Both `event_receipt` and `EXTERNAL_MATCHED` retained | **YES** (`ev-term-3` in `event_receipt`, `EXTERNAL_MATCHED` in `journal`) | **YES** | **YES** |
| Structured contradiction persisted in `journal` | **YES** (`CROSS_SOURCE_TERMINAL_CONFLICT`, `phase=OBSERVE`, `previous.source=EVENT`, `incoming.source=RUNTIME`) | **YES** | **YES** |
| `intent.blocked == 1` | **YES** (`1`, `execution` not overwritten to `SUCCEEDED`) | **YES** | **YES** |
| Original ownership retained (`RELEASE_PENDING`) & `dispatch_id` intact | **YES** (`RELEASE_PENDING`, `dispatch-1`) | **YES** | **YES** |
| `release()` denied & successor `claim`/`start` denied | **YES** (`Denied`) | **YES** | **YES** |
| No erroneous successor instances (`calls / launches`) | **`1 / 1`** (0 successor launches) | **`1 / 1`** | **`1 / 1`** |

---

## 2. Reverse Arrival, Controls, Sticky Conflict & Bypass Resistance

| Case | Scenario | Observed Result |
| --- | --- | --- |
| **`D05-R02-REV`** | Runtime terminal `SUCCEEDED` arrives first (`MATCHED`, `STOP_CONFIRMED`), then contradictory `Event(FAILED)` (`seq=3` and sub-case `seq=6`) | Both sub-cases return `CONFLICT`, persist `CROSS_SOURCE_TERMINAL_CONFLICT` (`phase=EVENT`), preserve `SUCCEEDED` + `STOP_CONFIRMED`, set `blocked=1`, deny `release()` (`1 / 1` calls/launches). |
| **`D05-CTL-MATCH`** | `Event(SUCCEEDED@3)` + Runtime `SUCCEEDED` + `STOP_CONFIRMED` | Same terminal: `MATCHED`, `blocked=0`, legal `release()` (`RELEASED`), successor `run-2` runs clean (`2 / 2`). |
| **`D05-CTL-LATERUN`** | `Event(SUCCEEDED@5)` + late `Event(RUNNING@3)` + Runtime `SUCCEEDED` | Late historical `RUNNING` returns `IGNORED` without blocking; `RELEASED` (`0` conflicts). |
| **`D05-CTL-STALE`** | Wrong `Attempt`, wrong `version`, wrong `instance` (`run-1` on `d2`), wrong `epoch` | All return `STALE`; zero pollution of successor `dispatch-2` (`blocked=0`). |
| **`D05-CTL-DUP`** | Duplicate conflicting Event & repeated conflicting Observation | Repeated event returns `DUPLICATE` (no overwrite); repeated `reconcile_external` keeps returning `CONFLICT`. |
| **`D05-STICKY`** | Resubmit consistent `Observation(SUCCEEDED, STOP_CONFIRMED, True)` & matching `Event(SUCCEEDED@6)` after conflict | `blocked=1` remains sticky (`reconcile_external=CONFLICT`), original conflict trace intact. |
| **`D05-STICKY` (Bypasses)** | Attempt reclaim with new `dispatch_id`, new `node`, or new `stage` after conflict | All raise `Denied`; `FakeStarter` remains `1 / 1`. |

**Conclusion (`D05`)**: Within single-process/SQLite Mock semantics (assuming grant/epoch/instance provenance as trusted inputs; concurrent same-Core failed-write paths evaluated separately in D08), **`FIX02-R01` & `FIX02-R02` close the sequential D05 cross-source defect cleanly** (**`PASS WITH NOTES`**).
