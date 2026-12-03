# GB-R01 / GB-R02 evidence delivery

This directory is an evidence handoff for Codex review. It does not change the frozen architecture, and it does not adopt a budget authority.

The prototype in `src/budget-authority.js` is not adopted and is not production-ready.

## Reviewed baseline

- Repository: `waynewayne893/ai-workflow`
- Reviewed baseline and branch parent: `7e408e244b567d3a819252f8bf730ea6e8aee48e`
- Remote `main` at preflight matched that commit. Ahead/behind count was `0 0`.
- Delivery branch: `evidence/grok-build/gb-r02`
- Existing architecture files are not modified by this commit.

## Artifact inventory

Original bytes were copied. New files in this commit are this README, `MISSING-EVIDENCE.md`, and `SHA256SUMS.txt`.

| Path | Role |
| --- | --- |
| `handoff/GROK_BUILD_GB_R01_REPORT.md` | GB-R01 report |
| `handoff/GB-R01-PRESERVED-SHA256.txt` | Hashes of the GB-R01 artifact set, including files withheld from git |
| `handoff/GB-R01-cache-summary.md` | Short GB-R01 research summary. It is not original test evidence. |
| `handoff/gb-r01-evidence/protocol-results.json` | Amended GB-R01 protocol results. The first T1 assertion in this file is marked invalid. |
| `handoff/gb-r01-evidence/t1-rerun.json` | Authoritative GB-R01 unsynchronized race rerun |
| `handoff/gb-r01-evidence/t11-sticky-denial.json` | GB-R01 sticky-denial result |
| `handoff/gb-r01-evidence/*.sqlite` | Local SQLite files produced by those GB-R01 checks |
| `GROK_BUILD_GB_R02_REPORT.md` | GB-R02 report |
| `src/budget-authority.js` | Disposable local Durable Object prototype |
| `test/run-tests.mjs` | Local workerd test runner |
| `logs/runtime-tests.jsonl` | Authoritative GB-R02 runtime log |
| `logs/runtime-tests-run1.jsonl` | Earlier incomplete run |
| `REPRODUCTION.md` | Original reproduction note |
| `reproduce.sh` | Original reproduction script. It reads `/opt/cursor/artifacts/gb-r02/` and was not rewritten. |
| `EVIDENCE-MANIFEST.txt` | Original GB-R02 artifact-store manifest. It also hashes files that are not in git. |
| `dependencies/package.json` | `npm init` manifest from the isolated install |
| `dependencies/package-lock.json` | Lockfile from that install |

`dependencies/package.json` has an `npm test` script created by `npm init`. That script is not the verification test. The verification command is `node test/run-tests.mjs`.

## Runtime versions

Recorded from the isolated install that produced the authoritative log:

- Miniflare `4.20260730.0`
- Wrangler `4.170.0`, installed and version-checked, not used to authenticate or deploy
- `workerd --version`: `workerd 2026-07-30`
- npm package `workerd` locked at `1.20260730.1`

Runtime options inside `test/run-tests.mjs`:

- `modules: true`
- `compatibilityDate: "2026-07-01"`
- Durable Object binding `BUDGET` to class `BudgetAuthority` with `useSQLite: true`
- binding `TEST_HOOKS: "1"`
- file persistence under the temporary directory

No Cloudflare account was authenticated and no Worker was deployed.

The string `local-sandbox-not-a-secret` is a disposable fixture in the local prototype and test. It is not a live credential.

## Authoritative test results

`logs/runtime-tests.jsonl` records 18 passed cases and 0 failed cases:

`RT-AUTH`, `RT-INIT`, `RT-STATUS-READONLY`, `RT-LOST-RESPONSE`, `RT-PAYLOAD-MISMATCH`, `RT-COMMIT-ONCE`, `RT-RELEASE-ONCE`, `RT-UNKNOWN-STAYS-RESERVED`, `RT-SAME-KEY-CONCURRENT`, `RT-CONCURRENT-CAP`, `RT-STICKY-DENIAL`, `RT-INVALID-PARAMS`, `RT-SIMULATED-QUOTA`, `RT-ROLLBACK`, `RT-RESTART`, `RT-AUDIT`, `RT-OVERFLOW`, `RT-UNAVAILABLE`.

In that run, concurrent grants stopped at the authorized budget, and `reserved + committed <= authorized_budget` held for the recorded status checks. These are local workerd results.

## Earlier incomplete test run

`logs/runtime-tests-run1.jsonl` is preserved. `RT-ROLLBACK` in that file did not reach the transaction probe: the client sent GET and the object returned 405 `method_not_allowed`. The other 17 cases in that file passed. It is not evidence that rollback failed. The probe was first executed in `logs/runtime-tests.jsonl`.

## Reproduction procedure

Use Node 22. The test file hardcodes `/tmp/gb-r02-sandbox`, so place the committed sources there:

```bash
rm -rf /tmp/gb-r02-sandbox
mkdir -p /tmp/gb-r02-sandbox
cp -a evidence/grok-build/gb-r02/src /tmp/gb-r02-sandbox/src
cp -a evidence/grok-build/gb-r02/test /tmp/gb-r02-sandbox/test
cp evidence/grok-build/gb-r02/dependencies/package.json /tmp/gb-r02-sandbox/package.json
cp evidence/grok-build/gb-r02/dependencies/package-lock.json /tmp/gb-r02-sandbox/package-lock.json
cd /tmp/gb-r02-sandbox
npm ci --no-fund --no-audit
node test/run-tests.mjs
```

`reproduce.sh` remains the original artifact and still expects `/opt/cursor/artifacts/gb-r02/`. Use the procedure above when those artifact paths are absent.

## Known limitations

- The runtime is local workerd, not the Cloudflare production network.
- `RT-SIMULATED-QUOTA` is an application counter.
- `RT-RESTART` restarts the local process with file persistence. It is not a production isolate eviction.
- `RT-UNAVAILABLE` dispatches after local `dispose()`. It is not a production network failure.
- `RT-LOST-RESPONSE` discards a local response object and retries. It is not a dropped production packet.

## Outstanding blockers

- `README.md` in the repository root, line 25, still defers resident services and extra databases. A Durable Object is both. No Architecture Decision Record or exception is in this commit.
- Account plan, Free-plan CPU enforcement, per-object Free storage, and post-2026-12-01 log billing were not verified against an account. Details are in `GROK_BUILD_GB_R02_REPORT.md`.
- This commit does not authorize deployment, production integration, or architecture adoption.

## Explicit statement

The prototype is not adopted and is not production-ready. This branch only delivers evidence for independent inspection.
