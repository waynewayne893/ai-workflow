# D08 · BRIDGE-DESIGN-CANDIDATE *(Track B — Independent Design for `INT-FIX02-F01`–`F07`)*

- **Task ID**: `WF5-G0-004-P2-DESIGN-001` | **Reference**: `WF5-JOINT-G0-027`

---

## 8.1 Blocking Findings Remediation Architecture (`INT-FIX02-F01`–`F03`) **[CANDIDATE DESIGN]**

1. **Closing `INT-FIX02-F01` (`RV06` — Sealed, Domain-Bound `ReleaseWitness` & Zero-Callback Core Verification)**:
   - Remove `current()` and `stillAuthorized()` closures from `ReleaseEvidence` ([`bridge.ts:442-495`](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/bridge.ts#L442-L495)).
   - Define `ReleaseWitness` as a **deep-frozen (`Object.freeze`) immutable value object** carrying `(domain_id, canonical_journal_path, global_ownership_key, dispatch_id, ownership_version, runtime_epoch, journal_revision, revocation_revision, authority_generation, stop_proof_or_unstarted_digest, issued_at, witness_id)`.
   - Minted exclusively by `Bridge` and registered in a **module-private sealed registry** (`WeakMap<ReleaseWitness, InternalWitnessSeal>`) coupled to a Core-registered Bridge domain handle (`core.registerEvidenceDomain(domainHandle)`).
   - [`SyntheticCore.decideRelease()`](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/core.ts#L59-L101) rejects any witness that: (a) is missing from the private sealed registry (defeats plain objects & shallow/deep clones `probe_f01a/b/c`), (b) originates from an unregistered or mismatched `Bridge`/Journal domain (defeats cross-Bridge replay `probe_f01d`), or (c) fails Core's direct synchronous re-check of `journal_revision`, `revocation_revision`, `authority_generation`, and runtime ledger revision inside Core's `StateFile` conditional commit!
2. **Closing `INT-FIX02-F02` (Canonical Domain-Anchored Authority Binding Across Reopen)**:
   - Replace ephemeral `WeakMap<Controls>` pinning ([`bridge.ts:35-72`](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/bridge.ts#L35-L72)) with a **Canonical Control Domain Registry** keyed by `realpathSync(journalPath)` + a persisted immutable **`domain_anchor`** block stored inside `journal.json` (`domain_id`, `authority_fingerprint`, `revocation_store_realpath`, `authority_generation`).
   - When constructing or reopening `Bridge` on an existing `journal.json`, `Bridge` resolves `realpathSync(journalPath)` and verifies that the supplied `Controls` authorities (`eventSources`, `dshAuthority`, `dshTransport`) and persisted `capability-revocations.json` binding match the persisted `domain_anchor` (or re-bind via an authenticated domain authority token).
   - Passing a freshly cloned or rogue `Controls` object (`probe_f02`) is deterministically rejected (`AUTHORITY_DOMAIN_MISMATCH`), preventing bypass of `capability-revocations.json` and preventing acceptance of forged envelopes.
3. **Closing `INT-FIX02-F03` (Trusted `RUNNING` While Unstarted Blocks `NOT_STARTED_CONFIRMED`)**:
   - In `Bridge` event intake ([`bridge.ts:48-49`](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/bridge.ts#L48-L49), lines `525–526`), classify any authentic trusted `semantics === 'RUNNING'` event (`identity_correlation === 'MATCHED'` or `'CONFLICT'`) arriving when `!row.instance` (e.g., `drop-before-runtime`) as **`PENDING_INSTANCE_ASSOCIATION`** (subject to the same independent `submission_generation` provenance check as terminal events).
   - `sealUnstarted` / `NOT_STARTED_CONFIRMED` projection, `releaseEvidence()`, and replay eligibility MUST treat unresolved `PENDING_INSTANCE_ASSOCIATION` (whether terminal, `RUNNING`, or identity conflict) as an active blocker, preventing false `NOT_STARTED_CONFIRMED` release and checkpointless successor launch (`probe_f03`).
   - Events with independent provenance proving an older `attempt`, older `runtime_epoch`, or older `submission_generation` remain `HISTORY_STALE` (`HISTORICAL_NON_CURRENT`), preserving zero false blocking on valid tasks.

---

## 8.2 Targeted Remediation of Preserved Non-Blocking Findings (`INT-FIX02-F04`–`F07`) **[CANDIDATE DESIGN]**

- **`INT-FIX02-F04` (`RV07`)**: Align `D05` and [`DshCapabilitySources.issue()`](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/dsh/capabilities.ts#L73-L112) around explicit revocation lifecycle rules: authenticate historical revocations before persisting; record unobserved-window revocations cleanly; gate active-window re-issuance (`rv07c`) behind explicit G0-004 policy (`STRICT_WINDOW_LOCK` default vs explicit `supersedes_revocation_id`).
- **`INT-FIX02-F05` (`RV08`)**: Remove the `row?.instance` gate at [`bridge.ts:567-575`](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/bridge.ts#L567-L575) so authentic contradictory events arriving after a `NOT_STARTED_CONFIRMED` release (`row.instance === null`) append `POST_RELEASE_CONTRADICTION` with verified `source_ref` and preserved `at` timestamp (`probe_f05`).
- **`INT-FIX02-F06` (`TS2554`)**: Add optional `at?: number` parameter to `Bridge.entry()` ([`bridge.ts:78`](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/bridge.ts#L78)) so lines `536, 551, 573` pass strict TypeScript checks and preserve captured observation timestamps (`probe_f06`).
- **`INT-FIX02-F07` (Edge Notes)**: (a) Check `entry.submission == null` in `associatePending` ([`bridge.ts:319`](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/bridge.ts#L319)); (b) enforce symmetric `request.request_id === response.request_id` when either is defined ([`events.ts:246`](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/dsh/events.ts#L246)); (c) canonicalize via `realpathSync` (when target/parent exists) in [`StateFile`](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/store.ts#L18); (d) restore `J01–J06` in coordination outputs.

---

## 8.3 Joint Semantic Compatibility & Strict Track Independence

| Layer | Shared Joint Semantics (`G0-004-P2` Candidate Protocol) | Strictly Independent Track Implementation Responsibilities |
| --- | --- | --- |
| **Core (Track A)** | Sole global Claim & Release authority; `LP-1`–`LP-3` un-rollback-able admission barrier; sealed witness verification; canonical 8-tuple binding; 6-scope `STOP_CONFIRMED`; sticky revocation non-resurrection; symmetric post-release audit. | Python + SQLite prototype (`prototypes/g0-003-atomic-state-mock/`); independent `evidence_barrier` schema & `Core` API; independent `FIX05` authorization, test suite, and independent review cycle. |
| **Bridge (Track B)** | Same canonical evidence lifecycle states, authenticity-before-admission rule, non-terminal `RUNNING` pending-binding rule, domain-anchored authority binding, sealed witness contract, and `T_consume` / `T_intake` split semantics. | TypeScript + `StateFile` JSON prototype (`experiments/wf5-bridge-b2/`); DSH `0.2.0-experimental.3` normalization & capability 4D adapter; `SyntheticCore` Mock harness; independent `FIX03` authorization, test suite, and independent review cycle. |

> **Hard Governance Boundary**: Joint protocol research **DOES NOT** merge Track A and Track B codebases, **DOES NOT** transfer global Claim/Release authority from Core to Bridge, and **DOES NOT** introduce Standalone Authority.
