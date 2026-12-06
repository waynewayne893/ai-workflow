# D03 — Two-Round Independent Reproduction & Historical Baseline (`WF5-BR-B2-INTEGRATION-AGY-002`)

> **Dimension Verdict: `PASS`**  
> **Machine Results**: [`D03-machine-results.json`](D03-machine-results.json) · **Script**: [`reproduce_two_rounds.sh`](reproduce_two_rounds.sh)

---

## 1. Execution Environment

- **Node.js**: `v22.23.5` (built-in TypeScript type stripping)
- **npm**: `12.2.2`
- **Python**: `3.12.16` (plus `/opt/pipx/venvs/check-jsonschema/bin/python`, `jsonschema 4.26.0`)
- **Git**: `2.56.1`
- **`tsc` TypeScript Compiler (`INT-R04`)**: **UNAVAILABLE / UNVERIFIED** (no `tsc` installed, consistent with no-new-dependency policy)

---

## 2. Two-Round Isolated Patch Rebuild & Full 102-Test Execution

Each round unpacked parent commit `9d0535e02da38b436109c93222adc375872ecf20` into a fresh temporary workspace, applied `D12-source.patch` (`5ec4e819fab938ca597b6dfd1c7184bd0205256c827209147e4e5ed97f94bafb`), verified `diff = 0` vs FIX01 candidate `e9bd2a408e50850526bd40f9fda924367ecb44b4`, regenerated DSH fixtures, ran schema validation, and ran the full 102-test suite:

| Round | UTC Window | Exit Codes (gen / schema / suite) | Tests Passed | Regenerated Fixtures SHA-256 (vs Candidate `D06`) | Stderr Bytes | TAP SHA-256 |
| --- | --- | --- | --- | --- | --- | --- |
| **Round 1** | `2026-12-06T16:11:09Z` – `16:11:31Z` | `0 / 0 / 0` | `102 / 102` (`42 + 25 + 21 + 14`) | `2be46f3fd9c2c7f7d228b8b857312b7c3640a81ef04d2373e77e7a856709b9c8` (exact match) | `0` | Capture verified |
| **Round 2** | `2026-12-06T16:11:31Z` – `16:11:53Z` | `0 / 0 / 0` | `102 / 102` (`42 + 25 + 21 + 14`) | `2be46f3fd9c2c7f7d228b8b857312b7c3640a81ef04d2373e77e7a856709b9c8` (exact match) | `0` | Exact match vs R1 |

- **Machine Assertions**: `rounds_match_exactly = true`, `matches_fix01_test_list = true`.
- **Suite Breakdown per Round (`102` tests)**: `b2_original = 42`, `b2_fix01 = 25`, `integration_original = 21`, `integration_fix01 = 14`.
- **Aggregate `67` Check Metrics**: `start_request_count = 61`, `created_instance_count = 53`, `side_effect_count = 53`, `blocked_operation_count = 113`, `journal_recovery_count = 9`, `max_concurrent_instances = 1`; `ifix_evidence_count = 31`.

---

## 3. Historical Unmodified AGY-001 12-Probe Baseline & Diagnostic Run

- **Historical Old Candidate `7dee54ff4b84439b08dc3c89699f862cef24a15c` (`B01`–`B12`)**: Exit `0`, **`12/12 PASS`** — independently re-confirmed all prior `AGY-001` defect-reproducing probes pass on the unfixed candidate (meaning defects `DEFECT-1`..`4` existed pre-FIX01).
- **Diagnostic Run of Unmodified `AGY-001` 12 Probes on FIX01 `e9bd2a408e50850526bd40f9fda924367ecb44b4`**: Exit `1`, **`5 PASS / 7 FAIL`** (`B01`, `B06`, `B08`, `B09`, `B11` pass; `B02`–`B05`, `B07`, `B10`, `B12` fail because FIX01 closed the narrow old defect/fixture behaviors that those defect-reproducing assertions checked). Full replacement boundary coverage is provided in [D08](../D08-boundary-tests/D08-independent-boundary-report.md).
