# D05 — Protected 68 Tests & `test_fix03.py` Migration Matrix (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX04` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Protected Check Artifact**: [D05-protected-68-check.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/D05-protected-68-check.json)

---

## 1. 受保护 68 项测试与权威源码零变更验证

| 受保护对象 | 基线参考提交 | 文件零字节差异 (`git diff 5b2ff178...`) | 隔离两轮执行结果 |
| --- | --- | --- | --- |
| `prototypes/g0-003-atomic-state-mock/atomic_state.py` | `a51aa631...` / `5b2ff178...` | 0 diff (`sha256: 5959719773d2c63a1cce41c76e2342710615253b82343b0855c9cba6fa57fc46`) | — |
| `prototypes/g0-003-atomic-state-mock/test_atomic_state.py` | `a51aa631...` / `5b2ff178...` | 0 diff (`50/50 PASS`) | 50 项 `FAKE_STARTER` 结构化输出与 `a51aa631...:fix02/test-results.json` **50/50 完全一致** |
| `prototypes/g0-003-atomic-state-mock/test_fix02.py` | `a51aa631...` / `5b2ff178...` | 0 diff (`18/18 PASS`) | 18 项 `FIX02_CASE` JSON 行与 `a51aa631...:fix02/test-results.json` **18/18 完全一致** |
| `prototypes/g0-003-atomic-state-mock/fix01/` | `a51aa631...` / `5b2ff178...` | 0 diff | 完整保留 |
| `docs/v5/shared-contract.md` | Blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` | 0 diff | `0.3.0-draft / NOT FROZEN` |

---

## 2. `test_fix03.py` 逐项修订与 `REVIEW-003` 问题响应矩阵

Human 决策 `WF5-DEC-20261206-012` 第 4 条明确授权“允许必要修订 FIX03 新增测试中的不合理设计假设”。`test_fix03.py` 共保留全部 8 项测试 ID 并完成以下合理性修订：

| 范围 / 用例 | `REVIEW-003` 指出的旧缺陷或假设问题 | `FIX04` 中的精准修订 |
| --- | --- | --- |
| `Fix03Tests.track_fake` / `tearDown` | 原 `self.max_active_observed = 1` 从未实际采样活动实例数；且 `FIX03_CASE` 仅打印 `self.fake` 主 fixture 计数（8 次），未公开嵌套实例累计数（24 次）。 | 引入真实 `track_fake()` 挂钩 `_start`/`finish` 及 `tearDown` 对 `_tracked_fakes` 采样计算 `max_active_sampled` / `active_sample_count` / `active_at_teardown`；同时新增输出 `total_calls`、`total_launches` 与 `tracked_fakes` 与进程实测一致。 |
| `F03_01`、`F03_02`、`F03_03B`、`F03_04`、`F03_05` | 工作线程在调用 `saw_lock.set()`/`t1_probed.set()` 之前使用 `self.assert*`，在 mutation 注入失败时线程提前抛异常破坏握手导致等待超时而非干净断言失败。 | 所有工作线程先将等待状态和锁探针写入结果字典并在 `finally:` 中释放握手 `Signal`，由主线程 `join` 后统一断言。 |
| `F03_03` Part A | 旧测试通过 `FakeStarter.observe` 内等待释放来“允许在释放期间返回 `RUNNING` 后仍提交 `RELEASED`”，这正是 `REVIEW-003` 裁定为 `CORE-REV3-F01` 的错误假设（观察已在释放前取得）。 | 修订为验证 `_begin_evidence` 在进入 `FakeStarter.observe` 前受 `_evidence_lock` 阻塞等待 release 提交：真 release-first 完成后 `reconcile_external` 立即 `Denied`，且 `obs_spy.call_count == 0`、`t1_enter_store_observe` 未发生；Part B 保留 `retry` 持锁串行路径。 |
| `F03_06` | 对压力并发下的竞争窗口缺少“观察返回早于释放提交 vs 释放提交早于观察进入”的显式轨迹校验；清洁分支假设 `release` 总能直接成功。 | 增加线程安全 `trace` 日志精确区分解线性化顺序：若 `release` 胜出，必须 `t2_release_committed` 发生而无 `t1_observe_called` / 晚于 `_release` 才进入 `store._event`；若证据胜出而 `release` 被 fail-closed `Denied`，清洁分支随后按顺序完成最终释放并检查终态。 |
| `F03_07` | 仅凭单线程 `lock_free` 检查宣称无锁环；注释提及 `cancel` 但 `ops` 仅有 4 个未包含 `cancel`；未验证跨任务隔离活性。 | 新增在同一 `Core` 上保持 `self.grant`（`pool="slot"`）暂停于 `FakeStarter.observe`（同时探针验证 `_evidence_lock` 在外部调用期间保持空闲）、并发执行无关任务 `grant_b`（`pool="shared"`）完整对账并释放、随后 5 线程并发屏障真正包含 `reconcile_external`、`record_event`、`cancel`、`fence`、`release`，并追踪 `max_active_sampled <= 1`。 |
| `F03_04B`、`F03_05B`、`F03_08` | 嵌套创建 `FakeStarter()` 实例未被纳入活动采样追踪。 | 所有嵌套 `FakeStarter()` 均经过 `self.track_fake(...)`，全量追踪计数为 `total_calls=25, total_launches=25`，与独立全量计数完全吻合。 |
