# D07 — `FIX-R05`, FX06 Audit, and Draft 2020-12 Schema Verification (`WF5-BR-B2-INTEGRATION-AGY-002`)

> **Dimension Verdict: `PASS_IN_MOCK` (with `J03` irreversible stop & revocation policies open/non-frozen)**  
> **Machine Evidence**: [`D07-schema-and-fixture-results.json`](D07-schema-and-fixture-results.json) · [`independent-results.json`](D08-boundary-tests/independent-results.json) (`R07`)

---

## 1. Universal `jsonschema.Draft202012Validator` (`4.26.0`) Verification

Using `/opt/pipx/venvs/check-jsonschema/bin/python -B` (`jsonschema 4.26.0`, `Draft202012Validator`):
- **Regeneration Determinism**: Independent execution of `test/dsh/generate.ts` produced SHA-256 `2be46f3fd9c2c7f7d228b8b857312b7c3640a81ef04d2373e77e7a856709b9c8`, **byte-identical** to FIX01 `D06-normalized-fixtures.json` (`byte_identical_to_fix01_d06: true`).
- **Validated Counts (`all_three_schemas_checked: true`)**:
  - Original M03 Fixtures: **`16`** (`native-adapter-fixture.schema.json`, blob `5e3356381964ad9585b523f72e386905184cd3da`)
  - Derived Envelopes: **`34`** (`25` M03 observation envelopes + `8` M02 example envelopes + `1` M02 additional exit envelope; `native-event-envelope.schema.json`, blob `117c0c4999445e0981d1cb17242441eee25f3fa6`)
  - Capability Descriptors: **`1`** (`native-capability-descriptor.schema.json`, blob `dc46504577c76f4af90bad29da3b4b24d3af0300`; `control_decision_observations: 0`)
- **Negative Schema Probes (`3/3` rejected)**:
  - `fixture_bad_version`: rejected (`'0.2.0-experimental.2' is not one of ['0.2.0-experimental.3']`)
  - `envelope_additional_property`: rejected (`Additional properties are not allowed ('extra_forged_key' was unexpected)`)
  - `descriptor_missing_verify_stop`: rejected (`'verify_stop' is a required property`)

---

## 2. FX06 Normalization Audit vs Accepted M03 Source Fixtures

Comparison against M03 `evidence/wf5-bridge/b2-001/m03-001/D04-stop-downstream-fixtures.json` confirmed FIX01 corrected both previously duplicated `obs-2` entries without cross-scope inheritance:

- **`fx06-process-tree-jobs-unknown`**:
  - `obs-1`: `process_tree = "STOPPED"`
  - `obs-2`: `process_tree = "UNKNOWN"`, `background_jobs = "UNKNOWN"`, `observed_scope = "background_jobs"`, `observed_at = 3021`, `evidence_refs = ["fixture:fx06-process-tree-jobs-unknown/obs-2"]`, `source_ref = "fixture:m03:SUPERVISOR"` (`matches_m03_original: true`)
- **`fx06-remote-other-writers`**:
  - `obs-1`: `remote_runs = "ACTIVE"`
  - `obs-2`: `remote_runs = "UNKNOWN"`, `other_writers = "UNKNOWN"`, `observed_scope = "other_writers"`, `observed_at = 3031`, `evidence_refs = ["fixture:fx06-remote-other-writers/obs-2"]`, `source_ref = "fixture:m03:SUPERVISOR"` (`matches_m03_original: true`)

---

## 3. `R07` — Six Stop Scopes, Freshness Overriding Cached `STOP_CONFIRMED`, & `J03` Boundary

`R07` verified synchronously against `Bridge.releaseEvidence` & `SyntheticCore.decideRelease`:
- After obtaining cached `STOP_CONFIRMED`, poisoning **any** of the `6` `STOP_SCOPES` (`instance`, `process_tree`, `background_jobs`, `child_agents`, `remote_runs`, `other_writers`) with `'ACTIVE'` or `'UNKNOWN'` (`12/12` combinations) forces `releaseEvidence() -> null`, `release() -> false`, and holds Core at `HELD`.
- Restoring stopped scopes and injecting `epoch: 'wrong-epoch'` on `runtime.verify_stop` or missing `evidence_ref` likewise blocks release, while legal clean control releases (`legal_complete_control_released: true`).
- **Non-Frozen `J03` Boundary**: Current mock safety enforces fail-closed whenever live stop evidence shows `ACTIVE`/`UNKNOWN` or `epoch` mismatch. Whether an authoritative immutable stop attestation can remain valid on a destroyed transient host, as well as formal revocation rules (`J03`), remains **open and unfrozen**. *(Note: asynchronous/callback interleaving around `verify_stop` and `decideRelease` fails in `R08` / `INT-FIX01-F03`.)*
