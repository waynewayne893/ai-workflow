# D04 — Original 67 Semantic Preservation & 88-Test Coverage Audit (`WF5-BR-B2-INTEGRATION-AGY-002`)

> **Dimension Verdict: `PASS` (with `INT-Q` expiry residual noted separately in D06)**  
> **Machine Verification**: [`D04-original-67-88-preservation.json`](D04-original-67-88-preservation.json)

---

## 1. Original 67 Tests (`42` B2 + `25` FIX01) Preservation

Independent comparison of structured runtime/control evidence hashes extracted from the 67 original B2 tests (`round-1/suite.tap` vs preserved `integration-agy-001` / `m02` / `b2-fix01` baseline):

- **`original_67_semantic_match`**: `true` (`67 / 67` exact match)
- **Aggregate Counters Exact Match**:
  - `start_request_count`: `61`
  - `created_instance_count`: `53`
  - `blocked_operation_count`: `113`
  - `journal_recovery_count`: `9`
  - `side_effect_count`: `53`
  - `max_concurrent_instances`: `1`

---

## 2. Original 88 Tests (`67` + `21` Integration) Execution & Assertion Diff Audit

All `88/88` original test titles ran and passed cleanly across both reproduction rounds (`original_88_executed_count = 88`, `original_88_passed_count = 88`). Exactly **2** original tests (`INT-L` and `INT-Q`) and one fixture input file (`test/dsh/inputs.json`) were modified in `e9bd2a408e50850526bd40f9fda924367ecb44b4`:

1. **`INT-L` (`test/dsh.integration.test.ts` + `test/dsh/inputs.json`) — `VALID_PREMISE_CORRECTION`**:
   - **What changed**: Previously, `fx06-process-tree-jobs-unknown` (`obs-2`) and `fx06-remote-other-writers` (`obs-2`) duplicated `obs-1`'s first-scope `STOPPED`/`ACTIVE` value in `inputs.json`, and `INT-L` asserted `every(...)` on `process_tree` / `remote_runs`. FIX01 updated both `obs-2` entries in `inputs.json` to include `observed_scope` (`background_jobs` / `other_writers`) with `UNKNOWN` on un-observed first scopes matching M03 source fixture `D04-stop-downstream-fixtures.json`, and updated `INT-L` to assert `[0]` (`STOPPED`/`ACTIVE`) and `[1]` (`UNKNOWN`) individually.
   - **Assessment**: Legitimate correction aligning mock inputs and assertions with M03 raw observations while retaining all 6-scope `STOP_SCOPES` and stop-blocking checks.
2. **`INT-Q` (`test/dsh.integration.test.ts`) — `VALID_WITH_EXPIRY_RESIDUAL_NOTE`**:
   - **What changed**: Added `DshCapabilitySources` handle registration/issuance (`supervisor`, `controller`) for every `observation` and `decision`, closing unattested object spoofing; decoupled `observed_at <= valid_from` (`{ observed_at: 95, valid_from: 90, valid_until: 110 }`, plus explicit test of `valid_from: 96` allowed at `now=100` when `observed_at=95`) in accordance with `WF5-JOINT-G0-021/022`.
   - **Assessment**: Window decoupling and attestation handle adoption in `INT-Q` are valid; however, expiry semantics of bounded revocations introduce `INT-FIX01-F02` (audited in [D06](D06-defect3-defect4-regression.md)), and in-process `DshCapabilitySources` introduces `INT-FIX01-F04`.
