# D09 — 独立工程回归与安全审查分项裁决 (`WF5-CORE-G0-003-A-AGY-001`)

> **总体工程裁决：``REQUEST CHANGES``**
> 依据：D05 在可信当前绑定实例上独立复现了**跨来源矛盾终态导致错误释放（`RELEASED`）与错误接管启动（`run-2`）**的实质性核心不变量缺陷（违反 `WF5-INV-015` 与 `WF5-INV-009`）。遵照审查纪律，**不得用 50/50 测试通过率抵消核心不变量违例**。

---

## 1. 九项分项独立裁决表

| # | 审查维度 | 独立裁决 | 具体代码位置、实测证据与依据 |
| --- | --- | --- | --- |
| 1 | **Artifact Integrity** | **`PASS WITH NOTES`** | `D01-integrity-results.json`：`ed637c00`/`08b06e14`/`523cd95a`、Git Tree `c6141790...`、`Shared Contract` blob `7a3d29c1...` 全匹配；`08b06e14..523cd95a` 37 项变更全位于原型目录；4 份清单 (`9/9`, `9/9`, `32/32`, `6/6`) 与 `FIX01.patch` (`a7b5824e...`) 逐字节匹配，补丁基于 `08b06e14` 应用后 10 个非 `fix01/` 文件 (`diff -ruN`) 100% 一致。**Notes**：三份离线 ZIP（`83b14fa0...`、`e29e635e...`、`d314d5ae...`）不在 GitHub 树中均标为 **`UNVERIFIED`**；`fix01/evidence/db02.json` 对 `README.md`/`FIX01-RECEIPT` 保留离线提交前哈希，且列出不在仓库的 ZIP。 |
| 2 | **Original Test Semantic Preservation** | **`PASS`** | `D02-original-32-preservation.json`：`test_atomic_state.py` 原 653 行 **0 删除、0 改写**；`AtomicMockTests` 原 43 个类成员（32 项 `A01–A12`/`S01–S18`/`N01–N02` 及 `setUp`/`tearDown`/辅助）与顶层辅助 `lose_ack`/`race` **100% AST 与源码等价**；`N01` (`duplicate_claims=2`) 与 `N02` (`duplicate_admissions=2 duplicate_starts=2`) 继续在未弱化断言下稳定复现预期缺陷。 |
| 3 | **Independent Test Reproduction** | **`PASS WITH NOTES`** | `D03-machine-results.json`：两轮独立运行 `python3 -B -m unittest discover -v` 均返回退出码 `0`、**50 / 50 ok**、`35 calls / 31 instances`（`30: 20/18`, `2: 2/2`, `11: 7/7`, `7: 6/4`），两轮完全一致，源码零修改、零 `__pycache__`，与 Codex `suite-final.stdout.txt`、`case-results.json`、`review-001` 原 32 项计数均 **0 差异**。**Notes**：运行环境为 `Python 3.12.16` / `SQLite 3.45.1`（对照 Codex `3.12.14` / `3.53.1`）；自测套件高通过率未覆盖 D05 跨来源终态缺陷。 |
| 4 | **F01 Regression** | **`PASS WITH NOTES`** | `D04-01..06`、`D04-08` 与 `F01-T01..T05`：跨任务同 ID 异载荷写 `CROSS_TASK_CLAIM_CONFLICT` 双向阻断且不污染无关任务；`RELEASE_PENDING` 期间跨任务冲突阻断释放；当前 Attempt 矛盾（含 `v-1` 与未来 `v=99`）写 `CLAIM_CONFLICT`；失效授权、陈旧版本、错 `epoch`/Stage/Attempt、历史 ID、已占用碰撞方均不误阻断原有效任务 (`blocked=0`)；冲突后一切绕过/旧许可消费全拒 (`0 calls / 0 instances`)。**Notes**：`D04-07` 显示换 `node`/`owner` 同 Attempt 同 `dispatch_id` (`atomic_state.py:223-226`) 归类为 `CLAIM_STALE_COLLISION`（`blocked=0`）；合成 `Checks` 非真实鉴权。 |
| 5 | **F02 Regression** | **`PARTIAL`** | Event-vs-Event 路径 (`F02-T01..T06`、`D05-01`、`D05-05..08`) 在同源 `Core.record_event` 中通过 `_contradicted_terminal()` (`atomic_state.py:478-489`) 成功拦截低序号与同序号矛盾终态，并保留迟到 `RUNNING`、旧实例 `STALE` 与重复去重语义。但 `F02` 修复未延伸至控制层外部对账入口 (`_record_run`)，未能守住跨来源终态一致性，因而仅能给出 `PARTIAL`。 |
| 6 | **Cross-Source Terminal Consistency** | **`REQUEST CHANGES`** | **`D05-02`（ChatGPT 静态反例）、`D05-03`（反向）、`D05-04`（`CANCELLED` 变体）均在 FIX01 实际复现**：`RUNNING@5` 后收到低序号矛盾终态（`FAILED@3` / `SUCCEEDED@3` / `CANCELLED@3`）被 `IGNORED` 但永久写入 `event_receipt`；随后 `reconcile_external()` 进入 `_record_run()`（`atomic_state.py:387-404`），因只检查 `row["execution"] in TERMINAL` 而**完全忽略 `event_receipt` 中的同绑定矛盾终态**，将 `intent.execution` 覆盖为相反终态并保持 **`blocked=0`**；随后 `core.release()` **错误释放 (`RELEASED`)**，`core.claim()` + `start()` **错误启动后继 `run-2` (`calls=2, launches=2`)**，直接违反 **`WF5-INV-015`** 与 **`WF5-INV-009`**。另 `Core.record_event` 自身缺少独立来源签名校验。 |
| 7 | **F03/F04 Characterization** | **`PASS WITH NOTES`** | `D06-A/B/C1` 与 `D07-01..08` 完整复现并加深了 `F03/F04` 本地刻画：证明完整停止证明可支撑新 epoch `UNKNOWN` 释放、不完整停止证明保留 `RELEASE_PENDING`、并发预检后冲突不生成实例、已接受 `in_flight` 仍可交付一次、`CommitUnknown` 后 `permit` 绝不恢复、外部持 SQLite 写锁 `BEGIN IMMEDIATE` 在 `0.205s` 超时抛 `StoreUnavailable` 后干净释放 `FakeStarter._lock`。**Notes**：`D06-C2` 揭示已固化的 `(SUCCEEDED, STOP_CONFIRMED, drained=1)` 对后续 `(RUNNING/SUCCEEDED, STOP_UNKNOWN, drained=False)` 呈单调不降级且不阻断 `release()`（须在 G0-004 `J03` 裁决撤销语义）；单宿主 SQLite 锁不构成真实外部 RPC fencing。 |
| 8 | **AT-01–AT-06 Evidence Coverage** | **`PARTIAL`** | `D08` 矩阵：`AT-01/AT-02/AT-03/AT-06` 在单宿主合成 SQLite+Fake 边界具备实证，但缺乏跨宿主线性化与真实幂等/fencing 证明；`AT-04` 受 `D06-C2` 证据撤销边界约束；**`AT-05` 因 `D05-02/03/04` 违反 `WF5-INV-015`/`009` 失败**。 |
| 9 | **G0-004 Compatibility** | **`PASS WITH NOTES`** | FIX01 未改动 `docs/v5/shared-contract.md`（保持 `0.3.0-draft / NOT FROZEN`），未合并 Bridge/Core Mock，明确列出跨境界真实 RPC、不可变停止与授权界限。**Notes**：正式纳入 `G0-004` (`J02`/`J03`/`J04`) 冻结前，必须完成 **FIX02** 修复 `_record_run()`/`_release()` 对 `event_receipt` 的跨来源终态交叉一致性检查，并在协议层明确 `J02` 来源可信锚定与 `J03` 停止证明撤销策略。 |

---

## 2. 给下一阶段战略复核（ChatGPT）与 FIX02 的最小工程修复建议

1. **必须阻断项（FIX02 核心范围）**：在 `AtomicState._record_run()`（及 `_release()` 双重兜底检查）中，于持久化或采用 `Observation.execution in TERMINAL` 之前，按 `(dispatch_id, instance)` 查询 `event_receipt` 中是否存在任何 `execution IN ('SUCCEEDED', 'FAILED', 'CANCELLED') AND execution != observation.execution` 的同绑定终态记录（以及与待保留 `event_receipt` 终态集合的互斥性）。若存在矛盾：保留原受控状态、在 `journal` 写入结构化 `CROSS_SOURCE_TERMINAL_CONFLICT` 证据（含两边终态与事件身份）、**置 `blocked=1`、`release()` 与后继接管全部拒绝**。
2. **建议补强/澄清边界（供联合裁决决定是否纳入 FIX02）**：
   - `D06-C2`：当同一活跃 `(dispatch_id, instance)` 已存 `STOP_CONFIRMED`/`TERMINAL` 后，收到来自可信运行时观测的 `stop == 'STOP_UNKNOWN'` 或 `closed_and_drained == False` 或倒退回 `RUNNING` 时，至少停止直接放行 `release()`（或进入 `CONFLICT` 待人工对账），由 G0-004 `J03` 定案。
   - `D04-07`：由 G0-004 明确同 `(task, stage, attempt, dispatch_id, expected_version)` 下篡改 `node` / `owner` 是保持 `CLAIM_STALE_COLLISION` 还是升级为 `CLAIM_CONFLICT`。
