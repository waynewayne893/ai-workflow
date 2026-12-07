# D10 · INDEPENDENT-REVIEW-HANDOFF *(Scope for Codex Independent Design Review)*

- **Task ID**: `WF5-G0-004-P2-DESIGN-001` | **Reference**: `WF5-JOINT-G0-027`
- **Design Verdict**: **`READY FOR INDEPENDENT DESIGN REVIEW`** *(with explicit `PARTIAL` external-text traceability disclosure on `WF5-JOINT-G0-027` / `WF5-JOINT-G0-018` / `AT-01–AT-06` / `JT01–JT20`)*

---

## 10.1 Key Design Assumptions for Codex to Challenge

1. **Barrier-Write Atomicity Assumption**: `LP-1` (`T_admit`) commits a minimal zero-callback barrier before `LP-2` (`T_persist`) reduction begins, and `LP-2` closes the barrier inside the same transaction as the state reduction. Challenge: *Are there any code paths in `reconcile_external`, `cancel`, `record_event`, or Bridge `ingestEvent` where side-effecting logic runs between external return and `T_admit`?*
2. **Pre-Acquisition Classification Assumption**: Exceptions raised before external `observe()` / `cancel()` returns are assumed to imply zero external evidence entered the control domain (`C04-before-acquisition-control`). Challenge: *What if `starter.cancel()` mutated external state and threw an ambiguous exception (`CancelUnknown`)? Confirm `cancel()` treats post-invocation ambiguity as post-admission quarantine, never pre-acquisition safe-abort.*
3. **Domain Anchor Persistence Assumption**: Persisting `domain_anchor` (`realpathSync`, `domain_id`, `revocation_store_realpath`, `authority_generation`) in `journal.json` prevents detached `Controls` bypass on reopen (`INT-FIX02-F02`). Challenge: *How should legitimate authorized authority rotation (e.g., key/registry migration) be distinguished from unauthorized `Controls` detachment?*
4. **Opaque Witness Re-Verification Assumption**: Removing `current()`/`stillAuthorized()` callbacks and verifying sealed witnesses directly at Core's `T_decide` closes `INT-FIX02-F01`. Challenge: *Does Core's direct revision check introduce unintended cross-task contention (false witness invalidation on unrelated tasks sharing a single `journal.json`, per FIX02 `D03`)?*
5. **Non-Terminal `RUNNING` Pending-Binding Assumption**: Treating trusted `RUNNING` while `!row.instance` as `PENDING_INSTANCE_ASSOCIATION` closes `INT-FIX02-F03`. Challenge: *Can a legitimately dead/dropped pre-runtime attempt ever become permanently livelocked if an old-generation `RUNNING` event lacks independent `submission_generation` metadata?*

---

## 10.2 Adversarial Counterexamples Codex Should Evaluate Against the Design

1. **Core `REVIEW004-F01` Fault Matrix**: Inject `RuntimeError` / `ValueError` / `BaseException` (a) before `observe()` (`C04-before-acquisition-control` → must stay releasable), (b) during `T_admit` barrier write (double-fault → must quarantine in memory & deny release), (c) inside `_observe()` / `_event()` after `_block()` before `db.commit()` across all 3 entries (`reconcile_external`, `cancel`, `record_event` → durable `PENDING` barrier must survive rollback and deny release even on a newly opened second `Core` instance!).
2. **Bridge `INT-FIX02-F01` Witness Forgery Matrix**: Pass plain object, `{...witness}` shallow clone, deep JSON clone, mutated field, stale-revision witness, and witness minted by a second registered `Bridge` on a different Journal into `SyntheticCore.decideRelease()` → all 6 MUST be rejected.
3. **Bridge `INT-FIX02-F02` & `F07c` Reopen/Symlink Matrix**: Persist `BLOCKED` revocation, then reopen the same `journal.json` (both directly and via symlink alias!) with (a) cloned `Controls`, (b) fresh `DshCapabilitySources`, (c) rogue `EventSources` → all MUST fail closed and never execute `RUNNING`.
4. **Bridge `INT-FIX02-F03` Unstarted-`RUNNING` Matrix**: Drop submission before runtime (`!row.instance`), inject authentic `RUNNING` (`MATCHED`), attempt `sealUnstarted` + `NOT_STARTED_CONFIRMED` release + checkpointless successor → MUST remain blocked; contrast with independent old-generation provenance → MUST NOT false-block valid task.
5. **Bridge `INT-FIX02-F04/05/06` Revocation & Post-Release Audit Matrix**: Verify unobserved active revocation window, post-hoc expired authentic vs unauthenticated revocation, active-window re-issuance (`rv07c` policy decision), `POST_RELEASE_CONTRADICTION` after `NOT_STARTED_CONFIRMED` release, and exact `at` timestamp preservation.

---

## 10.3 Explicitly Unverified Security Properties *(NOT Claimed Proved)*

- Zero code, zero tests, and zero fault-injection harnesses were executed for Option B in this round; all Option B safety properties (`C-INV-1`–`C-INV-5`, `EL-INV-1`–`EL-INV-7`) remain **`UNVERIFIED CANDIDATE DESIGN`** until independently authorized, implemented, and adversarially tested.
- Full TypeScript `tsc --strict` type safety (`INT-R04`), distributed multi-host fencing (`AGY2-P03`), pre-`T_admit` crash immunity (`AGY2-P04`), Real DSH Runtime 6-scope stop proofs (`B3`), production cryptographic PKI/mTLS, and Shared Contract `0.3.0-draft` freeze all remain **`UNVERIFIED / BLOCKED / NOT FROZEN`**.
- Exact 1:1 verbatim item reconciliation against external Strategic documents (`WF5-JOINT-G0-027`, `WF5-JOINT-G0-018`, `AT-01–AT-06`, `JT01–JT20`) remains **`PARTIAL`** pending Strategic/Codex cross-check.
