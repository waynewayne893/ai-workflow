# D09 · Schema Validation, Historical Findings (`M02`/`M03`/`INT-R`), and Core Joint Coordination

- **Schema & Fixture Validator Output**: [D09-schema-and-fixture-results.json](D09-schema-and-fixture-results.json)
- **Script**: [verify_schemas_and_fixtures.py](scripts/verify_schemas_and_fixtures.py) (`/opt/pipx/venvs/check-jsonschema/bin/python`, `jsonschema 4.26.0`)

---

## 1. Independent Draft 2020-12 Schema & Historical Fixture Verification (`PASS_IN_MOCK`)

- **3 `0.2.0-experimental.3` Schemas** (`Draft202012Validator.check_schema` passed, blob SHA-1 unchanged since original Integration):
  - `native-adapter-fixture.schema.json` (`sha256: 409857c235219a9386e2e423b7f62181e1855149ce47437cc238bc13a26ec06d`)
  - `native-event-envelope.schema.json` (`sha256: 4e28753d779d61c3f69361a6a85edb179fb0940815675a730ced1e94cc7bee96`)
  - `native-capability-descriptor.schema.json` (`sha256: 75b238d716a7e2eb1c41812ff5fc9806285effcb32526e3dae9022192b6bba36`)
- **Validated Counts**: `16` original M03 fixtures, `34` derived envelopes (`25` M03 + `8` M02 + `1` M02 process exit), `1` live `dshDescriptor` (`sha256: f3e2ec348a9921c6422d53a900789839529cd99c4a752cb6d42e2ba670cc30ca`), `0` `CONTROL_DECISION` observations; `3` negative schema probes rejected (`fixture_bad_version`, `envelope_additional_property`, `descriptor_missing_verify_stop`).
- **Fixture Regeneration Equivalence**: Independent `generate.ts` output (`sha256: 2be46f3fd9c2c7f7d228b8b857312b7c3640a81ef04d2373e77e7a856709b9c8`) matches `integration-fix01/D06-normalized-fixtures.json` byte-for-byte.

---

## 2. Reconciled M02 Findings (`M02-F01`–`M02-F08`) After Integration FIX02 Review

| ID | Description | AGY-003 Status on `b8dbdf25` | Evidence & Rationale |
| --- | --- | --- | --- |
| `M02-F01` | Distinguish handshake, enqueue, observation & result scopes | `RESOLVED_IN_MOCK` | Confirmed in `115/115` x2 and `AGY1-S01`. |
| `M02-F02` | Distinguish shutdown, EOF, termination, exit & 6-scope stop proof | `RESOLVED_IN_MOCK_WITH_NOTES` | `RV01-B2` stale-stop race closed by conditional commit (`T03`, `AGY2-S08`); `J03` formal policy non-frozen. |
| `M02-F03` | Conflicting terminals & low-seq contradiction precedence | **`PARTIAL / OPEN`** | `RV01-A1/A2/B1` closed (`T03`), **but** **`INT-FIX02-F03`** (`T01`) permits trusted `RUNNING` while unstarted to release as `NOT_STARTED_CONFIRMED`. |
| `M02-F04` | Convert M02 examples + exit into `experimental.3` envelopes | `RESOLVED_IN_MOCK` | `8 + 1` M02 envelopes pass Draft 2020-12 ([D09 JSON](D09-schema-and-fixture-results.json)). |
| `M02-F05` | Separation of Supervisor / Bridge / Core responsibilities | **`PARTIAL / OPEN`** | Single-`Controls` pinning added, **but** **`INT-FIX02-F01`** (`T04` witness bypass) & **`INT-FIX02-F02`** (`T06` new-`Controls` reopen bypass) breach isolation. |
| `M02-F06` | Upstream `9c2670d3...` protocol coverage & gaps | `RESOLVED_STATICALLY` | Upstream reference & 12 files unchanged ([D02](D02-integrity-and-patch-verification.md)). |
| `M02-F07` | M02 D08 encoding & D11 BOM preservation | `RESOLVED_STATICALLY` | Historical M02 artifacts untouched ([D02](D02-integrity-and-patch-verification.md)). |
| `M02-F08` | `delivered` archival semantics & DB-02 completeness | `RESOLVED_STATICALLY` | DB-02 receipt updated for `AGY-003` with independent `review = "failed"`. |

---

## 3. Reconciled M03 Findings (`M03-F01`–`M03-F06`, Preserving `INT-R03`)

| ID | Reconciled Original Meaning (`INT-R03`) | AGY-003 Status on `b8dbdf25` | Evidence & Remaining Gaps |
| --- | --- | --- | --- |
| `M03-F01` | Deterministic conversion of natural-language M03 observations | `RESOLVED_IN_MOCK` | `FX06` verified; `25` M03 envelopes pass Draft 2020-12 & match `2be46f3f...`. |
| `M03-F02` | Structured multi-party binding conflict & independent origin auth | **`PARTIAL`** | 1-to-N same-session request reuse blocked (`AGY2-S06`), **but** `binding` schema remains single-party, **`INT-FIX02-F02`** bypasses registries on reopen, `F07b` allows missing `request_id` mismatch, and production auth is absent. |
| `M03-F03` | Full 6 stop scopes in M03 inputs/evidence | `RESOLVED_IN_MOCK_WITH_NOTES` | All 6 scopes + ABA revert closed in Mock (`T03`, `AGY2-S07/08`); **`INT-FIX02-F01`** bypasses Core witness check; `J03` non-frozen. |
| `M03-F04` | Convert logical test refs into executable assertions | **`PARTIAL`** | FIX02 adds `I2-A–M` (`13` tests -> `115` total), yet misses **`INT-FIX02-F01`–`F06`** caught in `T01`–`T08`. |
| `M03-F05` | M03 D11 BOM normalization | `RESOLVED_STATICALLY` | Historical M03 artifacts untouched ([D02](D02-integrity-and-patch-verification.md)). |
| `M03-F06` | Missing historical message/tool/cost counts | **`PARTIAL / UNKNOWN`** | Preserved strictly as `UNKNOWN`; never fabricated. |

---

## 4. Legacy Items (`INT-R01`–`INT-R04`)

| ID | Item | AGY-003 Status | Detail |
| --- | --- | --- | --- |
| `INT-R01` | Original `M01-D03` artifact | **`PARTIAL / UNVERIFIED`** | Unavailable; preserved without fabrication. |
| `INT-R02` | Independent `WF5-JOINT-G0-018` text | **`PARTIAL / UNVERIFIED`** | Referenced indirectly only; preserved as `PARTIAL`. |
| `INT-R03` | M03 `F01–F04` numbering reconciliation | **`RECONCILED`** | Reconciled original meanings retained in §3. |
| `INT-R04` | Full TypeScript `tsc` static type check | **`UNVERIFIED`** | `tsc` absent; static inspection revealed **`INT-FIX02-F06`** (`TS2554` on `this.entry(..., at)` at `src/bridge.ts:536,551,573`). |

---

## 5. Core Coordination & `G0-004-P2` Review of FIX02 `D03` (`WF5-JOINT-G0-021/022/024/025`)

- **Fixed Coordination Inputs (NOT asserted as current remote HEAD)**:
  - Track A Core `FIX03`: `5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842`
  - Track A Core `REVIEW-003`: `6f96981429eccca6649f08ba0abd6b36a9530f78` (`CORE-REV3-F01` / `R03-T06` open)
  - Track A is **not** modified, validated, or accepted here. Both tracks may adopt independent implementations; Core retains global **Claim** and **Release** authority.
  - Candidate IDs `J01–J06`, `AT-01–AT-06`, `JT01–JT20` retain candidate status with **zero** new joint test IDs added. (Note: FIX02 `D10-joint-coordination.md` and `collect-results.py` wrote `J01–J05`, omitting `J06` — recorded under `INT-FIX02-F07`.)
- **Independent Applicability Assessment of FIX02 `D03` for `G0-004-P2`**:
  1. **Control Decision Linearization**: `StateFile` per-path monotonic revision + `beforeCommit` + synchronous `renameSync` provides a clear single-isolate linearization prototype for `RV05`, **but** cross-file boundaries (`Journal` vs `Runtime` vs `Core`), symlink aliases (`F07c`), and cross-Bridge / Core witness verification (`INT-FIX02-F01`) demonstrate that conditional single-file commits alone do not establish multi-component linearization. Cross-process / distributed fencing remains unverified (`UNVERIFIED`).
  2. **Evidence Lifecycle**: Pending-evidence preservation, generation provenance (`submission`), and started post-release audit (`RV08`) are solid candidate patterns for `G0-004-P2`, **subject to fixing** `INT-FIX02-F03` (`RUNNING` while unstarted) and `INT-FIX02-F05` (post-release audit on `NOT_STARTED_CONFIRMED`).
  3. **Authority Lifecycle**: Separating raw 4D capability state from `effectiveDshExecutionEligibility` and persisting scoped revocations is sound in principle, **but** `INT-FIX02-F02` (reopen with new `Controls`), `INT-FIX02-F04` (`issue()` vs active-window observation), and active-window supersession (`RV07-C`) must be resolved in `G0-004-P2` before freezing `J05`.
  4. **Runtime Intake Boundary**: All 7 `RV09` timings cleanly model distinct commit points (pre-check, durable Intent, one-shot permit consumption, and irreversible Runtime ledger acceptance) without claiming atomic cross-file rollback; callers must disambiguate `RUNTIME_RESULT_UNKNOWN` via durable Journal state (`replay_used`).
- **Shared Contract & Historical Gates**: `docs/v5/shared-contract.md` remains `0.3.0-draft / NOT FROZEN` (`blob: 7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8`). All historical gates (`P1-DSH-APPROVAL`, `WF5-BR-R09`, `DSH Engineering Write / E05-D`, `E04-C`, `CAP-C04`, `G0-003-B`, `B3 Real Runtime`) remain unchanged.
