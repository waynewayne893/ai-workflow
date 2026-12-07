# D04 · Original 67 / 102 Test Preservation & Modification Impact Review

- **Verification Script**: [verify_repro_and_preservation.py](scripts/verify_repro_and_preservation.py)
- **Machine Diff & Audit**: [D04-original-67-102-preservation.json](D04-original-67-102-preservation.json)
- **Result**: **`PASS_IN_MOCK`** (semantic preservation verified beyond mere test counts)

## 1. Test Name & Suite Preservation (`102 / 102`)

- All `102` historical test names (`42` B2 + `25` B2 FIX01 + `21` Integration + `14` Integration FIX01) from `a5f7b3d2` ran in identical order and passed (`102 / 102`, 0 skipped) in both Round 1 and Round 2 of FIX02.
- All `31` `IFIX_EVIDENCE` machine records matched the independent `a5f7b3d2` baseline verbatim across both rounds.
- All `21` original `INT-*` Integration tests are completely untouched (`dsh.integration.test.ts` and `test/dsh/inputs.json` have 0 diff in FIX02).

## 2. Semantic Verification of the 67 Original B2 + FIX01 Records

Compared against our independent baseline run on `a5f7b3d2` (which also matched `integration-agy-001/D04-original-67-preservation.json` 67/67 hashes):

- **65 / 67 cases**: **100% byte-for-byte / field-for-field semantic match** (including exact aggregate totals: `start_request_count=61`, `created_instance_count=53`, `side_effect_count=53`, `blocked_operation_count=113`, `journal_recovery_count=9`, `max_concurrent_instances=1`).
- **2 / 67 cases with documented audit-only delta**:
  1. **`B2-T11 late Attempt, version, epoch, instance and uncertain correlation stay in history`**:
     - Added one `decisions` audit entry: `{"type":"POST_RELEASE_CONTRADICTION","dispatch":"dispatch-1","detail":{"event_id":"native-event-1","source_ref":"fixture:event-ingress","evidence_refs":["fixture:event"]}}`.
     - Original control dispositions, `ownership` (`RELEASED`), successor state (`RUNNING`), `start_request_count` (`2`), `created_instance_count` (`2`), and `side_effect_count` (`2`) are **100% identical** once that audit entry is stripped.
  2. **`FIX01-B02 authenticated old Attempt conflict does not poison successor`**:
     - Added one `entries` audit item: `POST_RELEASE_CONTRADICTION` (`event_id: "native-event-1"`, `source_ref: "fixture:event-ingress"`, `evidence_refs: ["fixture:event"]`) and recorded `events[0].source_ref = "fixture:event-ingress"` (previously `null` because `FIX01` did not call `sourceReference` in the `RELEASED` branch).
     - Stripping that single audit entry and `source_ref` yields **100% equality** with the `a5f7b3d2` baseline; successor `conflict=false`, `execution=RUNNING`, and all counters (`2`/`2`/`2`) are unchanged.

## 3. Review of `IFIX-E / G / H / J / N` Changes (`test/dsh.integration-fix01.test.ts`)

| Case | Exact Change in FIX02 | Reasonableness & Semantic Impact Assessment |
| --- | --- | --- |
| **`IFIX-E`** | `t=110` effective eligibility assertion changed from `true` to `false` (raw `admission` kept `'ALLOWED'`). | **Reasonable / Intended**: Directly validates `INT-FIX01-F02` fix that expired revocations do not auto-resurrect prior `ALLOWED` without re-issuance, while keeping raw `admission === 'ALLOWED'` independent. |
| **`IFIX-G`** | Uses `x.dshAuthority` via `issuer(x.dshAuthority)`; advances `x.time.now = 101` and re-issues `ALLOWED` (`observed_at: 101`) before `REPLAY`. | **Reasonable**: Previously reused pre-revocation `ALLOWED` (`observed_at: 90`); re-issuing `observed_at: 101` explicitly tests `REPLAY` recovery via fresh authorization after revocation. |
| **`IFIX-H`** | Advances `x.time.now = 101` and re-issues `resume` `ALLOWED` (`observed_at: 101`) before `RESUME`. | **Reasonable**: Preserves all `RESUME` + `CHECKPOINT` + `START` gating checks while updating the fixture to satisfy post-revocation re-issuance. |
| **`IFIX-J`** | Uses `x.dshTransport.convert(...)` instead of standalone `new DshRequestResponses()` + `convertDshObservation(res, ctrl, reg)`. | **Reasonable**: Aligns test with pinned transport authority (`INT-FIX01-F04`); copies, session mismatches, and payload mutations still yield `binding = null`. |
| **`IFIX-N`** | `x.runtime.start` wrapper forwards 4th argument `_fault, authorize` to `start(task, mode, 'response-lost', authorize)`. | **Reasonable**: Required by `MockRuntimeAdapter.start(..., authorize)` conditional Intake signature; original `response-lost` & old-Attempt isolation assertions remain intact. |

## 4. Preserved Historical Counterexample Suites (`AGY-001` 12 & `AGY-002` 10)

- All **12** `AGY-001` counterexamples were independently executed on `7dee54ff` (`12/12` pass, reproducing `DEFECT-1..4`), and all **12** safe outcomes pass on rebuilt FIX02 ([agy001-safety.tap](D08-boundary-tests/agy001-safety.tap)).
- All **10** `AGY-002` counterexamples were independently executed on `e9bd2a40` (`10/10` pass, reproducing `INT-FIX01-F01..F04`), and all **10** safe outcomes pass on rebuilt FIX02 ([agy002-safety.tap](D08-boundary-tests/agy002-safety.tap)).
