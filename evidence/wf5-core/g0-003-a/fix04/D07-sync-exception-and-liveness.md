# D07 — Synchronization, Exceptions, Recovery, and Liveness (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX04` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Test Suite**: [test_fix04.py](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/test_fix04.py) (`12/12 PASS` across Round 1 & Round 2)
> **Structured JSON**: [D07-fix04-focused-results.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/D07-fix04-focused-results.json)

---

## 1. FIX04 专项自测矩阵 (`test_T01`–`test_T12`)

| 用例 | 覆盖需求 | 验证点与结果 (`calls / total_calls`, `max_active_sampled`) |
| --- | --- | --- |
| `T01` | `R01 / CORE-REV3-F01` | 在 `FakeStarter.observe` 返回 `RUNNING` 之后且进入 `_persist_evidence` 之前，以及暂停于 `FakeStarter.observe` 内部时，并发 `Core.release()` 均因 `"in progress"` fail-closed 拒绝；`reconcile_external` 返回 `CONFLICT`，`ACTIVE_AFTER_STOP_CONFLICT` 落盘，零后继 (`calls=1, total_calls=2, max_active=1`)。 |
| `T02` | `R01 / R02` | 已取得矛盾终态 (`FAILED`) 与不确定停止 (`STOP_UNKNOWN, closed_and_drained=False`) 在未进 `_persist_evidence` 前均阻断并发 `release`；前者落盘 `CROSS_SOURCE_TERMINAL_CONFLICT` (`blocked=1`)，后者记录 `STOP_EVIDENCE_UNCERTAIN` 并阻断后续释放 (`RELEASE_STOP_EVIDENCE_UNCERTAIN`) (`calls=1, total_calls=2, max_active=1`)。 |
| `T03` | `A02 / R05` | 真 release-first 提交 `RELEASED` 后，并发/后继 `reconcile_external` 与 `cancel` 在 `_begin_evidence` 即拒绝 (`0` 次 `FakeStarter.observe`/`cancel` 调用)，`record_event` 返回 `"STALE"` (`calls=1, total_calls=1, max_active=1`)。 |
| `T04` | `R02` | 顺序 evidence-first 冲突 (`RUNNING`、矛盾 `FAILED`、`STOP_UNKNOWN`) 阻断释放并阻断后继 (`calls=1, total_calls=3, max_active=1`)。 |
| `T05` | `R02 / R03 (AGY2-P01)` | 触发器引发 `StoreUnavailable` 覆盖 `reconcile_external`、`record_event` 与 `cancel` 三条写入入口：回滚后同一 `_evidence_lock` 写入 `_unconfirmed_evidence`（先于 `_end_evidence` 弹出），并发释放拒绝 (`"needs reconciliation"`)；精确重试后按 DB 状态继续阻断或合法放行 (`calls=1, total_calls=4, max_active=1`)。 |
| `T06` | `R02 (AGY2-P02)` | 探针证明 `Core.release` 跨 `_unconfirmed_evidence` 检查、`_active_evidence` 检查与 `state._release` 事务持续持有 `_evidence_lock`，阻塞 `reconcile_external`、`cancel`、`record_event` 至 `RELEASED` 提交完成（`0` 次 `observe`/`cancel`，事件返回 `"STALE"`）(`calls=1, total_calls=1, max_active=1`)。 |
| `T07` | `R03 (CommitUnknown)` | 同一 `grant` 上同时存在两个不同未确认键（`RUNNING` 观察的 `StoreUnavailable` + 冲突事件的 `CommitUnknown`）：仅精确重试前者时**仅清除前键**，后键仍以 `"needs reconciliation"` 阻断释放；再精确重试后者清空内存未确认项后，SQLite `blocked=1` 继续阻断释放；干净 `STOP_CONFIRMED` `CommitUnknown` 重试后恢复可释放 (`calls=1, total_calls=2, max_active=1`)。 |
| `T08` | `A05 / R01` | 统一生命周期覆盖全部 4 条入口：`start`（在 `submit` 返回之后、`_persist_evidence` 之前阻塞释放；`StartUnknown` 清理 `token` 后可排空释放）、`reconcile_external`、`cancel`、`record_event`；并验证同一 `grant` 上 2 个并发 `token` 完毕第 1 个时不解除第 2 个保护 (`calls=1, total_calls=3, total_launches=2, max_active=1`)。 |
| `T09` | `R05` | 正常停机、合法释放、版本递增 `claim`（`version=1, attempt=2`）、`consume`、`start`、`finish`、对账与二次释放全流程正常推进 (`calls=2, total_calls=2, max_active=1`)。 |
| `T10` | `A06 / R05` | 在 `FakeStarter.observe`（`ValueError`）、`FakeStarter.cancel`（`RuntimeError`）、`state._observe`（`RuntimeError`）及非法 `Event` 校验失败等非存储异常路径下，原异常完整传播、`_evidence_lock` 释放、`_active_evidence` 与 `_unconfirmed_evidence` 均为空、工作线程正常结束，后续 `release` 恢复成功 (`calls=1, total_calls=1, max_active=1`)。 |
| `T11` | `R04 / A08` | ① `grant_A` (`pool="slot"`) 阻塞于 `FakeStarter.observe` 时，同 `Core` 无关任务 `grant_B` (`pool="shared"`) 无阻塞完成对账与释放，而 `grant_A` 释放被拒绝；② 旧 `grant`、错误 `instance` 与过期事件无法污染后继 `grant_a2`；③ 新建 `Core` 重启后仍保留 DB 冲突阻断 (`calls=3, total_calls=4, max_active=1`)。 |
| `T12` | `A06 / R05` | 6 轮 5 线程并发屏障压测（`reconcile_external`、`record_event`、`cancel`、`fence`、`release`），结合 `RUNNING` 注入与显式事件轨迹，验证零死锁、零超时、零未捕获线程异常、零泄漏 `_active_evidence`，每一轮均严格可线性化并在安全路径可完成最终释放 (`calls=1, total_calls=7, max_active=1`)。 |

---

## 2. 锁序 DAG 与交接不变式

- **DAG 序**:
  - `Core._permit_lock`（叶锁，仅保护 `_permits`）
  - `Core._evidence_lock -> AtomicState._transaction (SQLite)`（绝不反向加锁；绝不在持 `_evidence_lock` 期间调用 `FakeStarter` 或等待其他线程）
  - `FakeStarter._lock -> AtomicState._transaction`（仅发生在 `submit` 的 `intake_guard` 中，与 `_evidence_lock` 不相交）
- **零空窗交接不变式**: 当 SQLite 提交在 `_persist_evidence` 中抛出 `StoreUnavailable` / `CommitUnknown` 时，`(grant, evidence)` 在 `_evidence_lock` 临界区内先写入 `_unconfirmed_evidence`，之后才在 `finally: _end_evidence(token)` 中从 `_active_evidence` 移除 `token`。因此任意时刻只要存在已接纳或未确认证据，至少其中之一非空且能阻止同 `Core` 的竞争释放。
