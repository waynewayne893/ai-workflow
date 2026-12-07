# D06 · Control Decision Linearization, Conditional Commit, and Release Consistency (`RV05`, `RV06`, `RV08`)

- **Empirical Sources**: [independent-results.json](D08-boundary-tests/independent-results.json) (`T03`, `T04`, `T05`) · [agy002-safety-results.json](D08-boundary-tests/agy002-safety-results.json) (`R08`)
- **Verdict Summary**:
  - `INT-FIX01-F03` (`RV01-A1/A2/B1/B2`) & `RV05` conditional commit: **`PASS WITH NOTES`**
  - **`RV06` Release Evidence Witness**: **`REQUEST CHANGES`** — **`INT-FIX02-F01` (P1)**
  - **`RV08` Post-Release Contradiction**: **`PASS WITH NOTES`** — **`INT-FIX02-F05` (P2)** & **`INT-FIX02-F06` (P2)**

---

## 1. `INT-FIX01-F03` & `RV05` — Conditional Commit & Linearization (`AGY2-S08`, `T03`)

- **Verified Repairs (`RV01-A1`, `RV01-A2`, `RV01-B1`, `RV01-B2`)**:
  - `StateFile` tracks monotonic in-process `versions` per resolved path (`src/store.ts:6,27,50`), validates pre-commit revision + `beforeCommit?.()` + re-checked revision immediately prior to `writeFileSync` + `fsyncSync` + `renameSync` (`src/store.ts:37-50`), with zero user callbacks between the final check and `renameSync`.
  - All 4 `AGY-002` `RV01` races now reject release (`release === false`), preserve all original and injected events, keep `conflict = true` / `ownership = 'HELD'`, block successor claim, and add `0` extra starts or side effects.
- **`RV05` Boundary Verification (`T03`)**:
  - **Shared revision across multiple `StateFile` handles**: Confirmed on identical canonical path (`j2.update` advances `x.bridge.journal.revision()`).
  - **Nested write & ABA protection**: Nested write inside `StateFile.update()` throws `StateChanged`, retains nested write, and never overwrites with stale outer snapshot. ABA mutation (`STOPPED -> ACTIVE -> STOPPED`) bumps revision and causes `release()` to reject the stale witness (`T03.aba_revert_still_rejected: true`).
  - **Unrelated task & clean recovery**: Concurrent modification by an unrelated task (`t03-other`) invalidates the initial witness (`decideRelease === false`), after which re-collecting fresh evidence releases both tasks cleanly (`T03.unrelated_task_invalidated_old_witness_then_recollected_cleanly: true`).
  - **Symlink Caveat**: `StateFile` resolves paths via `path.resolve()` without `realpathSync()` (`INT-FIX02-F07c`, see [D07](D07-trusted-registry-and-intake-verification.md)).

---

## 2. `RV06` — Release Evidence Witness Authenticity (**`INT-FIX02-F01`**, P1 Blocking)

- **Trust Boundary Distinction**: This finding does **not** assume arbitrary malicious code has compromised the entire Node.js process. Rather, within the **existing Mock controller API boundary** (`SyntheticCore.decideRelease(collectCurrentEvidence, runtime)` in `src/core.ts:59-101` and `Bridge.releaseEvidence(t, p)` in `src/bridge.ts:442-495`), `Bridge` and `SyntheticCore` act as separate trust components (Core owns global Claim & Release authority; Bridge is the projection/evidence adapter).
- **Verified Positive Constraints**: Legitimate witnesses bind `task` (including `attempt`, `node`, `owner_version`), check `runtime.reconcile`/`verify_stop`, invalidate on Journal/Runtime/Core/Authority revision bumps, reject repeat release after `RELEASED`, and throw `TypeError` if JSON-serialized across a restart (`T04.legit`).
- **Empirical Defect **`INT-FIX02-F01`** (`T04.probe_f01a/b/c/d`)**:
  `Bridge.releaseEvidence()` returns a plain, **unfrozen** JS object (`Object.isFrozen(witness) === false`) with no `WeakMap`/private handle provenance or Journal path/object binding, and `SyntheticCore.decideRelease()` never verifies that the witness came from an authorized `Bridge` instance or matches Journal state:
  1. **`probe_f01a` (Bypass over `PENDING_INSTANCE_ASSOCIATION`)**: On `drop-before-runtime` + trusted `FAILED` pending event + `sealUnstarted(t, true)`, `bridge.releaseEvidence()` properly returns `null`. Yet passing a plain-object witness `{ ..., not_started: true, current: () => true, stillAuthorized: () => true }` into `core.decideRelease(() => forgedWitness, runtime)` commits **`RELEASED`** (`predecessor.started = false`) and lets a checkpointless successor start **`RUNNING`** (`created_instances: 1`)!
  2. **`probe_f01b` (Bypass over Journal Terminal Conflict + Revoked Authorization)**: Even with `journal.conflict === true` and `approvals.revoked === true` (`bridge.releaseEvidence()` returns `null`), `core.decideRelease()` accepts the plain-object witness and sets `ownership: "RELEASED"`.
  3. **`probe_f01c` (Unfrozen Witness Mutation / Shallow Clone Bypass)**: Cloning a genuine witness `{ ...witness, current: () => true, stillAuthorized: () => true }` bypasses a subsequent Journal terminal conflict (`TERMINAL_OR_EVENT_CONFLICT`) AND authorization revocation, committing `RELEASED` (`released_via_cloned_tampered_witness_despite_conflict_and_revocation: true`).
  4. **`probe_f01d` (Cross-Bridge / Wrong-Journal Witness Bypass)**: Minting a genuine witness from a second `Bridge` bound to an empty separate Journal (`alt-journal.json`) against the same `core`/`runtime` releases the task even though the authoritative primary Journal holds an unresolved conflict (`core_released_using_alt_bridge_witness: true`).

---

## 3. `RV08` — Post-Release Contradictions, Audit Gap (**`INT-FIX02-F05`**), and Timestamp Bug (**`INT-FIX02-F06`**)

- **Started Task (`T05.started_post_release`)**:
  - Pre-commit contradiction always blocks release (`release === false`).
  - Once a **started** task is `RELEASED`, subsequent trusted contradictory events (`FAILED` or `CONFLICT` matching `row.instance.id` and `row.instance.epoch`) return `HISTORY_STALE`, append `POST_RELEASE_CONTRADICTION` audit entries (`post_release_audit_count: 2`), keep `RELEASED` (never fabricating retroactive revocation), and do not block or contaminate either an unstarted successor or an already-running successor. (Production post-release policy remains an open `G0-004` candidate constraint.)
- **Finding `INT-FIX02-F05` (P2 — `NOT_STARTED_CONFIRMED` Audit Gap)**:
  - `src/bridge.ts:567` checks `if (row?.instance && ...)` before calling `sourceReference` and logging `POST_RELEASE_CONTRADICTION`.
  - When a task is released via `NOT_STARTED_CONFIRMED` (`row.instance === null`), subsequent trusted `FAILED` and `CONFLICT` events produce **`post_release_contradiction_audit_count: 0`** and leave `source_ref: null` on disk (`T05.probe_f05_not_started_audit_gap`).
- **Finding `INT-FIX02-F06` (P2 — `TS2554` Static Type Error & Discarded `at` Argument)**:
  - `Bridge.entry(type: string, dispatch_id: string | null, detail?: unknown): Entry` (`src/bridge.ts:78`) accepts 3 parameters, while `src/bridge.ts:536`, `551`, and `573` invoke `this.entry(..., at)` with 4 arguments.
  - Because `tsc` is absent, Node type-stripping executed the code silently, discarding `at` and re-invoking `this.controls.clock()` inside `journal.update` (`T05.probe_f06_entry_at_dropped`: expected captured `110`, actual recorded `120`). Running `tsc --noEmit` would fail with `TS2554` on 3 call sites.
