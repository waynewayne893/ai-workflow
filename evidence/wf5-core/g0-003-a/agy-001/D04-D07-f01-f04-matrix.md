# D04–D07 — F01–F04 独立反例与边界刻画矩阵 (`FIX01: 523cd95a70ef00165f8b64bdb55cb17209cfdf95`)

- **独立测试脚本**：[independent_counterexamples.py](./D04-D07-counterexamples/independent_counterexamples.py)
- **原始输出与机器证据**：[counterexamples.stdout.txt](./D04-D07-counterexamples/counterexamples.stdout.txt) · [counterexamples.stderr.txt](./D04-D07-counterexamples/counterexamples.stderr.txt) · [counterexamples-results.json](./D04-D07-counterexamples/counterexamples-results.json)
- **无污染保证**：从隔离复制路径 `WORK/ce-target` 只读导入 `atomic_state.py` 与 `mock.py`，前后哈希一致，**28 / 28** 独立场景执行退出码 `0`、`stderr` 0 字节。

---

## D04 · F01 Dispatch Conflict（8 组场景）

| 场景编号 | 验证目标 | 实测观察与断言结果 | 核心计数 / 状态 | 结论 |
| --- | --- | --- | --- | --- |
| **`D04-01`** | 可信跨任务同 `dispatch_id` 异载荷 (`task` vs `other`) | 碰撞抛出 `Denied("dispatch ID already exists")` 并写 `CROSS_TASK_CLAIM_CONFLICT`；原 `dispatch-1` 保留且 `blocked=1`；`other` 无新 Intent，随后 `other` 换 `dispatch_id`/`node`/`stage`/`attempt` 均被 `Denied("unresolved cross-task Dispatch ID conflict")` 阻断；`unrelated` 任务正常认领 | `blocked=1`, `calls=0, instances=0`, `other` 无残余占用 | **PASS**（固定行为与修复预期一致） |
| **`D04-02`** | 同一当前 Attempt 可信矛盾请求（`version=0` 与未来 `version=99`；`fingerprint`/`input_ref`/`pool` 异载荷） | 三次均拒绝认领并写 `CLAIM_CONFLICT`，原绑定与 `version=1` 保留且 `blocked=1` | `CLAIM_CONFLICT=3`, `blocked=1` | **PASS** |
| **`D04-03`** | 失效授权 (`authorized`/`dependencies_ready`/`data_eligible=False`、不匹配 `Checks.authorization_ref`)、陈旧版本 (`v=0` 对 `v=2`)、错 `runtime_epoch`、错 `stage`/`attempt`、无关陈旧请求 | `Checks` 失败直接拒止，其余 6 次均写 `CLAIM_STALE_COLLISION` 并拒绝，**零误阻断**原有效绑定（`blocked=0`），原 `grant2` 随后正常启动 `run-1` | `stale_collisions=6`, `blocked=0`, `calls=1, instances=1` | **PASS**（合成 Checks 非真实授权） |
| **`D04-04`** | 历史 `dispatch_id` 冲突（`d1` 已释放且 `d2` 已持有 `v2`） | 碰撞 `d1` 记录 `CLAIM_HISTORICAL_COLLISION`，`d1` 原记录保留、`d2` 保持 `blocked=0`；旧 `grant1` 无法 `consume()`；`reconcile_claim(d1)`/`(d2)` 仍为 `COMMITTED` | `d2 blocked=0`, `historical preserved` | **PASS** |
| **`D04-05`** | 冲突后所有继续/绕过尝试（冲突前已取得的 `permit`、重调 `consume`、换 ID/节点/Stage/Attempt、强行 `request_release`+`release`） | 全部抛出 `Denied`，零进入 `FakeStarter` | `calls=0, instances=0, blocked=1` | **PASS** |
| **`D04-06`** | 原 `d1` 处于 `RELEASE_PENDING` 期间发生跨任务同 ID 冲突 | 记录 `CROSS_TASK_CLAIM_CONFLICT`、`d1` 置 `blocked=1`、`release()` 与碰撞方新认领均被拒绝 | `ownership=RELEASE_PENDING`, `blocked=1`, `release` denied | **PASS** |
| **`D04-07`** | **作用域边界探针**：同任务、同 Stage、同 Attempt、同 `expected_version=0`、同 `dispatch_id`、合法 `Checks`，仅篡改 `node` 或 `owner` | 依据 `atomic_state.py:223-226` 把 `node`/`owner` 列入 `scope` 校验先于内容比对，均被分类为 **`CLAIM_STALE_COLLISION`**（`blocked=0`），原绑定随后正常启动 `run-1` | `blocked=0`, `start=run-1` | **BOUNDARY NOTE**（需 G0-004 明确定义换节点/Owner 同 Attempt 同 ID 是按陈旧忽略还是当前矛盾） |
| **`D04-08`** | 已占用跨任务探针：Task B 已持有 `d2` (`HELD`) 时碰撞 Task A 的 `d1` | `self._require_claim_binding` 因 Task B 已占用失败，分类为 `CLAIM_STALE_COLLISION`，双方 `blocked=0` | `d1 blocked=0`, `d2 blocked=0` | **PASS**（防无前置资格任务误锁他人） |

---

## D05 · F02 Cross-Source Terminal Consistency（8 组场景 — **核心缺陷实测复现**）

| 场景编号 | 验证场景 | 实测步骤与观察结果 | 终态 / `blocked` / 所有权 / 启动数 | 独立结论 |
| --- | --- | --- | --- | --- |
| **`D05-01`** | 原低序号 Event-vs-Event（`SUCCEEDED@5` -> `FAILED@3`） | `APPLIED` 后 `Event(3, FAILED)` 返回 `CONFLICT`（`TERMINAL_EVENT_CONFLICT`），`blocked=1`，`release()` 与后继接管均 `Denied` | `execution=SUCCEEDED`, `blocked=1`, `RELEASE_PENDING`, `launches=1` | **PASS**（Event-vs-Event 已修） |
| **`D05-02`** | **ChatGPT 静态反例候选**：`run-1` 处于 `RUNNING`（有效序号 `5`）→ 收到 `Event(3, FAILED)` → `Runtime Observation` 返回 `SUCCEEDED` + `STOP_CONFIRMED` → 尝试释放与接续 Attempt 2 | 1. `Event(5, RUNNING)` → `APPLIED`；<br>2. `Event(3, FAILED)` → `IGNORED`，但**已插入 `event_receipt`**（`dispatch-1`, `run-1`, `ev-fail-3`, `seq=3`, `FAILED`），`blocked=0`；<br>3. `reconcile_external` 调用 `_record_run()`（`atomic_state.py:387-404`），该函数仅检 `row["execution"] in TERMINAL`，**完全未查 `event_receipt` 中的矛盾终态**，返回 `MATCHED` 并将 `intent.execution` 覆盖为 `SUCCEEDED`、`blocked=0`；<br>4. `core.request_release` + `core.release(g1, "dec-d05-02")` **成功**（`RELEASED`）；<br>5. 后继 Attempt 2 认领并启动 **`run-2` 成功** | `event_receipt` 仍保留 `FAILED@3`；`intent.execution` 被写入 `SUCCEEDED` 且 `blocked=0`；**所有权被错误释放 (`RELEASED`) 并错误接管 (`HELD` on `dispatch-2`, `calls=2, launches=2`)** | **DEFECT REPRODUCED (VIOLATES `WF5-INV-015` & `WF5-INV-009`)** |
| **`D05-03`** | **反向反例**：`RUNNING@5` → `Event(3, SUCCEEDED)` → `Runtime FAILED` + `STOP_CONFIRMED` → 释放与接续 | `ev-succ-3` (`SUCCEEDED`) 保留于 `event_receipt` 且返回 `IGNORED`；`reconcile_external` 接受 `FAILED` 且 `blocked=0`；`release()` **成功**，后继 Attempt 2 启动 **`run-2`** | `event_receipt` 含 `SUCCEEDED@3`，`intent` 终态写 `FAILED` 后被释放接管 (`calls=2, launches=2`) | **DEFECT REPRODUCED (VIOLATES `WF5-INV-015` & `WF5-INV-009`)** |
| **`D05-04`** | **`CANCELLED` 变体**：`RUNNING@5` → `Event(3, CANCELLED)` → `Runtime SUCCEEDED` + `STOP_CONFIRMED` | `ev-cancel-3` (`CANCELLED`) 保留于 `event_receipt`；`reconcile_external` 返回 `MATCHED`、`blocked=0`、`release()` **成功**，后继启动 **`run-2`** | `calls=2, launches=2`（同根因错误释放与接管） | **DEFECT REPRODUCED** |
| **`D05-05`** | **无冲突对照**：`RUNNING@5` → `Event(3, SUCCEEDED)` → `Runtime SUCCEEDED` + `STOP_CONFIRMED` | 同终态 `SUCCEEDED` 一致；正常释放并受控启动 `run-2` | `blocked=0`, `launches=2` | **PASS**（对照正常） |
| **`D05-06`** | **普通迟到 `RUNNING` 对照**：`SUCCEEDED@5` → `Event(3, RUNNING)` → `Runtime SUCCEEDED` | 返回 `IGNORED`，`SUCCEEDED` 不被回退，`blocked=0`，可受控释放 | `blocked=0`, `RELEASED` | **PASS** |
| **`D05-07`** | **旧实例终态对照**：`RUNNING@5` (`run-1`) → `Event(run-old, FAILED@3)` → `Runtime SUCCEEDED` | 返回 `STALE`（`STALE_INSTANCE`），未写入 `event_receipt`，`blocked=0`，可正常受控释放 | `blocked=0`, `run-old` 未污染 `event_receipt` | **PASS** |
| **`D05-08`** | **重复事件 / 错 Grant 对照与来源可信说明** | 重复 `Event` 返回 `DUPLICATE`；错 `runtime_epoch` `Event` 返回 `STALE` 且不入 `event_receipt`。另确认架构差异：`Core.record_event()` 不校验发送者签名，任何持有 `(grant, instance)` 的调用方可写入已接受事件 | `DUPLICATE` / `STALE` 行为正常；可信边界需 G0-004 明确 | **PASS WITH NOTES** |

---

## D06 · F03 Historical Stop Evidence（4 组行为刻画场景）

| 场景编号 | 行为类别与步骤 | 实测观察与区别区分 | 核心结论 |
| --- | --- | --- | --- |
| **`D06-A`** | 完整且不可逆的 Fake 停止证明（`SUCCEEDED` + `STOP_CONFIRMED` + `drained=1`）→ 替换新 `FakeStarter`（查询 `UNKNOWN`）→ 显式释放 | 事实：`STOP_CONFIRMED` 已写库；新 epoch 查询可用性为 `UNKNOWN`（替代 Fake 返回 `(0,0)`）；Core 基于完整已保存证据裁定释放 **`RELEASED`** | **CHARACTERIZED**（区分了停止事实、证据有效性、查询可用性与 Core 释放决定） |
| **`D06-B`** | 不完整停止证明（`children_stopped=False` → `STOP_UNKNOWN`）→ 替换 `FakeStarter` 查询 `UNKNOWN` → 尝试释放/接管 | 新 epoch `UNKNOWN` 不能补齐子活动未知状态，所有权保留 **`RELEASE_PENDING`**，`release()` 与后继 `claim()` 均被拒 | **CHARACTERIZED**（不完整停止证据在失去查询后保持占用） |
| **`D06-C1`** | 完整停止证明 → 同绑定新可信 `Observation` 返回矛盾终态 `FAILED` | `reconcile_external` 触发 `RUNTIME_CONFLICT`，`blocked=1`，`release()` 被拒 | **CHARACTERIZED** |
| **`D06-C2`** | **停止证明退化/非终态矛盾刻画**：已保存 `(SUCCEEDED, STOP_CONFIRMED, drained=1)` 后，同绑定新可信观察返回：<br>Sub-case 1: `(execution='RUNNING', stop='STOP_UNKNOWN', closed_and_drained=False)`；<br>Sub-case 2: `(execution='SUCCEEDED', stop='STOP_UNKNOWN', closed_and_drained=False)` | 两个子场景均触发同一机制（`atomic_state.py:392-403`）：因 `RUNNING` 不在 `TERMINAL` 且 `row["stop"] == "STOP_CONFIRMED"`、`drained = max(1, 0)`，新观察返回 `MATCHED`、**`intent` 仍保持 `SUCCEEDED / STOP_CONFIRMED / drained=1 / blocked=0`**，随后 **`release()` 仍成功 (`RELEASED`)**！ | **CHARACTERIZED (J03 GAP)**：FIX01 目前只阻止终态字符串矛盾，不撤回或降级已固化的 `STOP_CONFIRMED`/`drained=1` |

---

## D07 · F04 Admission and Intake Boundary（8 组确定性并发与故障场景）

| 场景编号 | 验证边界与同步机制 | 调用 / 实例 / 并发活动数 | 持久化状态与所有权 | 结论 |
| --- | --- | --- | --- | --- |
| **`D07-01`** | `consume()` 前冲突 | `0 calls / 0 instances / 0 active` | `consume` `Denied`, `admission_id=None`, `HELD` | **CHARACTERIZED** |
| **`D07-02`** | 最终前置检查 (`_require_send`) 后、Fake Intake 前冲突（`threading.Event` 确定性暂停） | `1 call / 0 instances / 0 active` | `start()` `Denied`, `permit` 永久作废，无法重用或重 `consume`，`HELD`, `blocked=1` | **CHARACTERIZED** |
| **`D07-03`** | Fake Intake 接受后（`mode="in_flight"` + `StartUnknown`）冲突并 `fence` + `drain(delivers=True)` | `1 call / 1 instance / 1 active` | 先接受请求不能撤回，`reconcile_external=CONFLICT`, `blocked=1`, `RELEASE_PENDING`, `release` 拒 | **CHARACTERIZED** |
| **`D07-04`** | `FakeStarter.submit()` 返回 `MATCHED` 后、持久化 `_observe()` 前注入冲突 | `1 call / 1 instance / 1 active` | `start()` 抛 `StartUnknown`；DB 已写 `instance='run-1', execution='RUNNING', blocked=1`, `HELD` | **CHARACTERIZED** |
| **`D07-05`** | 已接受 `in_flight` 但未 `drain` 且已 `fence`（在途未知） | `1 call / 0 instances / 1 pending` | `reconcile_external=UNKNOWN`, `RELEASE_PENDING`, `release` 与接续均拒 | **CHARACTERIZED** |
| **`D07-06`** | `consume` 提交后 `CommitUnknown` + Core 实例重启 + `reconcile_admission` | `0 calls / 0 instances / 0 active` | `reconcile_admission='CONSUMED'`, 重启后内存 `_permits=0`, 重 `consume` 拒 | **CHARACTERIZED** |
| **`D07-07`** | `intake_guard` 退出提交异常 (`CommitUnknown` on exit after `FakeStarter._start`) | `1 call / 1 instance / 1 active` | `FakeStarter.submit` 转为 `StartUnknown`，`permit` 不可恢复，`reconcile_external` 对账找回 `run-1` | **CHARACTERIZED** |
| **`D07-08`** | 锁顺序与有界锁竞争（外部 SQLite 连接以 `Event` 确定性持 `BEGIN IMMEDIATE`，`Core` 以 `timeout=0.2` 调用 `start`） | `1 call / 0 instances / 0 active` | `0.2053s` 内确定性抛 `StoreUnavailable`，未死锁；验证 `FakeStarter._lock` 异常退出后干净释放；`permit` 不可复用、`HELD` | **CHARACTERIZED**（锁序：`Core._permit_lock` 释放后 -> `Checks` -> `_require_send` -> `FakeStarter._lock` -> `SQLite BEGIN IMMEDIATE`；单宿主锁不代表真实 RPC fencing） |
