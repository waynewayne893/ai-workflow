# D11 — Updated `AT-01–AT-06` Evidence Matrix & `G0-004 (J01–J06)` Impact

- **Formal Shared Contract**: `0.3.0-draft / NOT FROZEN` (`7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8`) — unchanged.
- **Retained Invariants**: **`WF5-INV-001–018`** (no new formal invariants introduced; FIX02 Mock success is not extrapolated to real Runtime safety).

---

## 1. Updated `AT-01–AT-06` Evidence Coverage Matrix

| Candidate | Retained Invariants | FIX02 Evidence Updates vs AGY-001 | Remaining Boundary / Gap | Updated Status |
| --- | --- | --- | --- | --- |
| **`AT-01`** · Atomic Claim & Dispatch Intent | `INV-001, 002, 003, 016, 017` | Preserved across 68 tests + `D04-01..08` (`24/24` unchanged). | Single-host SQLite only; `D04-07` (`node`/`owner` mutation) remains `CLAIM_STALE_COLLISION`. | **PASS WITH NOTES** (Mock) |
| **`AT-02`** · One-Shot Initial Send Eligibility | `INV-003, 006, 016` | Preserved (`S01..S04, S11, N02`, `D07-01..02`). | Process-local `_Permit`; no remote provider idempotency proof. | **PASS WITH NOTES** (Mock) |
| **`AT-03`** · Non-Recovery of Consumed Eligibility | `INV-004, 005, 006` | Preserved (`D07-6`, `D07-7`: lost ack on consumption or release never restores eligibility). | No automated replay protocol yet. | **PASS WITH NOTES** (Mock) |
| **`AT-04`** · Reliable Not-Started & Stop Evidence | `INV-004, 008, 009` | **Substantially Strengthened (`D06`)**: `UNKNOWN` query retains valid stop proof (`Case A`), incomplete `STOP_UNKNOWN` suspends release until fresh confirmation (`Case B`), credible active `RUNNING` blocks persistently via `ACTIVE_AFTER_STOP_CONFLICT` (`Case C`). | `CORE-REV2-F01` (`AGY2-P01`/`P02 Order A`) allows concurrent release to bypass failed active-evidence write on same `Core`; `D06-SPLIT-EDGE` & real downstream draining unverified. | **PARTIAL** (Same-Core Race) |
| **`AT-05`** · Identity, Version, Instance & Cross-Source Consistency | `INV-009, 015` | **Sequential Defect Closed (`D05`)**: Bidirectional Event↔Runtime contradictions (`D05-02/03/04` & `D05-R02-REV`) persist `CROSS_SOURCE_TERMINAL_CONFLICT`, set `blocked=1`, retain `event_receipt`, deny `release()` & takeover. | Sequential single-writer closed; `CORE-REV2-F01` affects concurrent failed-write vs `release()` on same `Core`; lacks producer signatures. | **PASS WITH NOTES (Sequential) / PARTIAL (Same-Core Concurrent)** |
| **`AT-06`** · Linearization Boundary: Store vs External Intake | `INV-003, 004, 017` | `D07` trigger rollbacks confirm SQLite atomicity; `D07-5` distinguishes `CommitUnknown` vs rollback. | **New gap (`CORE-REV2-F01`)**: in-memory `_unconfirmed_evidence` guard drops lock before SQLite `_release()`, failing linearization on same `Core`; single-host lock does not span external RPCs. | **PARTIAL** (Same-Core Lock Gap) |

---

## 2. Coordination Mapping to `G0-004` Joint Decisions (`J01–J06`)

| Item | Joint Topic (per Section 14) | Impact of FIX02 + AGY-002 Independent Evidence |
| --- | --- | --- |
| **`J01`** | 可信候选登记 (*Trusted Candidate Registration*) | Mock still relies on caller-supplied `Checks(checkpoint_verified)` (`D02`/`D04-07`); needs joint alignment with Bridge's `CandidateRegistry` & production signing/immutability before `G0-004` freeze. |
| **`J02`** | 事件认证及矛盾裁决 (*Event Auth & Contradiction Resolution*) | FIX02 proves unified checking across `event_receipt`, `EXTERNAL_MATCHED`, and `intent` closes sequential `D05-02/03/04`, while confirming `J02` must pair contradiction rules with (a) source authentication & (b) serialization of evidence failure tracking with release (`AGY2-P01`/`P02`). |
| **`J03`** | 停止证据生命周期 (*Stop Evidence Lifecycle*) | FIX02 separates ordinary `UNKNOWN` (`Case A`), `RELEASE_STOP_EVIDENCE_UNCERTAIN` (`Case B`), and `ACTIVE_AFTER_STOP_CONFLICT` (`Case C`). `J03` must additionally govern split observations (`D06-SPLIT-EDGE`), post-release incident handling (`AGY2-P05`), and real process-tree draining. |
| **`J04`** | 准入、在途与 fencing (*Admission, In-Flight & Fencing*) | Reaffirms that in-process `_evidence_lock` + SQLite `BEGIN IMMEDIATE` fails when lock is dropped early (`AGY2-P02 Order A`) or across multiple Core writers (`AGY2-P03`). Real intake needs external fencing tokens and durable conflict tracking. |
| **`J05`** | 能力证据有效性 (*Capability Evidence Validity*) | Unchanged by Core FIX02 (tracked via Bridge `0.2.0-experimental.3` compatibility & open host gates `WF5-BR-R09`). |
| **`J06`** | 接口兼容性 (*Interface Compatibility*) | Core Mock and Bridge B2 Mock (`06eb9ce0` / `eac9b7de`) remain cleanly separated without premature merging; Shared Contract stays `0.3.0-draft / NOT FROZEN`. |
