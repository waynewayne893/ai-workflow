# D04 — Baseline & Before/After Focus Matrix (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX04` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Probe Used**: Unmodified `REVIEW-003/verify_same_core.py` (`6f96981429eccca6649f08ba0abd6b36a9530f78:evidence/wf5-core/g0-003-a/review-003/verify_same_core.py`)
> **Before Logs**: `baseline/before-verify-same-core.*` · **After Logs**: `historical-replays/after-verify-same-core*.*`

---

## 1. 套件规模对比（FIX03 改动前 vs FIX04 改动后）

| 指标 | Before (`5b2ff178...` 隔离复现) | After (FIX04 隔离两轮) |
| --- | --- | --- |
| 测试总数 / 通过 / 失败 | `76 / 76 / 0` (`exit=0`) | `88 / 88 / 0` (`exit=0`, Round 1 & Round 2 一致) |
| 构成 | 原 `50` + FIX02 `18` + FIX03 `8` | 原 `50` + FIX02 `18` + FIX03 `8` + FIX04 `12` |
| 受保护 68 项与 FIX02 对照 | — | `68 / 68` 完全一致 ([D05-protected-68-check.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/D05-protected-68-check.json)) |

---

## 2. `verify_same_core.py` Before vs After 逐项对比矩阵

未修改的独立探针 `verify_same_core.py` 在隔离 FIX04 上连续运行两轮（`after-verify-same-core` 与 `after-verify-same-core-repeat`），均返回 `exit=0`，结果逐项对比如下：

| 探针用例 ID | Before (`FIX03 5b2ff178...`) | After Round 1 & Round 2 (`FIX04`) | 判定 |
| --- | --- | --- | --- |
| `R03-T06-ACQUIRED` (`CORE-REV3-F01`) | `release=RETURNED`, `evidence=Denied("stale, missing or inactive grant")`, `final.owner=RELEASED`, `blocked=0`, `bounded_safety_assertion="FAIL"` | `release=Denied("an evidence operation is in progress before release")`, `evidence=CONFLICT`, `final.owner=RELEASE_PENDING`, `blocked=1`, `ACTIVE_AFTER_STOP_CONFLICT` 入账, `bounded_safety_assertion="NOT_REPRODUCED"` | **已修复 / CLOSED** |
| `CONTROL-RELEASE-FIRST` | `release=RETURNED`, `observe_calls=0`, `evidence=Denied`, `final.owner=RELEASED`, `blocked=0` | `release=RETURNED`, `observe_calls=0`, `evidence=Denied`, `final.owner=RELEASED`, `blocked=0` | **保持一致 (PASS)** |
| `CONTROL-EVIDENCE-FIRST` | `evidence=CONFLICT`, `release=Denied("release lacks a Core decision or complete reconciled evidence")`, `observe_calls=1`, `final.owner=RELEASE_PENDING`, `blocked=1` | `evidence=CONFLICT`, `release=Denied("release lacks a Core decision or complete reconciled evidence")`, `observe_calls=1`, `final.owner=RELEASE_PENDING`, `blocked=1` | **保持一致 (PASS)** |
| `AGY2-P01-INDEPENDENT` | `evidence=StoreUnavailable("review-rollback")`, `release=Denied("an evidence write needs reconciliation before release")` | `evidence=StoreUnavailable("review-rollback")`, `release=Denied("an evidence write needs reconciliation before release")` | **保持一致 (PASS)** |
| `AGY2-P02-ORDERING` | `trace=["release_committed", "evidence_entered_store"]`, `release=RETURNED`, `evidence=STALE`, `final.owner=RELEASED`, `unconfirmed=0` | `trace=["release_committed", "evidence_entered_store"]`, `release=RETURNED`, `evidence=STALE`, `final.owner=RELEASED`, `unconfirmed=0` | **保持一致 (PASS)** |
| `NONSTORAGE-EXCEPTION` | `evidence=ValueError`, `unconfirmed=0`, `release=RETURNED`, `final.owner=RELEASED`, `blocked=0` | `evidence=ValueError`, `unconfirmed=0`, `release=RETURNED`, `final.owner=RELEASED`, `blocked=0` | **保持一致 (PASS)** |

结论：同一 `Core` 内 `FakeStarter.observe` 已取得 `RUNNING` 反证、尚未进入 `_persist_evidence` 的窗口不再允许并发 `Core.release()` 依据旧快照越权释放；同时合法 `CONTROL-RELEASE-FIRST`、`CONTROL-EVIDENCE-FIRST`、`AGY2-P01`、`AGY2-P02` 与 `NONSTORAGE-EXCEPTION` 均保持零退化。
