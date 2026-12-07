# D05 · Pending Evidence, Generation Provenance, and Authority Lifecycle Regression

- **Empirical Sources**: [independent-results.json](D08-boundary-tests/independent-results.json) (`T01`, `T02`) · [agy002-safety-results.json](D08-boundary-tests/agy002-safety-results.json) (`R03`, `R04`, `R05`)
- **Section 5 Verdict (`INT-FIX01-F01`)**: **`REQUEST CHANGES`** (FIX02 remediated `AGY-002` `R03-A/B/C`, but **`INT-FIX02-F03`** breaks `NOT_STARTED_CONFIRMED` safety when a trusted `RUNNING` event arrives while `!row.instance`)
- **Section 6 Verdict (`INT-FIX01-F02` & `RV07`)**: **`PASS WITH NOTES`** (non-auto-resurrection and scope isolation verified; **`INT-FIX02-F04`** documents `D05` vs `rememberRevocation` persistence mismatch, and active-window supersede policy remains open for `G0-004`)

---

## 1. Section 5 · Pending Evidence, Never-Started Closure, Generation Provenance, and Replay (`INT-FIX01-F01`)

### Verified Repairs (`AGY2-S03` & `T01`)
1. **Pending Terminal vs `NOT_STARTED_CONFIRMED` (`R03-A`)**: Trusted pending terminal evidence sets `row.execution = 'UNKNOWN'`, `row.resolution = 'SUBMISSION_UNKNOWN'`, `row.reconciled = false`. Even after `runtime.sealUnstarted(t, true)` commits on the ledger, `bridge.reconcile()` sees `unresolvedEvidence(latest, active) === true` and returns `PENDING_EVIDENCE_UNRESOLVED`, keeping `release = false` and Core ownership `HELD`.
2. **Checkpointless Successor Blocked**: `core.claim(next)` returns `null` and `bridge.start(next, ...)` returns `PROJECTION_BINDING` (`created_instance_count: 0`, `side_effect_count: 0`).
3. **Unsafe Replay Blocked (`R03-B`)**: `bridge.replay()` returns `REPLAY_EVIDENCE` with `replay_used = false` and zero extra launches.
4. **In-Flight Trusted Identity Conflict (`R03-C`)**: While `row.resolution === 'SUBMISSION_UNKNOWN'` (`launch: 'in-flight'`), `identity_correlation: 'CONFLICT'` enters `PENDING_INSTANCE_ASSOCIATION` (not discarded as `HISTORY_STALE`), survives Journal reopen, and transitions to `conflict = true` (`RECONCILIATION_CONFLICT`) once independent runtime bind confirms an instance.
5. **Generation Provenance (`submission`)**: After replay sets `row.replay_used = true` and `response-lost` leaves `row.instance === null`, an un-tagged pending event (`submission: null`) sharing identical `dispatch_id`, `instance_id`, and `epoch` remains `PENDING_INSTANCE_ASSOCIATION` (`T01.gen_ambig`: `disposition: "PENDING_INSTANCE_ASSOCIATION"`, `released: false`). Only proven submission `1` vs `instance.submission === 2` transitions cleanly to `HISTORY_STALE` (`I2-C`).
6. **Non-Contamination Positive Controls**: Old Attempt, wrong logical task, unverified source, and clean sealed `NOT_STARTED_CONFIRMED` (with zero pending contradictions) release cleanly (`T01.non_blocking_positive`: `released: true`, `successor_started: true`).

### Newly Identified Finding **`INT-FIX02-F03`** (P1 — Blocking)
- **Root Cause**: In `experiments/wf5-bridge-b2/src/bridge.ts`:
  - Line `525-526`: `consume()` only routes `!instance` events into `PENDING_INSTANCE_ASSOCIATION` when `(event.identity_correlation === 'CONFLICT' || terminal(event.semantics))`.
  - Line `48-49`: `unresolvedEvidence()` likewise only scans `(!row.instance && x.disposition === 'HISTORY_STALE' && (terminal(x.event.semantics) || x.event.identity_correlation === 'CONFLICT'))`.
- **Bypass Reproduced (`T01.probe_f03_running_while_unstarted`)**:
  1. Start fails with `drop-before-runtime` (`row.resolution === 'SUBMISSION_UNKNOWN'`, `row.instance === null`).
  2. Authenticated trusted event arrives with `semantics: 'RUNNING'`, `identity_correlation: 'MATCHED'`, exact current `binding` and `dispatch_id`:
     - `bridge.consume()` classifies it as **`HISTORY_STALE`** (`journal_disposition: "HISTORY_STALE"`).
  3. `runtime.sealUnstarted(t, true)` seals the ledger; `bridge.reconcile()` returns **`NOT_STARTED_CONFIRMED`** (ignoring the trusted `RUNNING` observation for the exact current Attempt/Dispatch!).
  4. `release(t)` returns **`true`** with `predecessor.started = false`.
  5. Checkpointless successor `t01-f03-succ` claims and launches **`RUNNING`** (`created_instance_count: 1`, `side_effect_count: 1`).
- **Severity**: **P1** — contradicts `WF5-INV-004` / `WF5-INV-009` (`NOT_STARTED_CONFIRMED` + checkpointless takeover despite authenticated `RUNNING` execution evidence).

### Minor Legacy Edge Note (`INT-FIX02-F07a`)
- In `associatePending()` (`src/bridge.ts:319`), when `row.replay_used === true`, `if (pending || entry.submission === null)` only promotes `entry.submission === null` (not `undefined`) from `HISTORY_STALE` back to `PENDING_INSTANCE_ASSOCIATION`. Note that while `!row.instance`, `unresolvedEvidence()` still blocks unsafe `NOT_STARTED_CONFIRMED`/replay (`T01.probe_f07a`: `replay_status: "REPLAY_EVIDENCE"`).

---

## 2. Section 6 · Capability Revocation History, Effective Eligibility, and `RV07` (`INT-FIX01-F02`)

### Verified Repairs (`AGY2-S04/05`, `T02`)
- Raw four dimensions (`support`, `evidence`, `availability`, `admission`) remain separate in `normalizeDshCapabilities()` (`now=111` keeps `admission: 'ALLOWED'`), while `effectiveDshExecutionEligibility()` independently gates execution.
- Pre-issued revocation (`observed_at: 89, valid_from: 105, valid_until: 110`) enforces `[105, 110)`, and expired revocation no longer auto-resurrects prior `ALLOWED` (`observed_at: 90`) at `now=110` or `111`.
- Revocation history is persisted in `capability-revocations.json`, survives reopen (`setup(dir, false)`), isolates across `(operation, adapter_id, adapter_version, environment, runtime_version)`, rejects wrong roles/scopes and stale re-issuance (`observed_at: 104`), and requires a fresh scoped `ALLOWED` (`observed_at: 106 > 105`) to restore `START`, `RESUME`, and `REPLAY`.

### `RV07` Dissection (`D05` vs `rememberRevocation` Implementation — Finding **`INT-FIX02-F04`**)

Static inspection of `src/dsh/capabilities.ts:73-118` and empirical `T02` probes distinguish exact implementation behavior from `D05-capability-eligibility.md` and open `G0-004` policy:

1. **Exact Persistence Timing (`RV07-A`)**:
   - `D05` states: *"固定权威首次观测到可信 BLOCKED 在其窗口生效时，将撤销写入独立 Mock 历史"* (suggesting persistence occurs when first observed during its active effective window).
   - **Actual Code (`src/dsh/capabilities.ts:109`)**: `DshCapabilitySources.issue()` calls `this.rememberRevocation(issued, source.scope)` **immediately upon attestation/issuance**, regardless of the clock `now`, checking only `row.admission === 'BLOCKED'`, non-negative safe integers, and `Math.max(observed_at, valid_from) < valid_until`.
   - **Empirical Result (`T02.rv07a`)**: Calling `issue()` at `now = 100` for `[105, 110)` writes `capability-revocations.json` immediately (`persisted_immediately_on_issue_before_window: true`). Jumping straight to `now = 111` with **zero** eligibility checks during `[105, 110)` still yields `eligible_at_111_without_window_observation: false` and blocks `START` (`DSH_EXECUTION_INELIGIBLE`). Thus, an unobserved active window is **not** misclassified as never revoked.
2. **Post-Hoc Expired `BLOCKED` Records (`RV07-B` — Doc vs Code Discrepancy `INT-FIX02-F04`)**:
   - `D05` states: *"没有在有效窗口观测到的 BLOCKED 不会由事后读到的单条过期记录伪造为当时已见的撤销历史。"*
   - **Unattested post-hoc record**: Plain/copied expired `BLOCKED` object passed in `decisions[]` is ignored by `verifies()` and never persisted (`unattested_expired_ignored: true`).
   - **Attested post-hoc record (`issue()` at `now = 120` for expired `[105, 110)`)**: Because `rememberRevocation()` performs no `now < row.valid_until` check, calling `sources.issue()` at `now = 120` immediately persists the expired `BLOCKED` entry (`attested_posthoc_expired_persisted_on_issue: true`) and retroactively flips `effectiveDshExecutionEligibility(120, 'start', ev, true)` from `true` to `false` (`d05_doc_vs_code_discrepancy: true`).
3. **Policy Boundary for `G0-004` (`RV07-C`)**:
   - At `now = 107` (inside active `BLOCKED` `[105, 110)`), issuing a newer `ALLOWED` (`observed_at: 106, valid_from: 106, valid_until: 200`):
     - If `[rev, newAllowed]` are both passed, `normalizeDshCapabilities()` yields `admission = 'BLOCKED'` (`both_passed_at_107: false`).
     - If only `[newAllowed]` is passed, `allowsAfterRevocation(107, newAllowed)` checks only `row.observed_at > Math.max(rev.observed, rev.effective)` (`106 > 105`) without checking `now >= rev.until`, returning **`true`** (`only_newer_passed_at_107_allowsAfterRevocation_ignores_until: true`).
   - **Classification**:
     - **Reproducible implementation behavior**: `issue()` eagerly persists attested `BLOCKED` intervals; `allowsAfterRevocation()` checks `observed_at > max(rev.observed, rev.effective)`.
     - **Doc discrepancy (`INT-FIX02-F04`, P2)**: `D05` describes persistence at active-window observation and non-retroactive expired records, whereas `issue()` persists even expired attested `BLOCKED` records.
     - **Open `G0-004` policy**: Whether a newer `ALLOWED` (`observed_at > rev.effective`) may supersede an active revocation *before* `valid_until`, and whether late-arriving historical `BLOCKED` attestations carry historical authority, remain pending formal `G0-004` adjudication.
