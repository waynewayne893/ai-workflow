# D08 · Independent Boundary Tests (`RV05`–`RV10`) & Safety Verification Report

- **Runner**: [run_independent_tests.sh](run_independent_tests.sh)
- **Execution Metadata**: [independent.meta.json](independent.meta.json)
- **Test Suites**:
  1. [independent-fix02-review.test.ts](independent-fix02-review.test.ts) (`T01`–`T08`) -> [independent.tap](independent.tap) · [independent-results.json](independent-results.json)
  2. [agy001-safety-on-fix02.test.ts](agy001-safety-on-fix02.test.ts) (`AGY1-S01`–`S12`) -> [agy001-safety.tap](agy001-safety.tap) · [agy001-safety-results.json](agy001-safety-results.json)
  3. [agy002-safety-on-fix02.test.ts](agy002-safety-on-fix02.test.ts) (`AGY2-S01`–`S10`) -> [agy002-safety.tap](agy002-safety.tap) · [agy002-safety-results.json](agy002-safety-results.json)

## 1. Execution Integrity

- Isolated rebuild from `a5f7b3d25480e2979d16d7b9171f6ec89f57faf7` + `D12-source.patch` verified `diff -ruN` = `0` against `b8dbdf258557c71550dcb134600471b98c91dd7a`.
- Candidate files unchanged before and after all 3 runs (`32 / 32` SHA-256 identical, `candidate_files_unchanged: true`).
- Zero stderr across all 3 suites (`0` bytes in `.stderr` files); Node `v22.23.5`.

## 2. Suite Summaries

| Suite | Tests | Result | Purpose |
| --- | --- | --- | --- |
| `independent-fix02-review.test.ts` | `8 / 8 PASS` | Empirical Boundary Probes | Proves `RV05`–`RV10` and reproduces `INT-FIX02-F01`–`F07` |
| `agy001-safety-on-fix02.test.ts` | `12 / 12 PASS` | Historical AGY-001 Safety | Confirms `DEFECT-1`–`DEFECT-4` stay closed on FIX02 |
| `agy002-safety-on-fix02.test.ts` | `10 / 10 PASS` | Historical AGY-002 Safety | Confirms `INT-FIX01-F01..F04` (`AGY-002` scenarios) pass safe assertions on FIX02 |

## 3. Probe Matrix (`independent-fix02-review.test.ts`)

| Test | Scope Covered | Key Observed Machine Outputs (`independent-results.json`) | Finding? |
| --- | --- | --- | --- |
| **`T01`** | Sec. 5 (`INT-FIX01-F01`, `R03-A/B/C`, generation provenance, legacy undefined submission, `RUNNING` unstarted) | `r03a.reconcile="PENDING_EVIDENCE_UNRESOLVED"`, `gen_ambig.released=false`; **`probe_f03`**: `consume="HISTORY_STALE"`, `reconcile="NOT_STARTED_CONFIRMED"`, `released=true`, `successor_started_without_checkpoint=true` | **`INT-FIX02-F03` (P1)**, `INT-FIX02-F07a` |
| **`T02`** | Sec. 6 (`INT-FIX01-F02`, `RV07` persistence timing, unobserved active window, post-hoc expired `BLOCKED`, active-window supersede) | `persisted_immediately_on_issue_before_window=true`, `eligible_at_111_without_window_observation=false`, `attested_posthoc_expired_persisted_on_issue=true`, `eligible_at_120_after_posthoc_issue=false`, `only_newer_passed_at_107=true` | **`INT-FIX02-F04` (P2)** + `G0-004` policy |
| **`T03`** | Sec. 7 (`RV05` multi-handle revision, nested write, ABA revert, unrelated task re-collection) | `shared_revision=true`, `nested_write_preserved=true`, `aba_revert_still_rejected=true`, `unrelated_task_recollected=true` | `PASS WITH NOTES` |
| **`T04`** | Sec. 7 (`RV06` release witness authenticity, freeze check, plain/clone/cross-Bridge bypass) | `witness_frozen=false`, `probe_f01a/b/c/d` all commit **`RELEASED`** despite pending evidence, conflict, revoked auth, and alt-Bridge Journal | **`INT-FIX02-F01` (P1)** |
| **`T05`** | Sec. 7 (`RV08` post-release on started vs `NOT_STARTED_CONFIRMED`, `entry(..., at)` bug) | `started_post_release.post_release_audit_count=2`; **`probe_f05`**: `audit_count=0`, `source_refs=[null,null]`; **`probe_f06`**: `four_arg_calls=3`, `at=120` != `110` | **`INT-FIX02-F05` (P2)**, **`INT-FIX02-F06` (P2)** |
| **`T06`** | Sec. 8 (`INT-FIX01-F04` pinned registries, deep freeze, transport pairing, new-`Controls` reopen) | `same_controls_rejected=true`, `deep_descriptor_frozen=true`, **`probe_f02`**: `rogue_new_controls_reopen_start_status="RUNNING"`, `rogue_created_instances=1` | **`INT-FIX02-F02` (P1)**, `INT-FIX02-F07b` |
| **`T07`** | Sec. 9 (`RV09` all 7 revocation timings, `replay_used`, ack loss vs `before-write`, post-intake) | `timing4/5.replay_used=false`, `timing6a.replay_used=true`, `timing6b.after_commit=true`, `timing6c.before_write=false`, `timing7`: `reconcile="MATCHED"`, `created_instance_count=1` | `PASS WITH NOTES` |
| **`T08`** | Sec. 10 (`RV10` reopen, faults, conditional reject bytes, symlink alias desync) | `before_write/conditional/after_commit` verified; `probe_f07c.alias_entry_clobbered=true` | `INT-FIX02-F07c` (P3) |
