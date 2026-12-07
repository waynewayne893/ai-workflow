# D07 · Trusted Registries, Admission / Intake (`RV09`), and Recovery Scope Boundaries (`RV10`)

- **Empirical Sources**: [independent-results.json](D08-boundary-tests/independent-results.json) (`T06`, `T07`, `T08`) · [agy002-safety-results.json](D08-boundary-tests/agy002-safety-results.json) (`R06`, `R09`, `R10`)
- **Verdict Summary**:
  - Section 8 (`INT-FIX01-F04` Trusted Registries & Transport): **`REQUEST CHANGES`** — **`INT-FIX02-F02` (P1)**
  - Section 9 (`RV09` Admission / Intake): **`PASS WITH NOTES`**
  - Section 10 (`RV10` Recovery & Mock Scope Boundaries): **`PASS WITH NOTES`** (`INT-FIX02-F07c` symlink boundary)

---

## 1. Section 8 · Trusted Registries & Transport Correlation (`INT-FIX01-F04`, `T06`)

### Verified Single-Controller Protections
- Existing `Bridge` pins `controls`'s `revision`, `eventSources`, `dshAuthority`, and `dshTransport` in `#authority` at constructor time via `pinnedControls` (`WeakMap<Controls, ...>`, `src/bridge.ts:35,68-72`).
- Mutating `controls.dshAuthority = outsider` (or `dshTransport`/`eventSources`) is rejected on both the live `Bridge` and `x.reopen()` (which reuses the same `controls` object): `DSH_EXECUTION_INELIGIBLE` / `HISTORY_UNVERIFIED_SOURCE`.
- `dshDescriptor` is recursively frozen (`freeze()` in `src/dsh/capabilities.ts:7-12`); top-level, `host_os`, `operations.start.limits`, and `operations.start.field_sources` all throw `TypeError` on mutation.
- Role mixing, static ref spoofing, copied/mutated issued capability records, and duplicate or cross-dispatch `DshRequestResponses.pair()` calls are rejected; identical duplicate wire deliveries resolve idempotently (`DUPLICATE_EVENT`).

### Finding **`INT-FIX02-F02`** (P1 — New/Cloned `Controls` Reopening Same Journal Bypasses Pinned Registries & Persisted Revocations)
- **Root Cause**: `pinnedControls` is keyed by **`Controls` object reference** (`WeakMap<Controls, ...>`), NOT by canonical Journal / controller authority binding.
- **Empirical Bypass (`T06.probe_f02_new_controls_reopen_bypass`)**:
  1. Persist an active `BLOCKED` revocation in `capability-revocations.json` via pinned `x.dshAuthority`; `x.start(t)` returns `DSH_EXECUTION_INELIGIBLE` (`created_instance_count: 0`).
  2. Reopen the exact same `journal.json` with a caller-constructed or shallow-cloned `Controls` object (`new Bridge(join(x.dir, 'journal.json'), x.core, x.runtime, rogueControls, false)`) carrying caller-created `DshCapabilitySources`, `DshRequestResponses`, and `EventSources`.
  3. `rogueBridge.start(t, x.projection(t))` returns **`RUNNING`** (`rogue_created_instances: 1`), completely bypassing the persisted revocation in `capability-revocations.json` and the original controller's pinned authorities!
  4. `rogueBridge.consume(rogueEnv, rogueHandle)` also bypasses `HISTORY_UNVERIFIED_SOURCE` (`IGNORED_ORDER_OR_REGRESSION`), persisting caller-forged events into the shared `journal.json`.

### Minor Transport Edge Note (`INT-FIX02-F07b`)
- `src/dsh/events.ts:246` checks `requestId === undefined || (text(requestId) && requestId === response.request_id && ...)`: when `request.request_id` is omitted (`undefined`), pairing still succeeds even if `response.request_id` carries an unrelated string (`T06.f07b_missing_req_id_with_resp_id_paired: true`).

---

## 2. Section 9 · Admission & Runtime Intake — All 7 Revocation Points (`RV09`, `T07`)

All 7 required revocation points were tested empirically in `T07`:

| # | Revocation Timing | Observed Return / State | `replay_used` | `start_request_count` / `created_instance_count` / `side_effect_count` |
| --- | --- | --- | --- | --- |
| 1 | Before pre-check (`BEFORE_INTENT` / `BEFORE_CHECKPOINT_READ` / `BEFORE_REPLAY`) | `AUTHORIZATION_OR_DEPENDENCY` | `false` | `0 / 0 / 0` |
| 2 | After `INTENT_DURABLE`, before Runtime submit | `AUTHORIZATION_OR_DEPENDENCY`; `INTENT_DURABLE` preserved | `false` | `0 / 0 / 0` |
| 3 | During `RESUME` checkpoint `reader()` | `AUTHORIZATION_OR_DEPENDENCY` | `false` | `1 / 1 / 1` (predecessor only) |
| 4 | During `REPLAY` `reconcile()` | `AUTHORIZATION_OR_DEPENDENCY` | **`false`** (preserved!) | `1 / 0 / 0` |
| 5 | Before one-shot permit consumption (`runtime.start` entry) | `AUTHORIZATION_OR_DEPENDENCY` | **`false`** (preserved!) | `1 / 0 / 0` |
| 6a | After `REPLAY_ALLOWED` commit, before Runtime ledger rename | `AUTHORIZATION_OR_DEPENDENCY`; preserved across reopen; retry -> `REPLAY_BINDING_OR_STATE` | **`true`** | `1 / 0 / 0` |
| 6b | `after-commit` write-ack loss on `REPLAY_ALLOWED` | `RUNTIME_RESULT_UNKNOWN` | **`true`** | `1 / 0 / 0` |
| 6c | `before-write` failure on `REPLAY_ALLOWED` | `RUNTIME_RESULT_UNKNOWN` | **`false`** (disk unconsumed; retry -> `RUNNING`) | `1 -> 2` on authorized retry |
| 7 | After Runtime ledger acceptance (`renameSync`), before return (`response-lost` + revoke) | `RUNTIME_RESULT_UNKNOWN`; no false rollback; `reconcile` -> `MATCHED`; replay -> `AUTHORIZATION_OR_DEPENDENCY` | `false` | `1 / 1 / 1` (`ownership: HELD`) |

**Note on 6b vs 6c**: Externally both return `RUNTIME_RESULT_UNKNOWN`, so callers must reconcile via `bridge.find(dispatch_id)?.replay_used` / Journal entries before assuming whether the permit was consumed (`replay_used: true` vs `false`). Known unconsumed (`6c`) and consumed (`6a`/`6b`) are cleanly distinguished in durable Journal state.

---

## 3. Section 10 · `RV10` Recovery & Single-Isolate Mock Scope Boundaries (`T08`)

- **Verified within Single-Isolate Mock**:
  - `before-write` fault throws without altering file bytes (`before_write_preserves_bytes: true`).
  - Conditional commit failure (`StateChanged`) throws without bumping revision or altering file bytes (`conditional_reject_preserves_bytes: true`).
  - `after-commit` throws `INJECTED_WRITE_ACK_LOST` after `renameSync` while preserving durable state across `setup(dir, false)` (`after_commit_persists_fact_across_reopen: true`).
  - Stale witnesses do not survive JSON serialization (`JSON.parse(JSON.stringify(w))` strips closures).
- **Symlink Boundary (`INT-FIX02-F07c`, `T08.probe_f07c_symlink_revision_desync`)**:
  - `StateFile` keys `versions` by `path.resolve(path)` (`src/store.ts:18`) rather than `realpathSync`. Accessing the same file through a symlink alias produces an independent `0` revision and allows a nested alias write to go undetected and be clobbered (`alias_entry_clobbered: true`).
- **Explicit Scope Limits (Never Overclaimed)**:
  - Single-file `renameSync` is **not** a cross-file atomic transaction (`Journal` `REPLAY_ALLOWED` and `Runtime` ledger acceptance have independent commit points).
  - Process-local `versions` / `WeakMap` / `Object.freeze` guards provide **no** cross-process fencing, multi-host locking, filesystem tamper resistance, or cryptographic authentication. Any cross-process, distributed, or real DSH guarantees remain `UNVERIFIED` / `G0-004` candidates.
