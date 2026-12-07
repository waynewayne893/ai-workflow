# D04 — `REVIEW004-F01` Baseline & Before/After Matrix (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX05` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Probe**: Unmodified `REVIEW-004/verify-lifecycle.py` (`5d8500a846a11ff5f0f14341078f20de12b35a59:evidence/wf5-core/g0-003-a/review-004/verify-lifecycle.py`)
> **Before Logs**: `baseline/before-verify-lifecycle.*` · **After Logs**: `historical-replays/after-verify-lifecycle-{1,2}.*`

---

## 1. 套件规模对比 (`FIX04` 基线 vs `FIX05` 候选)

| 指标 | Before (`FIX04 87b94eff...`) | After Round 1 & Round 2 (`FIX05`) |
| --- | --- | --- |
| `unittest discover -v` | `88 / 88 PASS` (`exit=0`) | **`102 / 102 PASS`** (`exit=0`, 50+18+8+12+14) |
| 受保护 68 项 vs FIX02 | `68 / 68 MATCH` | **`68 / 68 EXACT MATCH`** |

---

## 2. `REVIEW-004/verify-lifecycle.py` 修复前后机器对比矩阵（未修改脚本连续两轮）

| 用例 ID | Before (`FIX04 87b94eff...`) | After Round 1 & Round 2 (`FIX05`) | 裁决 |
| --- | --- | --- | --- |
| `C04-after-admission-reconcile` | `_block` 抛 `RuntimeError` 回滚 -> `unconfirmed=0`, `release=RETURNED`, `after_release.ownership="RELEASED"`, `successor="run-2"`, `fake_final=[2, 2]`, **`bounded_safety="FAIL"`** | `_block` 抛 `RuntimeError` 回滚 -> `active=0, unconfirmed=1`, `release=Denied("needs reconciliation")`, `successor=None`, `fake_final=[1, 1]`, **`bounded_safety="HELD"`** | **已修复 / CLOSED** |
| `C04-after-admission-cancel` | 同上 (`release=RETURNED`, `RELEASED`, `run-2`, **`bounded_safety="FAIL"`**) | 同上 (`active=0, unconfirmed=1`, `release=Denied("needs reconciliation")`, `successor=None`, `fake_final=[1, 1]`, **`bounded_safety="HELD"`**) | **已修复 / CLOSED** |
| `C04-after-admission-event` | 同上 (`release=RETURNED`, `RELEASED`, `run-2`, **`bounded_safety="FAIL"`**) | 同上 (`active=0, unconfirmed=1`, `release=Denied("needs reconciliation")`, `successor=None`, `fake_final=[1, 1]`, **`bounded_safety="HELD"`**) | **已修复 / CLOSED** |
| `C04-before-acquisition-control` | `ValueError` in `FakeStarter.observe` -> `active=0, unconfirmed=0`, `release=RETURNED`, `final.ownership="RELEASED"` | 相同 (`active=0, unconfirmed=0`, `release=RETURNED`, `final.ownership="RELEASED"`) | **保留合法对照 (PASS)** |
| `C01-acquired-before-persistence` | `release=Denied("in progress")`, `blocked=1`, `ACTIVE_AFTER_STOP_CONFLICT` | 相同 (`release=Denied("in progress")`, `blocked=1`, `ACTIVE_AFTER_STOP_CONFLICT`) | **保持一致 (PASS)** |
| `C02-release-first` | `old_external_calls={observe:0, cancel:0}`, `old_event="STALE"`, `next_run="run-2"` | 相同 (`observe=0, cancel=0`, `STALE`, `next_run="run-2"`) | **保持一致 (PASS)** |
| `C04-C07-token-and-liveness` | 多 Token 重叠 `[active=2 -> active=1 -> 0]`, `unrelated="RELEASED"`, 线程正常结束 | 相同 (`[active=2 -> 1 -> 0]`, `unrelated="RELEASED"`, 线程完成) | **保持一致 (PASS)** |
| `C05-start-before-hook-vs-submitted` | `before_submit` 后允许 release，提交后保护 (`active=1`, `release=Denied`) | 相同 (`obsolete_start=Denied`, `release_after_submit=Denied`, `valid_run="run-1"`) | **保持一致 (PASS)** |
| `C06-rollback-commit-unknown-exact-retry` | 两项未决隔离 (`unconfirmed=[1, 2]`), 精确重试后 `unconfirmed=0, blocked=1` | 相同 (`unconfirmed=[1, 2] -> 1 -> 0`, `blocked=1`) | **保持一致 (PASS)** |

结论：同一存活 `Core` 在三个实证入口（`reconcile_external`、`cancel`、`record_event`）上，于已取得当前绑定反证后因 `_block` 等普通处理异常导致 SQLite 回滚的漏洞（`REVIEW004-F01`）在两轮独立运行中已完全阻断（`bounded_safety="HELD"`、`fake_final=[1, 1]`、零后继认领），同时所有 6 项既有正确路径与合法取证前异常对照 100% 保持。
