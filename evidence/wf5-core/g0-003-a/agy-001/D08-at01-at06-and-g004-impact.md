# D08 — AT-01–AT-06 证据矩阵与 G0-004 (`J01–J06`) 协议影响分析

- **Shared Contract Baseline**: `0.3.0-draft / NOT FROZEN`（固定 Blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8`；本分析**不新增正式不变量、不修改共享契约**）
- **Read-Only Coordination Context**: Bridge FIX01 (`06eb9ce04e0aac9499aee8243e4235a40f9ec87d`) 与 Bridge AGY-002 (`eac9b7de9497e35da0b24c8c9f00693256d4e5cc`) 仅作为双轨协议边界参考，未合并 Core Mock 与 Bridge Mock。

---

## 1. `WF5-INV-001–018` 与 `AT-01–AT-06` 独立证据覆盖矩阵

| 联合候选 | 涉及正式候选不变量 | FIX01 已有证据（与原 32/50 项 + D04–D07 对应） | 已验证边界与本次暴露的缺口 | 覆盖状态 |
| --- | --- | --- | --- | --- |
| **`AT-01`** · 全局认领与 Dispatch Intent 原子提交 | `INV-001`、`INV-002`、`INV-003`、`INV-016`、`INV-017` | `A01–A06`、`A12`、`S09–S10`、`N01`、`F01-T01..T05`、`D04-01..08` | SQLite 单库 `BEGIN IMMEDIATE` 同事务写 `ownership` + `intent`，`dispatch_id` 全局主键跨释放保留；跨任务可信冲突双向阻断、无关任务免污染。**边界**：仅单主机本地 SQLite；`D04-07` 显示换 `node`/`owner` 同 Attempt 同 `dispatch_id` 按 `CLAIM_STALE_COLLISION` 处理（`blocked=0`）；合成 `Checks` 非真实鉴权。 | **PARTIAL** (Mock Scope Verified) |
| **`AT-02`** · 一次性初次发送资格条件事务消费 | `INV-003`、`INV-006`、`INV-016` | `S01–S04`、`S11`、`N02`、`F04-T01..T02`、`D07-01..02` | `AtomicState._consume()` (`sender IS NULL AND blocked=0 AND resolution='UNSUBMITTED'`) + `Core._permit_lock` 内存一次性消费；并发竞争下至多 1 个发送者获得提交凭证并绑定 `sender.instance` 与 `admission_id`。**边界**：进程内 `FakeStarter` + `admission_id` 校验，无真实厂商幂等键验证。 | **PARTIAL** (Mock Scope Verified) |
| **`AT-03`** · 已消费资格不因重启、TTL 或响应丢失自动恢复 | `INV-004`、`INV-005`、`INV-006` | `A07`、`S02–S04`、`S15`、`S17`、`D07-06` | `CommitUnknown` on `consume` 后重启 `Core`，`reconcile_admission` 仅返 `('CONSUMED', sender, admission_id)` 而不重签 `_Permit`；合成 `S17` 过期元数据与未确认启动保留占用。**边界**：真实重投授权流程未实现，当前严格停留在阻断/人工对账。 | **PARTIAL** (Mock Scope Verified) |
| **`AT-04`** · 可靠未启动证明覆盖旧发送者与在途请求 | `INV-004`、`INV-008`、`INV-009` | `A10`、`S05–S08`、`S15`、`F03-T01..T03`、`F04-T03..T04`、`D06-A/B/C1/C2`、`D07-03/05` | Fake `fence` 封禁原 `dispatch_id` 并以 `dispatch_id not in _pending` 判定 `closed_and_drained`；已入队 `in_flight` 请求在 `fence` 后仍可交付一次 (`D07-03`)，`STOP_UNKNOWN` 与在途未排空阻断释放。**缺陷与边界**：受 `D05-02/03/04` 与 `D06-C2` 影响，跨源矛盾或后期降级观察不能撤销已固化证明；真实进程树/后台 Job/网络队列未实现。 | **PARTIAL (IMPACTED BY D05 & D06-C2)** |
| **`AT-05`** · 旧版本、旧 Attempt、旧实例及迟到事件不得覆盖当前状态 | `INV-009`、`INV-015` | `A03`、`A08–A09`、`S12–S13`、`F02-T01..T06`、`D05-01..08` | **严重缺陷 (`D05-02/03/04`)**：Event-vs-Event (`TERMINAL_EVENT_CONFLICT`) 与普通迟到 `RUNNING` (`D05-06`)、旧实例 (`D05-07`) 有效，但 `event_receipt` 中被 `IGNORED` 保留的低序号终态（如 `FAILED@3`）在随后 `reconcile_external()`（`atomic_state.py:387-404`）观测到相反终态 (`SUCCEEDED`) 时**未被交叉检查**，导致 `blocked=0`、`release()` 成功并启动后继 Attempt 2（**违反 `WF5-INV-015` 与 `WF5-INV-009`**）。另 `Core.record_event` 缺独立发送来源签名鉴权。 | **FAILED / REQUEST CHANGES** |
| **`AT-06`** · 状态存储、发送和外部入口的线性化边界 | `INV-003`、`INV-004`、`INV-017` | `A07`、`A11`、`S14–S15`、`S18`、`F04-T02..T04`、`D07-02/04/07/08` | 本地验证 `Core._permit_lock` -> `_require_send` -> `FakeStarter._lock` -> SQLite `BEGIN IMMEDIATE` (`_fake_intake_guard`)；确认前置检查后/入口前冲突 (`D07-02`)、入口后/`_observe` 前冲突 (`D07-04`)、`intake_guard` 提交异常 (`D07-07`) 与锁超时干净释放 (`D07-08`)。**边界**：SQLite `BEGIN IMMEDIATE` 不跨真实外部 RPC，无真实分布式 fencing token。 | **PARTIAL** (Single-Host Boundary Only) |

---

## 2. 对 G0-004 (`J01–J06`) 及与 Bridge B2 协同的协议影响

> 注：`main/docs/v5/` 当前尚未冻结独立的 `J01`–`J06` 正式编号条目（正式契约仅列出 `WF5-INV-001–018` 与待联合裁定的共享边界）；本节依据任务要求重点分析 `J02`、`J03`、`J04` 并标明 `J01`/`J05`/`J06` 的已知/未冻结边界。

1. **`J02` — 跨来源终态冲突（BLOCKING）**：
   - **实测影响**：Core FIX01 的 `D05-02/03/04` 暴露了“历史保留但未应用的终态事件（`event_receipt`）与后续 Runtime 对账终态（`Starter.observe` / `_record_run`）之间缺乏统一终态集合冲突裁决”的致命缺口。
   - **Bridge 参照对比（只读）**：在 Bridge FIX01 (`06eb9ce0`, `src/events.ts:22-41` & `src/bridge.ts:282-337`) 中，Bridge 为每个原生事件绑定了 `WeakMap` 来源校验（`EventSources`），对冲突设 `row.conflict=true` 且由 `reconcile` 上报 `RECONCILIATION_CONFLICT`；但真实环境中 Bridge 事件与 Runtime `status`/`observe` 之间仍可能出现时序倒置（低序号事件先于/晚于控制层观察到达）。
   - **G0-004 必须裁决项**：Core `_record_run()` 与 `_release()` 必须在任何释放决定前对 `(dispatch_id, instance)` 上**所有可信终态来源**（当前 `intent.execution`、`event_receipt` 保留终态、及新 `Observation.execution`）进行统一终态一致性检查；同时须界定 `record_event` 的来源可信条件（与 Bridge 的 `EventSources`/签名/epoch 绑定对应），防止不可信输入伪造阻断或可信矛盾漏检。

2. **`J03` — 停止证明生命周期与证据撤销（NON-BLOCKING CHARACTERIZATION / MUST SPECIFY BEFORE FREEZE）**：
   - **实测影响**：`D06-A/B/C1` 刻画了完整/不完整停止证明及终态反转；而 **`D06-C2`** 显示，在 `atomic_state.py:392-403` 下，一旦记录 `(SUCCEEDED, STOP_CONFIRMED, drained=1)`，同一活跃绑定随后若报告 `(RUNNING, STOP_UNKNOWN, drained=False)` 或 `(SUCCEEDED, STOP_UNKNOWN, drained=False)`，因 `RUNNING` 不在 `TERMINAL` 且 `STOP_CONFIRMED`/`max(drained)` 单调不回退，系统仍允许 `release()` 通过而不阻塞。
   - **G0-004 必须裁决项**：正式协议须区分“查询端点失联造成的 `UNKNOWN`”（`D06-A` 允许保留已知有效证明）与“可信同绑定观测返回的活动未停止 / `STOP_UNKNOWN`”（`D06-C2` 应冻结释放/触发复核）、并定义**已释放后证据被推翻**的撤销处置规则。

3. **`J04` — 执行准入、Runtime Intake 线性化与 Fencing（BOUNDARY MUST STAY EXPLICIT）**：
   - **实测影响**：`D07-02/07/08` 证实单宿主 `FakeStarter._lock` 嵌套 SQLite `BEGIN IMMEDIATE` 的锁序无死锁，且仅在进程内有效；真实宿主 RPC 不可能持有 Core SQLite 写锁（且任务明确禁止跨真实 RPC 持 SQLite 写事务）。
   - **Bridge 参照对比（只读）**：Bridge `FIX01` (`src/bridge.ts:82-151`) 在 `BEFORE_CHECKPOINT_READ` / `BEFORE_INTENT` / `BEFORE_RUNTIME_SUBMIT` 实施同步三阶段门禁，`D12-core-coordination.md`（及 `AGY-002` `D07-m02-m03-readiness.md`）明确指出该重验仅限同步本地边界，最终门禁到外部 RPC 之间的 TOCTOU、服务端 fencing token 与在途排空必须通过真实 Adapter / G0-004 联合审查。

4. **`J01`、`J05`、`J06` 协同影响（`J01/J05/J06` 正式编号规范在 `main/docs/v5/` 中未独立冻结）**：
   - **`J01`（推演对应：认领/Dispatch 冲突域边界）**：`D04-07` 显示换 `node`/`owner` 同 Attempt 同 `dispatch_id` 目前归类为 `CLAIM_STALE_COLLISION`（不阻断原任务），G0-004 需明确该字段变更属陈旧请求还是内容篡改冲突。
   - **`J05`/`J06`（推演对应：恢复检查点可信锚点、跨宿主鉴权/不可变存证及联合准入边界）**：Core Mock 当前使用合成 `Checks` 与布尔 `checkpoint_verified`，而 Bridge FIX01/AGY-002 引入了合成 `CandidateRegistry` 与 `0.2.0-experimental.3` Schema；两者均属各自离线 Mock 模型，G0-004 正式合并前不得默认两者已在生产凭据或分布式原子性上等价。
