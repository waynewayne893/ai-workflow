# D07 — Exception Handling, Protection Handoff & Exact Recovery (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX05` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Test Suite**: [test_fix05.py](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/test_fix05.py) (`14/14 PASS` across Round 1 & Round 2)
> **Structured JSON**: [D07-fix05-focused-results.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D07-fix05-focused-results.json)

---

## 1. FIX05 专项自测覆盖矩阵 (`test_F05_01`–`test_F05_14` 对应 T01–T14)

| 用例 | 对应验收点 | 验证要点与实测指标 (`calls / total_calls`, `max_active_sampled`) |
| --- | --- | --- |
| `F05_01` | `T01` (`reconcile_external`) | 在 `FakeStarter.observe` 返回 `RUNNING` 且 `AtomicState._block` 暂存 `ACTIVE_AFTER_STOP_CONFLICT` 后抛 `RuntimeError`，SQLite 回滚、`_active_evidence` 清空、`RuntimeError` 传播、`(grant, obs)` 移交 `_unconfirmed_evidence`、锁释放、`release` 拒 (`"needs reconciliation"`)、零后继认领 (`1/1, max_active=1`)。 |
| `F05_02` | `T02` (`cancel`) | `cancel` 触发 `RUNNING` 观察并在 `AtomicState._block` 抛 `RuntimeError` 回滚；`_unconfirmed_evidence` 保留、并发/后续 `release` 与后继认领被阻断，Fake 保持 `(1, 1)` (`1/1, max_active=1`)。 |
| `F05_03` | `T03` (`record_event`) | 矛盾终态 `FAILED` 在 `AtomicState._block` 暂存 `CROSS_SOURCE_TERMINAL_CONFLICT` 后抛 `RuntimeError` 回滚；`(grant, ev)` 留在 `_unconfirmed_evidence`，阻断释放与后继 (`1/1, max_active=1`)。 |
| `F05_04` | `T04` (取证前控制) | `FakeStarter.observe` 抛 `ValueError`、`FakeStarter.cancel` 抛 `RuntimeError`、`_begin_evidence` 在释放后抛 `Denied` (`0` Fake 调用)、以及 `record_event` 前置 `ValueError` 校验失败：四路均清理 `token`、保持 `_unconfirmed_evidence` 为空并维持合法释放能力 (`1/3, max_active=1`)。 |
| `F05_05` | `T05` (取证后进持久前中断) | 全部四条入口（`reconcile_external`、`cancel`、`record_event`、`start`）在已取得证据后、进入 `_persist_evidence` 前抛 `RuntimeError`；外层 `finally: _end_evidence(token, unresolved=...)` 均原子接手保护并拒释放与后继 (`1/4, max_active=1`)。 |
| `F05_06` | `T06` (冲突处理异常后精确恢复) | 证明随后返回的干净 `STOP_CONFIRMED` 观察**不能**洗白或清除先前未决的 `RUNNING` 冲突项；唯有精确同 `(grant, evidence)` 重试后方才持久写入冲突 (`blocked=1`) 并清除内存未决键 (`1/2, max_active=1`)。 |
| `F05_07` | `T07` (清洁证据异常恢复与活性) | 干净 `STOP_CONFIRMED` 观察与 `SUCCEEDED` 事件发生 `RuntimeError` 时阻断释放；故障解除后精确重试各自返回 `MATCHED`/`APPLIED`，随后合法释放并认领、启动、完成、释放后继 `dispatch-2` (`2/2, max_active=1`)。 |
| `F05_08` | `T08` (同 Grant 多未决证据隔离) | 同一 `grant` 上同时累积 3 项不同未决证据（`RUNNING` `_block` `RuntimeError`、事件 `ev1` `_block` `RuntimeError`、事件 `ev2` `StoreUnavailable`）；逐项重试仅消除对应键，前两项恢复期间第 3 项仍阻止释放，全部清完后 SQLite `blocked=1` 继续阻断 (`1/1, max_active=1`)。 |
| `F05_09` | `T09` (`CommitUnknown` 与提交后异常) | 验证冲突落盘后抛 `CommitUnknown`、冲突落盘后返回前抛 `RuntimeError`、以及干净证明落盘后抛 `CommitUnknown`；未做任何假设前先阻断释放，精确重试幂等重读 `DUPLICATE`/`MATCHED` 后恢复真实 DB 状态 (`1/2, max_active=1`)。 |
| `F05_10` | `T10` (多线程屏障零空窗交接) | 在 `StoreUnavailable`、`_block` `RuntimeError` 与进持久前 `RuntimeError` 三种故障下，以线程屏障卡住 `_end_evidence` 获取锁前时刻并与并发 `release` 竞跑，验证零空窗：`release` 在交接前后 100% `Denied`，绝不返回 `RETURNED` (`1/4, max_active=1`)。 |
| `F05_11` | `T11` (`Core.start` 与真 Release-first) | 覆盖 `StartUnknown` (`in_flight`) 不污染未决且可 `drain`+`release`；`before_submit` 拦截 (`calls=1, launches=0`)；`submit` 返回观察后 `store._observe` `RuntimeError` 保留保护直至精确 `reconcile_external`；已写入 `RUN_BINDING_CONFLICT` 后 `StartUnknown` 清空在途且靠 SQLite `blocked=1` 拒释放；以及真 release-first (`0` 次 `observe/cancel` 调用) (`2/6, max_active=1`)。 |
| `F05_12` | `T12` (旧 Grant / 错实例 / 跨任务 / 多 Token) | 验证 `grant_A` 未决+在途不阻塞无关任务 `grant_B` (`pool="shared"`) 释放；旧 `grant_1` 与错误实例事件 `Event(grant_2, run-1, ...)` 失败后受限于对应绑定并可由重试产生 `STALE_EVENT`/`STALE_INSTANCE` (`"STALE"`) 证明不适用后合法释放 (`3/3, max_active=1`)。 |
| `F05_13` | `T13` (已完成处置与清理) | 验证 `APPLIED`、`DUPLICATE`、`IGNORED`（乱序 `RUNNING`）、`MATCHED`、`STALE` 均完整释放 `token` 与锁、不残留任何 `_unconfirmed_evidence` (`1/1, max_active=1`)。 |
| `F05_14` | `T14` (并发混合故障与释放屏障压测) | 6 轮 × 5 线程 (`reconcile_external`、`cancel`、`record_event`、`fence`、`release`) 交替向 `AtomicState._block` 注入 `RuntimeError`：零死锁、零超时、零未捕获线程异常、零泄漏 `token`，反证已取得时绝不发生 `RELEASED` (`1/7, max_active=1`)。 |

---

## 2. 保护交接与锁序保证总结

- `Core._end_evidence(token, *, unresolved=None)` 与 `Core._persist_evidence` 在同一 `with self._evidence_lock:` 内执行增删，保持严格 DAG：`_permit_lock`（叶）以及 `_evidence_lock -> AtomicState._transaction`（绝不跨越外部 `FakeStarter` 持锁）。
- 全部 14 项自测跨 `34` 个已用 `FakeStarter` 对象实现进程实测 `submit=38 / created=36`、受控峰值 `max_active_per_fake=1` 与 `max_active_per_task_per_fake=1`。
