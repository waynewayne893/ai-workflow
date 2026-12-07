# D08 — Historical Compatibility & Actual C6 Instance Measurements (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX05` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Replay Runner**: [run_historical_replays.py](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/scripts/run_historical_replays.py)
> **Logs & Results**: `evidence/wf5-core/g0-003-a/fix05/historical-replays/`

---

## 1. 未修改历史测试脚本回放总览 (`C4`)

| 历史基线 | 固定源码与 Commit | 退出状态与运行结果 | 与阶段 C4 要求的语义区分说明 |
| --- | --- | --- | --- |
| **`REVIEW-004/verify-lifecycle.py`**（两轮） | `5d8500a8...` | **`exit=0` × 2** (`9/9`) | 两轮一致。原三个故障路径 `C04-after-admission-{reconcile,cancel,event}` 全部由 FIX04 的 `bounded_safety="FAIL"` 变为 **`"HELD"`** (`release=Denied("needs reconciliation")`, `successor=None`, `fake_final=[1, 1]`)；`C04-before-acquisition-control`、`C01`、`C02`、`C04-C07`、`C05`、`C06` 均 100% 保留。 |
| **`REVIEW-003/verify_same_core.py`（原版直跑）** | `6f969814...` | `exit=1` (`after-review003-raw.*`) | 按阶段 C4 要求保留原始日志并区分失效断言：该旧脚本在 `nonstorage_exception` 第 211 行向**已接纳的矛盾终态事件 (`FAILED@2`)** 注入 `ValueError` 后仍断言 `after["unconfirmed"] == 0` 并预期 `release` 直接返回 `RELEASED` —— **这正是 `REVIEW004-F01` 禁止的不安全行为**。 |
| **`REVIEW-003` 语义伴生脚本** ([verify_review003_semantics_on_fix05.py](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/scripts/verify_review003_semantics_on_fix05.py)) | 导入上述 `verify_same_core.py` 前 5 个场景 + 分离式异常对照 | **`exit=0`** (`7/7`, `after-review003-semantics.*`) | `R03-T06-ACQUIRED` = `NOT_REPRODUCED`、`CONTROL-RELEASE-FIRST` = `RETURNED (observe_calls=0)`、`CONTROL-EVIDENCE-FIRST`、`AGY2-P01-INDEPENDENT`、`AGY2-P02-ORDERING` 全部通过；同时拆分为两路证明：取证后异常保留 `unconfirmed=1` 且精确重试写入 `blocked=1`，取证前 `ValueError` 保留 `unconfirmed=0` 且合法放行 `RELEASED`。 |
| **`AGY-001` 28 组场景** | `04ec695f...` | **`exit=0`** (`28/28`) | 仅重定位 `CE_TARGET`/`OUT` 路径全局；归一化摘要与 FIX02 (`a51aa631...`) **`28 / 28` 完全一致**；`D05-02/03/04` 保持 `RELEASE_PENDING`、`blocked=1`、`calls/instances=(1, 1)`；`D06-C2` 全部 `release_ok=false`。 |
| **`AGY-002 D05–D07`（16 项）** | `2437fdaa...` | **`exit=0`** (`16/16`) | 仅重定位 `TARGET_DIR`/`SUITE_OUT`；全部 16 项深测通过，包含 SQLite 触发器与独立子进程重启 (`D07-6`) 及 `D06-SPLIT-EDGE` 既有边界特征记录。 |
| **`AGY-002 P03–P05`（3 项）** | `2437fdaa...` | **`exit=0`** (`3/3`) | `AGY2-P03`、`AGY2-P04`、`AGY2-P05` 既定边界特征保持不变，后继无污染。 |

注：早期 AGY-002 的 `test_agy2_p01_p02.py` 双向互等白盒钩子与互斥 `_evidence_lock` 不兼容说明沿用 FIX03/FIX04（其相同 P01/P02 保护由 `verify_same_core.py`、`test_fix03` 与 `test_fix04` 独立验证）。回放结束后隔离目标文件哈希均未变动。

---

## 2. 全量 C6 实例实测明细汇总

跨两轮全套 `102` 项测试（[instance-measurement-round-1.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D06-two-round-regression/instance-measurement-round-1.json) 与 Round 2 完全相同）：

| 实测指标 | 观测数值 |
| --- | ---: |
| `Fake submit`（全套 102 项累计） | `150` |
| 实际创建合成实例 (`_start` 累计) | `143` |
| 构造 `FakeStarter` 对象总数 (`__init__`) | `160` |
| 被调用或参与创建的 `Fake` 对象总数 | `136` |
| 实际创建 / 结束采样数 (`creation / finish`) | `143 / 111` |
| 受控正交测试单 Fake 活动实例峰值 (`max_active_per_fake`) | `1` |
| 受控正交测试单 Fake 同任务活动峰值 (`max_active_per_task_per_fake`) | `1` |
| `N02` 原有负向对照两个峰值 (`test_N02...double_starts`) | `2 / 2` |

`N02` 负向对照仍能准确检出无消费防护下的双启动峰值 `2 / 2`，证明本测量脚本具备峰值异常检出能力；同时受控路径的 `1 / 1` 严格代表同一合成 Fake 内单进程局部不变量，不作为全局分布式并发展开宣称。
