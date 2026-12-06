# D06 — DEFECT-3, DEFECT-4, `INT-FIX01-F02` & `INT-FIX01-F04` Verification (`WF5-BR-B2-INTEGRATION-AGY-002`)

> **Dimension Verdicts**: `DEFECT-3`: **`PARTIAL`** (`INT-FIX01-F02` & `INT-FIX01-F04` REPRODUCED) · `DEFECT-4`: **`PASS_IN_MOCK_WITH_NOTES`**  
> **Machine Evidence**: [`independent-results.json`](D08-boundary-tests/independent-results.json) (`R04`, `R05`, `R06`, `R10`)

---

## 1. `R04` — **`INT-FIX01-F02`**: Expired Bounded Revocation Automatically Restores Prior `ALLOWED` (`DEFECT REPRODUCED`)

Per independent Section 7 invariant review (*"不得因撤销过期自动恢复已失效授权"*), `R04` (`makeDshReadyFixture` with `dsh/capabilities.ts`) combined:
- An active permission window `ALLOWED` (`observed_at: 90, valid_from: 95, valid_until: 150`), and
- A bounded pre-issued revocation `BLOCKED` (`observed_at: 89, valid_from: 105, valid_until: 110`).

Observed trace from `normalizeDshCapabilities` / `effectiveDshExecutionEligibility` and Bridge operations:

| Timestamp `now` | `admission` | `eligible` | Bridge Execution Result |
| --- | --- | --- | --- |
| `104` | `ALLOWED` | `true` | Active before revocation window |
| `105` | `BLOCKED` | `false` | Revocation starts blocking |
| `109` | `BLOCKED` | `false` | Still blocked during `[105, 110)` |
| **`110`** | **`ALLOWED`** | **`true`** | **`Bridge.start` = `"RUNNING"`, `Bridge.replay` = `"RUNNING"`** (`revocation_auto_restored_after_expiry: true`) |

Because expiry silently drops the `BLOCKED` record out of the active set without invalidating or versioning the superseded `ALLOWED` decision, expiring a time-bounded revocation automatically resurrects stale execution authority.

---

## 2. `R05` — Capability Source Handles, Four Dimensions & Window Decoupling (`note_local_registry_not_prod_auth = true`)

- `R05` confirmed:
  - Unattested cloned capability objects (`{ ...validObs }`, `{ ...validDec }`) return `eligible = false`.
  - Mismatch on any of `adapter_id`, `adapter_version`, `environment`, or `runtime_version` (using properly scoped handles) fails eligibility (`false`).
  - Role enforcement (`observation` handle cannot issue `decision` and vice versa) and mismatched scope registration throw `INVALID_DSH_CAPABILITY_ATTESTATION`.
  - Contradictory/blocked inputs preserve all `4` DSH dimensions cleanly (`all_four_dimensions_preserved = true`) across `start` / `resume` / `replay` gating.
- **Explicit Boundary Note**: `DshCapabilitySources` relies purely on in-memory WeakMap handles inside the mock process and is **not** production identity, delegation, or cryptographic authorization. `WF5-JOINT-G0-021/022` and `JT13–JT20` remain unfrozen candidate inputs.

---

## 3. `R06` — `DEFECT-4` Sessionless Identity Pairing & `M03-F02` Separation (`PASS_IN_MOCK_WITH_NOTES`)

- `convertDshObservation` (`src/dsh/events.ts:249-299`) keeps sessionless frames (`initialize`, `session/working-directory/get`, `session/working-directory/set`, `session/prompt`, `session/query` responses, `shutdown`) at `binding: null`, `scope: 'RUNTIME'` when no `DshRequestResponses` transport pairing is supplied, preventing false `TRUSTED_IDENTITY_CONFLICT` from `dispatch_ref` hints alone (`receipt.conflict = false`).
- `shutdown` with non-empty `{ sessionId: 'sess-expected' }` throws `INVALID_DSH_OBSERVATION` (`src/dsh/events.ts:102`).
- `DshRequestResponses.pair(...)` enforces matching method/session/association, rejects duplicate response binding, tampered payloads, or cloned frames (`{ ...resPrompt }`).
- **Residual Notes**:
  1. **1-to-N Request Reuse**: Pairing the **same `REQUEST` object** to multiple distinct `RESPONSE` objects across separate dispatches **succeeds** when both carry the same `expectedSession` (`same_request_multi_response_reusable_if_same_session: true`). Production correlation must require 1-to-1 request ID consumption.
  2. **`M03-F02` Production Separation**: In-process `EventSources` / `DshRequestResponses` pairing solves the synthetic Mock bypass only; multi-party conflict structures (`binding` schema carries single binding) and production transport authentication remain **`PARTIAL`** (`M03-F02`).

---

## 4. `R10` — **`INT-FIX01-F04`**: Unpinned Caller Registries & Mutable `dshDescriptor` (`DEFECT REPRODUCED`)

- `R10` demonstrated:
  - A caller can instantiate a fresh `new DshCapabilitySources()`, register arbitrary anonymous `{}` principals, pass `effectiveDshExecutionEligibility(...) === true` (`caller_constructed_sources_eligible: true`), and launch via `Bridge.start` when wired into `controls.dshCapabilities` (`bridge_accepted_unpinned_sources_instance: true`).
  - `dshDescriptor` (`src/dsh/capabilities.ts:6-32`) is unfrozen at both top level (`dshDescriptor_top_frozen: false`) and `operations` (`dshDescriptor_operations_frozen: false`).
  - Caller-constructed `new DshRequestResponses()` binds envelopes cleanly (`caller_constructed_registry_bound_envelope: true`), whereas `Bridge.consume` requires an `EventSources`-registered handle (`bridge_consume_rejected_unregistered_event_source: "HISTORY_UNVERIFIED_SOURCE"`).
