# D00 — WF5-CORE-G0-003-A-AGY-002 Independent Regression Verification Report

- **Human Authorization**: `WF5-DEC-20261206-006` (`APPROVED / ACTIVE`, `R2 — SCOPED INDEPENDENT ENGINEERING VERIFICATION AND BRANCH DELIVERY`)
- **Reviewed Candidate**: `a51aa63165a86c26e1b4c079e9cc9647b130c199` (`fix/wf5-core-g0-003-a-fix02`, Tree `4b492056b76ee33660fc8acd7deb54f5c4b83fd6`, Parent `523cd95a70ef00165f8b64bdb55cb17209cfdf95`)
- **Overall Engineering Review Verdict**: **`REQUEST CHANGES`**
- **DB-02 Summary**: `execution = succeeded` · `review = failed` (`REQUEST CHANGES`) · `acceptance = pending` · `delivery = blocked` (`DELIVERY BLOCKED`, `remote_push_count = 0`)
- **Stop Point**: **`REQUEST CHANGES` / `DELIVERY BLOCKED`**

---

## Executive Synthesis

1. **Sequential Cross-Source Fixes (`FIX02-R01`, `R02`, `R04`) Verified Closed**:
   - **D01–D04**: `a51aa631` matches every fixed commit/tree/manifest (`49/49`, `10/10`, `FIX02.patch` `44/44` byte-identical) and preserves `test_atomic_state.py` (`bf778f8d...`, 50/50 tests + `N01/N02`). Two independent rounds ran **68/68 PASS** (`50: 35/31`, `18: 20/20`, `55/51` total). Replaying unmodified AGY-001 28 scenarios shows exact flip of `D05-02/03/04` & `D06-C2` from erroneous release to safe block/suspension.
   - **D05–D07**: Bidirectional cross-source terminal contradictions, reverse arrival, sticky conflicts, bypass attempts, incomplete stops (`STOP_EVIDENCE_UNCERTAIN`), credible active `RUNNING` after stop (`ACTIVE_AFTER_STOP_CONFLICT`), and SQLite trigger rollback durability all passed direct SQLite verification (`D05-D07` 16/16 cases ok).
2. **One Blocking Concurrency Defect (`CORE-REV2-F01` — `AGY2-P01` & `AGY2-P02 Order A`)**:
   - Deterministic `threading.Event` tests proved that in `mock.py:273-309`, `Core._persist_evidence` performs SQLite write outside `_evidence_lock` and `Core.release` releases `_evidence_lock` at line 308 before invoking `state._release()` at line 309.
   - Consequently, even when the **same `Core` instance** explicitly catches a failed SQLite counterevidence write (`StoreUnavailable`) and registers `unconfirmed=1` in `_unconfirmed_evidence` **before** `state._release()` runs (`AGY2-P02 Order A`), `release()` still commits **`RELEASED`** and allows successor `Attempt 2` to launch unauthorized **`run-2` (`calls=2, launches=2`)**.
   - Directly hits Section 13's blocking criterion (*"同一 Core 已明确知道证据写入失败，仍因可复现竞争路径错误释放"*) and warrants a targeted **FIX03** lock-serialization fix (without rewriting the whole prototype).
3. **Delivery Governance Gate Triggered (`DELIVERY BLOCKED`)**:
   - Per Section 18, live read-only GitHub API checks still return **HTTP 403** on `rules/branches/...`, `rulesets`, `webhooks`, `check-suites`, and `check-runs`, while repository `cursor` and `claude` push listeners exist and cannot be ruled out. Push was halted cleanly (`remote_push_count = 0`); the full local candidate commit is staged cleanly in `$WORK/repo-delivery` on branch `review/wf5-core-g0-003-a-agy-002`.

---

## Deliverable Index (`evidence/wf5-core/g0-003-a/agy-002/`)

- [D00-independent-review-report.md](./D00-independent-review-report.md)
- [D01-fixed-inputs-and-integrity.md](./D01-fixed-inputs-and-integrity.md) · [D01-integrity-results.json](./D01-integrity-results.json)
- [D02-original-50-preservation.md](./D02-original-50-preservation.md) · [D02-original-50-preservation.json](./D02-original-50-preservation.json)
- [D03-repro-summary.md](./D03-independent-reproduction/D03-repro-summary.md) · [D03-machine-results.json](./D03-independent-reproduction/D03-machine-results.json) · [repro-1/2 stdout/stderr/meta](./D03-independent-reproduction/repro-1.stdout.txt)
- [D04-replay-summary.md](./D04-original-28-scenario-replay/D04-replay-summary.md) · [replay_wrapper.py](./D04-original-28-scenario-replay/replay_wrapper.py) · [before-after-28-comparison.json](./D04-original-28-scenario-replay/before-after-28-comparison.json)
- [D05-terminal-consistency-review.md](./D05-terminal-consistency-review.md) · [D06-stop-evidence-review.md](./D06-stop-evidence-review.md) · [D07-transaction-and-persistence-review.md](./D07-transaction-and-persistence-review.md) · [verify_d05_d07.py](./D05-D07-regression-suite/verify_d05_d07.py) · [d05_d07_results.json](./D05-D07-regression-suite/d05_d07_results.json)
- [D08-same-core-concurrency.md](./D08-same-core-concurrency/D08-same-core-concurrency.md) · [test_agy2_p01_p02.py](./D08-same-core-concurrency/test_agy2_p01_p02.py) · [p01_p02_results.json](./D08-same-core-concurrency/p01_p02_results.json)
- [D09-boundary-characterization.md](./D09-boundary-characterization/D09-boundary-characterization.md) · [test_agy2_p03_p05.py](./D09-boundary-characterization/test_agy2_p03_p05.py) · [p03_p05_results.json](./D09-boundary-characterization/p03_p05_results.json)
- [D10-findings-and-scope-classification.md](./D10-findings-and-scope-classification.md)
- [D11-at01-at06-and-g004-impact.md](./D11-at01-at06-and-g004-impact.md)
- [D12-resource-and-delivery-governance.md](./D12-resource-and-delivery-governance.md) · [delivery-preflight-api-snapshot.txt](./delivery-preflight-api-snapshot.txt)
- [D13-independent-review-decision.md](./D13-independent-review-decision.md)
- [D14-db02-review-receipt.json](./D14-db02-review-receipt.json) · [SHA256SUMS](./SHA256SUMS)
