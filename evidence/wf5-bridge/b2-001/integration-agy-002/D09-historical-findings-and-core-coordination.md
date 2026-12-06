# D09 — Historical Findings Reconciliation & Core Coordination (`WF5-BR-B2-INTEGRATION-AGY-002`)

> **Dimension Verdict: `PARTIAL / BLOCKED FOR FREEZE`**

---

## 1. Reconciled M02 Findings (`M02-F01`–`M02-F08`) After Integration FIX01 Review

| ID | Description | AGY-002 Status on `e9bd2a40...` | Evidence & Rationale |
| --- | --- | --- | --- |
| `M02-F01` | Distinguish handshake, enqueue, observation & result scopes | `RESOLVED_IN_MOCK` | Preserved in 102-test repro (`102/102`); `R06` confirms runtime-scoped frames keep `semantics='UNKNOWN'`. |
| `M02-F02` | Distinguish shutdown, EOF, termination, exit & 6-scope stop proof | `PARTIAL_IN_MOCK` | `FIX-R05` & `R07` confirm 6 scopes + epoch synchronously; **`INT-FIX01-F03`** (`R08` `RV01-B2`) still permits stale-stop `RELEASED` under callback race; `J03` non-frozen. |
| `M02-F03` | Conflicting terminals & low-seq contradiction precedence | **`PARTIAL / OPEN`** | `R01`/`R02` closed known-instance `DEFECT-1` & `response-lost` `DEFECT-2`; reopened by **`INT-FIX01-F01`** (`R03`) & **`INT-FIX01-F03`** (`R08` `journal.write` clobber + stale snapshot). |
| `M02-F04` | Convert M02 examples + exit into `experimental.3` envelopes | `RESOLVED_IN_MOCK` | Draft 2020-12 checks `8 + 1` M02 envelopes cleanly (`D07`). |
| `M02-F05` | Separation of Supervisor / Bridge / Core responsibilities | `PARTIAL_IN_MOCK` | Role split works synchronously, but `RV01-A1/A2/B1/B2` (`R08`) & `RV04` (`R10`) breach mock isolation under interleaving / caller registries. |
| `M02-F06` | Upstream `9c2670d3...` protocol coverage & gaps | `RESOLVED_STATICALLY` | Upstream wire surface and 12 files unchanged (`D02`). |
| `M02-F07` | M02 D08 encoding & D11 BOM preservation | `RESOLVED_STATICALLY` | Historical M02 artifacts untouched (`D02`). |
| `M02-F08` | `delivered` archival semantics & DB-02 completeness | `RESOLVED_STATICALLY` | DB-02 receipt updated for `AGY-002` with independent `review = "failed"`. |

---

## 2. Reconciled M03 Findings (`M03-F01`–`M03-F06`, Preserving `INT-R03` Meanings)

Preserving the independent `INT-R03` reconciliation from [integration-agy-001/D08](../integration-agy-001/D08-m01-m02-m03-remediation-matrix.md):

| ID | Reconciled Original Meaning | AGY-002 Status on `e9bd2a40...` | Evidence & Remaining Gaps |
| --- | --- | --- | --- |
| `M03-F01` | Deterministic conversion of natural-language M03 observations | `RESOLVED_IN_MOCK` | `FX06` obs-2 mismatch fixed (`D07`); `25` M03 envelopes pass Draft 2020-12 and match `2be46f3f...`. |
| `M03-F02` | Structured multi-party binding conflict & independent origin auth | **`PARTIAL`** | **`DEFECT-4`** sessionless pairing fixed in mock (`R06`), **but** `binding` schema still holds a single party, `DshCapabilitySources` / `DshRequestResponses` remain in-process WeakMap mocks (`R05`, `R10` **`INT-FIX01-F04`**), 1-to-N same-session request reuse allowed (`R06`), and production transport auth is absent. |
| `M03-F03` | Full 6 stop scopes in M03 inputs/evidence | `RESOLVED_IN_MOCK_WITH_NOTES` | `FX06` fixed; all `6` scopes verified in `D07` & `R07`; async `RV01-B2` stale-stop race (`INT-FIX01-F03`) & `J03` policy remain open. |
| `M03-F04` | Convert logical test refs into executable assertions | `PARTIAL` | Added `IFIX-A–N` (`14` tests -> `102` total), yet missed **`INT-FIX01-F01`–`F04`** caught by `R03`, `R04`, `R08`, `R10`. |
| `M03-F05` | M03 D11 BOM normalization | `RESOLVED_STATICALLY` | Historical M03 artifacts untouched (`D02`). |
| `M03-F06` | Missing historical message/tool/cost counts | **`PARTIAL / UNKNOWN`** | Remains `UNKNOWN`; never fabricated. |

---

## 3. Special Legacy Items (`INT-R01`–`INT-R04`)

| ID | Item | AGY-002 Status | Detail |
| --- | --- | --- | --- |
| `INT-R01` | Original `M01-D03` artifact | **`PARTIAL / UNVERIFIED`** | Original `M01-D03` file unavailable; preserved without fabrication. |
| `INT-R02` | Independent `WF5-JOINT-G0-018` text | **`PARTIAL / UNVERIFIED`** | Only referenced indirectly via derived docs; preserved as `PARTIAL`. |
| `INT-R03` | M03 F01–F04 numbering reconciliation | **`RECONCILED`** | Original reconciled meanings retained in §2 above and FIX01 `D10`. |
| `INT-R04` | Full TypeScript `tsc` static type check | **`UNVERIFIED`** | `tsc` unavailable and not installed; tests execute via Node `v22.23.5` type stripping. |

---

## 4. Core Coordination & Unchanged Historical Gates (Track A Fixed G0-021 Inputs Only)

- **Core Reference Boundary**: Fixed Core candidates referenced in `WF5-BR-B2-INTEGRATION-AGY-HAR-002` — Track A Core FIX02 (`a51aa63165a86c26e1b4c079e9cc9647b130c199`) and Core `AGY-002` independent review (`2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e`, requiring `CORE-REV2-F01` remediation) — are recorded strictly as **fixed G0-021 coordination inputs**. This Bridge review neither asserts current remote Track A HEAD state nor accepts Track A.
- **Unfrozen Boundaries**: `docs/v5/shared-contract.md` (`0.3.0-draft / NOT FROZEN`, blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8`), `0.2.0-experimental.3` schemas, `WF5-INV-001`–`018`, `J01–J06`, `F01–F04`, `AT-01–AT-06`, `JT01–JT20`, irreversible stop / revocation semantics remain **non-frozen**. Core retains global Claim & Release authority.

| Historical Gate | Current Status |
| --- | --- |
| `P1-DSH-APPROVAL` | `OPEN` |
| `WF5-BR-R09` | `OPEN` |
| `WF5-G0-001-R3-DEVIATION-001` | `OPEN` |
| `DSH Engineering Write / E05-D` | `BLOCKED` |
| `E04-C` | `DEFERRED` |
| `CAP-C04` | `DEFERRED / NON-BLOCKING` |
| `G0-003-B` | `NOT AUTHORIZED` |
| `Shared Contract` | `0.3.0-draft / NOT FROZEN` |
| `B3 Real Runtime / Production Deployment` | `BLOCKED` |
