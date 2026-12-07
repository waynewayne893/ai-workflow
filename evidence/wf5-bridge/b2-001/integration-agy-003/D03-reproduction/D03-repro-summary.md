# D03 · Two-Round Independent Reproduction & Historical Baseline Verification

- **Reproduction Runner**: [reproduce_two_rounds.sh](reproduce_two_rounds.sh)
- **Verification Script**: [verify_repro_and_preservation.py](../scripts/verify_repro_and_preservation.py)
- **Machine Output**: [D03-machine-results.json](D03-machine-results.json)
- **Verdict**: **`PASS WITH NOTES`** (`115/115` in both isolated rounds; `tsc` remains `UNVERIFIED` because `tsc` is absent, while manual inspection found static `TS2554` error `INT-FIX02-F06`)

## 1. Environment & Isolation

- **Node.js**: `v22.23.5` (TypeScript stripping enabled; executed directly via `node --test --test-concurrency=1 --test-reporter=tap`)
- **Python / Schema Engine**: Python `3.12.16` + `/opt/pipx/venvs/check-jsonschema/bin/python` (`jsonschema 4.26.0`, `Draft202012Validator`)
- **TypeScript Compiler (`tsc`)**: **`UNVERIFIED (not available)`** — not installed per Section 15 constraint.
- **Isolation**: Each round freshly unpacked `a5f7b3d25480e2979d16d7b9171f6ec89f57faf7` via `git archive`, applied `D12-source.patch` (`04951b6d...`), confirmed `diff -ruN` vs `b8dbdf25` = `0`, and used an isolated `TMPDIR`.

## 2. Two-Round Suite Results (`b8dbdf25` Rebuilt)

| Metric | Round 1 | Round 2 |
| --- | --- | --- |
| Total tests | **115 / 115 PASS** (0 fail, 0 skipped, 0 cancelled) | **115 / 115 PASS** (0 fail, 0 skipped, 0 cancelled) |
| Suite breakdown | `42` B2 + `25` B2 FIX01 + `21` Integration + `14` Integration FIX01 + `13` Integration FIX02 | `42` B2 + `25` B2 FIX01 + `21` Integration + `14` Integration FIX01 + `13` Integration FIX02 |
| Raw TAP SHA-256 | `ddb6c960cb3c0f6c...` ([round-1/suite.tap](round-1/suite.tap)) | `5962a0ac63adad5c...` ([round-2/suite.tap](round-2/suite.tap)) |
| `generate.ts` SHA-256 | `2be46f3fd9c2c7f7d228b8b857312b7c3640a81ef04d2373e77e7a856709b9c8` | `2be46f3fd9c2c7f7d228b8b857312b7c3640a81ef04d2373e77e7a856709b9c8` |
| Draft 2020-12 Schema & Descriptor | `PASS` (3 schemas, 16 fixtures, 34 envelopes, 1 descriptor) | `PASS` (3 schemas, 16 fixtures, 34 envelopes, 1 descriptor) |
| Semantic Records Equivalence | `65` exact + `2` audit-only + `31` IFIX + `17` FIX02 identical | Identical field-for-field to Round 1 |
| Exit codes (`gen:schema:desc_gen:desc:suite:tsc`) | `0:0:0:0:0:null` | `0:0:0:0:0:null` |
| All stderr logs | 0 bytes | 0 bytes |

## 3. Preserved Historical Counterexample & Baseline Executions

| Historical Suite | Target Commit | Exit Code | Result & Meaning | Raw Evidence |
| --- | --- | --- | --- | --- |
| Parent 102-test baseline | `a5f7b3d2` (FIX01/AGY-002) | `0` | `102 / 102` pass (`67` B2+FIX01 records + `31` `IFIX_EVIDENCE` records captured independently) | [baseline-102-on-parent/original.tap](baseline-102-on-parent/original.tap) |
| **AGY-001 12 counterexamples** | `7dee54ff` (Original Int) | `0` | `12 / 12` defect-reproduction probes pass (`DEFECT-1`, `DEFECT-2`, `DEFECT-3A/B/C`, `DEFECT-4` confirmed) | [historical-agy001-on-original/boundary.tap](historical-agy001-on-original/boundary.tap) |
| **AGY-002 10 counterexamples** | `e9bd2a40` (FIX01) | `0` | `10 / 10` probes pass (`INT-FIX01-F01`..`F04` confirmed on FIX01) | [historical-agy002-on-fix01/independent.tap](historical-agy002-on-fix01/independent.tap) |
| AGY-002 10 raw probes (diagnostic) | `b8dbdf25` (FIX02) | `1` | `4` pass / `6` fail verbatim (`R04/R05/R06/R08/R09/R10` old defect predicates fail where FIX02 changed behavior) | [historical-agy002-raw-on-fix02/independent.tap](historical-agy002-raw-on-fix02/independent.tap) |
| AGY-001 12 safety assertions | `b8dbdf25` (FIX02 rebuilt) | `0` | `12 / 12` **safe outcomes pass** on FIX02 | [agy001-safety.tap](../D08-boundary-tests/agy001-safety.tap) |
| AGY-002 10 safety assertions | `b8dbdf25` (FIX02 rebuilt) | `0` | `10 / 10` **safe outcomes pass** on FIX02 | [agy002-safety.tap](../D08-boundary-tests/agy002-safety.tap) |
