# D07 — 初轮失败及断言修订审查报告

## 1. 历史证据文件范围与版本可信度声明

审查对象位于 `evidence/wf5-bridge/b2-001/evidence/`：
- `initial.tap` / `initial.stderr` (Node 默认 spec reporter，42 tests：40 PASS / 2 FAIL，stderr 0 字节)
- `debug2.tap` / `debug2.stderr` (TAP reporter，42 tests：42 PASS / 0 FAIL，stderr 0 字节)
- `interim-1.tap` / `interim-1.stderr` (TAP reporter，42 tests：42 PASS / 0 FAIL，stderr 0 字节)
- `interim-2.tap` / `interim-2.stderr` (TAP reporter，42 tests：42 PASS / 0 FAIL，stderr 0 字节)
- `repro-1.tap` / `repro-2.tap` (最终两轮复现 TAP，42 PASS / 0 FAIL)
- `fault-evidence.json` (故障注入与首轮失败摘要)

> **UNVERIFIED 声明**：仓库与 `WF5-BR-B2-001.patch` 均**未保留** `initial`、`debug2`、`interim-1`、`interim-2` 对应的中间版本源代码，仅保留了日志输出与最终固定候选源码。因此，中间版本的完整源码修改历史标记为 **`UNVERIFIED`**；本审查基于日志逐条 diff 与最终候选源码（`c5ba2401d38fa6d07d80ed595b6de22bb701c595`）的对应关系进行独立核验。

---

## 2. 初轮两项失败根因与断言修订审查

### 2.1 `B2-T05 TTL, idle, timeout, disconnection, and reopen preserve occupancy` (`initial.tap`)

- **原始失败事实 (`initial.tap`)**：
  - 在 `test/b2.test.ts:28:3`（`check()` 第 33 行 `assert.equal(counters.created_instance_count, creates)`）失败：
    `actual: 0`, `expected: 1`。
  - 对应 `fault-evidence.json`: `"T05": "Expect one request and zero instantiated runs on in-flight injection."`
- **最终实现与语义核验**：
  - T05 调用 `x.bridge.start(t, x.projection(t), { launch: 'in-flight' })`（`test/b2.test.ts:110`）。
  - 在 `src/runtime.ts:52-55` 中，`fault === 'in-flight'` 将任务登记到 `state.pending`（保留 `state.requests` 中的 1 次启动请求），**不创建** `Instance`（`created_instance_count = 0`，`side_effect_count = 0`）。
  - Bridge 侧收到 `null` 返回 `'RUNTIME_RESULT_UNKNOWN'`，Journal 保留 Intent 与 `BLOCKED: RUNTIME_RESULT_UNKNOWN`，Core 保持 `HELD`（`repro-1.tap` 中 `start_request_count=1`, `created_instance_count=0`, `ownership='HELD'`）。
- **合规裁决**：**符合正式 Shared Contract (`WF5-INV-002`, `WF5-INV-004`, `WF5-INV-005`)，非弱化断言。** 在途未决请求确实发出了 1 次请求但尚未创建可确认实例；将测试参数 `creates` 由 `1` 修正为 `0` 是修正测试期望错把在途请求计为已创建实例的 bug。

### 2.2 `B2-T11 contradictory lower-sequence terminal inhibits release without state regression` (`initial.tap`)

- **原始失败事实 (`initial.tap`)**：
  - 在辅助函数 `finish(x, t, id)`（`test/b2.test.ts:23:10`，由当时第 219 行调用）失败：
    `actual: 'RECONCILIATION_CONFLICT'`, `expected: 'MATCHED'`。
  - 对应 `fault-evidence.json`: `"T11": "Expect reconciliation conflict to persist after independently observed stop."`
- **最终实现与语义核验**：
  - T11 先通过 `consume()` 消费 `native_sequence: 5, semantics: 'SUCCEEDED'`，再消费低序号矛盾终态 `native_sequence: 3, semantics: 'FAILED'`，触发 `row.conflict = true` 并写入 `CONFLICT: TERMINAL_OR_EVENT_CONFLICT`（`src/bridge.ts:274-277`）。
  - 随后调用 `reconcile(t.dispatch_id)` 时，Ledger 返回 `MATCHED`，`recordMatch()` 保留原有实例记录并追加 `RECONCILED_MATCH`，但 `reconcile()` 第 171 行因 `this.find(dispatch)!.conflict` 为 `true`，返回 **`'RECONCILIATION_CONFLICT'`** 而非 `'MATCHED'`（`src/bridge.ts:169-171`）。
  - 随后 `verify_stop()` 仍可观测到 `STOP_CONFIRMED`，但 `release(t)` 在 `src/bridge.ts:242` 被 `row.conflict` 阻断（`BLOCKED: RELEASE_EVIDENCE_INCOMPLETE`），Core 保持占用。
- **合规裁决**：**符合正式 Shared Contract (`WF5-INV-015`)，非弱化断言。** 矛盾终态引起的冲突在后续对账与停机观测后必须持续阻断释放；若强行返回 `MATCHED` 反而会掩盖未解决冲突。将 `T11` 中不再复用 `finish()` 的 `MATCHED` 断言改为显式断言 `reconcile() === 'RECONCILIATION_CONFLICT'` 实际增强了安全断言。

---

## 3. 中间日志演进矩阵 (`initial` → `debug2` → `interim-1` → `interim-2` → `repro-1/2`)

机器可读完整 diff 见 [D07-historical-tap-diff.json](./D07-historical-tap-diff.json)。逐阶段演进事实如下：

| 过渡阶段 | 测试总数 / PASS / FAIL | 名称变更 | `B2_RESULT` 语义变化 | 审查评价 |
| --- | --- | --- | --- | --- |
| `initial.tap` → `debug2.tap` | 42 (40/2) → 42 (42/0) | 无（格式从 spec 改为 TAP） | 修复 T05 (`creates: 1→0`) 与 T11 (`MATCHED→RECONCILIATION_CONFLICT`) | 合规修正测试自身误设断言 |
| `debug2.tap` → `interim-1.tap` | 42 (42/0) → 42 (42/0) | `B2-T10 revocation before replay or follow-on cancellation` → `B2-T10 revocation before replay` | 1. T10 该用例 `counters/details/decisions` **完全一致**，仅收窄名称以匹配实际覆盖；<br>2. `B2-T13`: `STOP_OBSERVED` 从全部 `ACTIVE` 改为仅 `background_jobs: UNKNOWN`（测试部分下游未知边界）；<br>3. `B2-T16` 与 `B2-T17` 各自新增 1 次 `BLOCKED: ADMISSION_BLOCKED` 校验（`blocked_operation_count` 分别 `10→11`、`1→2`）。 | 增强了 T13/T16/T17 负向边界覆盖；T10 更名未删减原测试动作（`follow-on cancellation` 未在该用例中实现，属于名称诚实化）。 |
| `interim-1.tap` → `interim-2.tap` | 42 (42/0) → 42 (42/0) | 无 | **0 项变化**（仅各用例 `duration_ms` 差异） | 复现一致性 |
| `interim-2.tap` → `repro-1.tap` | 42 (42/0) → 42 (42/0) | 无 | `B2-T08`..`B2-T13` 共 12 个发生过 Core 释放的用例新增 `CORE_RELEASE_OBSERVED:dispatch-1:core:release:dispatch-1:1` Journal 决策记录 | 对应 `Bridge.observeCoreDecision()` (`src/bridge.ts:293-303`)，补齐释放后接续可审计轨迹 |
| `repro-1.tap` → `repro-2.tap` | 42 (42/0) → 42 (42/0) | 无 | **0 项变化** | 两轮完全一致 |

---

## 4. `fault-evidence.json` 独立核对结论
- `fault-evidence.json` 记录 `first_failure.tests=42, pass=40, fail=2`，与对 `initial.tap` 的独立解析一致。
- `fault_scenarios` 收录 `B2-T02, T03, T05, T06, T07, T11, T13, T15, T16, T18` 共 10 组（经独立脚本核对共 22 个子场景）及 `counts_per_round`，与从 `repro-1.tap` 独立解析的结果 **100% 一致**。
- `initial`/`debug2`/`interim-1`/`interim-2` 对应的中间源码状态保持 **`UNVERIFIED`**。
