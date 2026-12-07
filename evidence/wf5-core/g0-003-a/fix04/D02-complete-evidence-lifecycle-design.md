# D02 — Complete Evidence Lifecycle Design (`WF5-CORE-G0-003-A-FIX04`)

> **Role**: `Engineering Implementation` · **Authorization**: `WF5-DEC-20261206-012` (`R2`)
> **Target Defect**: `CORE-REV3-F01`（原 `FIX03-R03 / T06`）
> **Status**: `PHASE A DESIGN (COMPLETED BEFORE SOURCE IMPLEMENTATION)`

---

## 1. 问题本质与设计约束

在 FIX03 (`5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842`) 中，`Core._persist_evidence` 与 `Core.release` 虽然共用 `self._evidence_lock` 串行化了 SQLite 持久化与释放，但 `Core.reconcile_external` 在调用 `self._starter.observe(grant)` 之前**未登记任何在途证据操作**。因此当 `FakeStarter.observe(grant)` 已经向同一 `Core` 返回可信当前绑定反证（例如 `RUNNING`）、但该线程尚未进入 `_persist_evidence` 时，同一 `Core` 上的并发 `Core.release(grant, ...)` 会看到 `_unconfirmed_evidence` 为空、SQLite 为旧停止快照，从而错误提交 `RELEASED` 并丢弃已取得的反证。

同时设计必须严格遵守：
1. 不得把 `FakeStarter` 真实/模拟外部调用移入 SQLite 写事务（`AtomicState._transaction`）内部。
2. 不得通过重新定义“Observation 接收时点”将已取得反证排除于要求之外。
3. 保留 FIX03 已实现的 `AGY2-P01`（持久写失败登记与阻断）与 `AGY2-P02`（释放检查与最终事务串行化），不推翻 FIX02 历史修复。
4. 仅在同一 `Core` 范围内最小修订，不引入多 Core 协调、分布式锁或跨进程未持久恢复。

---

## 2. Phase A 设计规范 (`A01`–`A08`)

### A01. Observation 完整生命周期状态机

引入受 `self._evidence_lock` 保护的在途证据接纳登记表 `self._active_evidence: dict[object, Grant]`（键为每次证据操作唯一的 `token = object()`），与既有的未确认持久证据集合 `self._unconfirmed_evidence: set[tuple[Grant, Any]]` 共同构成完整的两阶段内存交接生命周期：

1. **Admitted / In-Flight (`_begin_evidence(grant, require_current=...)`)**：
   在调用任何外部观测或生成待写入证据之前，先获取 `self._evidence_lock`：
   - 对需要校验当前活跃所有权的外部入口（`reconcile_external`、`cancel`），在锁内调用 `self.state._require_current(grant)`（只读/轻量事务确认未 `RELEASED` 且绑定匹配）。
   - 若通过（或 `require_current=False`），在同一锁临界区内登记 `self._active_evidence[token] = grant`。
2. **Acquired (External Call)**：
   释放 `self._evidence_lock` 后执行外部 `FakeStarter` 调用（如 `self._starter.cancel(grant)`、`self._starter.observe(grant)`、`self._starter.submit(...)`），不持有 `_evidence_lock` 跨外部 I/O 阻塞其他任务或导致锁序反转，而 `token` 在整个外部调用期间及返回后持续保护当前 `grant` 不被抢先释放。
3. **Persisting (`_persist_evidence(grant, evidence, write)`)**：
   再次获取 `self._evidence_lock`，执行 SQLite 写事务 `write()`（内部持有 `BEGIN IMMEDIATE` 直至 `db.commit()` 或回滚退出）：
   - **成功提交**：SQLite 已耐久更新状态/冲突/日志（或 `STALE` 历史记录），在同一锁内 `self._unconfirmed_evidence.discard((grant, evidence))`，随后 `finally` 调用 `_end_evidence(token)` 移除 `token`。SQLite 持久状态与释放检查之间零空窗。
   - **存储异常（`StoreUnavailable` / `CommitUnknown`）**：在同一 `_evidence_lock` 临界区内执行 `self._unconfirmed_evidence.add((grant, evidence))`，**随后**才退出临界区并在 `finally` 中通过 `_end_evidence(token)` 弹出 `token`。因为添加 `_unconfirmed_evidence` 严格发生在移除 `_active_evidence[token]` 之前且受同一互斥锁保护，不存在任何时间点使得 `grant` 既不在 `_active_evidence` 也不在 `_unconfirmed_evidence`。
   - **非存储异常（`Denied` / `ValueError` / `StartUnknown` / `RuntimeError`）**：不加入 `_unconfirmed_evidence`，退出锁后由 `finally` 调用 `_end_evidence(token)` 清除 `token`，并原样向上抛出异常。

### A02. 与 `Core.release()` 的合法顺序关系

| 顺序 | 行为与结果 |
| --- | --- |
| **真 Release-First** | `Core.release(grant, ...)` 先获取 `_evidence_lock`，确认 `grant` 无 `_unconfirmed_evidence` 且无 `_active_evidence`，并在同一锁内完成 SQLite `RELEASED` 提交。之后到达的 `reconcile_external` / `cancel` 在 `_begin_evidence` 读到 `RELEASED` 并直接抛出 `Denied`（**`FakeStarter.observe` / `cancel` 调用次数 = 0**）；之后到达的 `record_event` 在 `state._event` 读到 `RELEASED` 并记录 `STALE_EVENT` 返回 `"STALE"`。 |
| **Evidence-First（含已取得但未持久化窗口）** | 只要证据入口已完成 `_begin_evidence(grant)` 且尚未退出 `_end_evidence(token)`（无论正处于 `FakeStarter.observe` 调用前、调用中、返回后等待进入 `_persist_evidence`，或失败转入 `_unconfirmed_evidence`），并发的 `Core.release(grant, ...)` 在获取 `_evidence_lock` 后必然观测到在途 `token` 或 `_unconfirmed_evidence` 项，立即以 `Denied("an evidence operation is in progress before release")`（或 `"needs reconciliation"`）快速失败，**绝不提交 `RELEASED`**。 |

### A03. 释放裁决如何识别未完成证据

`Core.release(self, grant, decision_ref, *, fault=None)` 在 `with self._evidence_lock:` 内依次核验：
1. `any(pending_grant == grant for pending_grant, _ in self._unconfirmed_evidence)` -> 存在先前存储失败/未知的未确认证据，拒绝释放。
2. `any(active_grant == grant for active_grant in self._active_evidence.values())` -> 存在正在取得、校验或待持久化的同一 `grant` 证据操作，拒绝释放。
3. 以上均为空时，在同一 `self._evidence_lock` 持锁期间调用 `self.state._release(grant, decision_ref, fault=fault)`，校验 SQLite 内所有历史终态、停止证明与 `ACTIVE_AFTER_STOP_CONFLICT` 后原子的提交 `RELEASED`。

### A04. 成功、失败、`CommitUnknown`、异常与精确重试

- **成功持久化**：SQLite 事务提交成功后，`_unconfirmed_evidence.discard((grant, evidence))` 仅清除当前完全一致的 `(grant, evidence)` 二元组，再释放 `token`。若此前另一不同证据仍在 `_unconfirmed_evidence` 或 `_active_evidence` 中，后者继续阻断释放。
- **明确失败（`StoreUnavailable`）**：SQLite 已回滚；`(grant, evidence)` 留在 `_unconfirmed_evidence`；必须使用完全一致的 `(grant, evidence)` 重试成功后方能清除对应内存项；若重试在 SQLite 中写入 `CROSS_SOURCE_TERMINAL_CONFLICT` / `ACTIVE_AFTER_STOP_CONFLICT`，则 SQLite `blocked=1` 接替继续永久阻断释放。
- **`CommitUnknown`**：提交结果未知（可能已落盘冲突或清洁提交，仅确认丢失）；登记 `(grant, evidence)` 阻断并发 `release`；精确重试时若先前已落盘冲突（如 `record_event` 返回 `"DUPLICATE"` 或 `reconcile_external` 重读 `blocked=1`），`_persist_evidence` 正常返回，仅清除内存未确认项，SQLite `blocked=1` 依然阻断任何后续释放；若先前为清洁停止证明提交，精确重试后 `release()` 恢复放行。
- **非存储异常（如回调抛出 `ValueError` 或测试 `StartUnknown`）**：`finally` 确保 `_end_evidence(token)` 必然执行，锁必释放，`_unconfirmed_evidence` 不被污染。

### A05. 六个证据/释放入口的统一语义

| 入口 | 生命周期接入方式 |
| --- | --- |
| `Core.reconcile_external(grant)` | `_begin_evidence(grant, require_current=True)` -> `_observe_and_persist(grant)` -> `finally: _end_evidence(token)` |
| `Core.cancel(grant)` | `_begin_evidence(grant, require_current=True)` -> `_starter.cancel(grant)` -> `_observe_and_persist(grant)` -> `finally: _end_evidence(token)` |
| `Core.record_event(event)` | 参数校验 -> `_begin_evidence(event.grant, require_current=False)` -> `_persist_evidence(event.grant, event, lambda: state._event(event))` -> `finally: _end_evidence(token)`（`require_current=False` 保留历史/释放后事件记录 `STALE_EVENT` 并返回 `"STALE"` 的既有语义） |
| `Core.start(permit, checks, *, before_submit=None)` | 消耗 permit -> `checks.require` -> `_require_send` -> `before_submit()` -> `_begin_evidence(grant, require_current=False)` -> `_starter.submit(..., intake_guard=guard)` -> `_persist_evidence(grant, observation, lambda: state._observe(grant, observation))` -> `finally: _end_evidence(token)`（将 `before_submit()` 保持在 `_begin_evidence` 之前，确保受保护测试 `S05`/`S06` 在发送前暂停时仍允许先 fence/release，且在真正发送接触 Runtime 之前进入在途证据保护） |
| `Core._persist_evidence(grant, evidence, write)` | 保持 3 参数兼容签名（保留对既有白盒钩子的最小兼容性）；持 `_evidence_lock` 串行执行 `write()` 与 `_unconfirmed_evidence` 增删 |
| `Core.release(grant, decision_ref, *, fault=None)` | 持 `_evidence_lock` 检查 `_unconfirmed_evidence`、检查 `_active_evidence`、并完成 `state._release(...)` |

### A06. 锁序 DAG 与资源释放条件

系统内全部 Python 锁与 SQLite 事务构成严格无环有向图（DAG）：
- `Core._permit_lock`：仅保护 `_permits`，纯叶锁，不嵌套任何其他锁或 SQLite。
- `Core._evidence_lock` -> `AtomicState._transaction` (`SQLite`)：绝不反序获取 `_evidence_lock`，也绝不在持 `_evidence_lock` 时调用 `FakeStarter` 或获取 `FakeStarter._lock`。
- `FakeStarter._lock` -> `AtomicState._transaction`（仅在 `submit` 的 `intake_guard` 中）：与 `Core._evidence_lock` 完全不相交，永不形成环路。
- `AtomicState._transaction`：纯叶边界，内部永不获取 Python 锁，永不调用外部 Runtime。
- 所有锁均通过 `with` 语句管理，所有在途 `token` 均通过 `try ... finally: self._end_evidence(token)` 释放。

### A07. 活性保障（Liveness）

1. `Core.release()` 检测到 `_active_evidence` 或 `_unconfirmed_evidence` 时采用**立即失败（fail-closed `Denied`）**而非等待在途 `FakeStarter` 网络/外部调用返回，因此：
   - 不会出现 `release()` 在 `_evidence_lock` 内跨线程等待正在外部卡顿的 `observe()`；
   - 跨任务 `grant_B` 在持锁检查阶段耗时极微（仅内存集合扫描 + SQLite 事务），不会被在 `FakeStarter.observe` 中暂停的 `grant_A` 阻塞；
   - 在途证据完成且未发生冲突/持久异常后，`token` 立即释放，后续 `release()` 与合法后继 `claim()`/`start()` 恢复正常推进。

### A08. 同任务与跨任务隔离

- `_active_evidence` 存 `{token: grant}`，`_unconfirmed_evidence` 存 `(grant, evidence)`。
- `Core.release(grant_B)` 只检查 `active_grant == grant_B` 与 `pending_grant == grant_B`，因此 `grant_A` 的在途或未确认证据**绝不会**错误阻断无关任务 `grant_B`。
- 同一任务在不同 `attempt` / `version` / `runtime_epoch` 下拥有不同的 `Grant` 对象（`Grant` 为 `@dataclass(frozen=True)`，按全字段值等值判断），因此旧 `Grant` 不会与新后继 `Grant` 发生混淆；同时同一 `grant` 的多次并发证据操作各自持有独立的唯一 `token = object()`，不会互相提前擦除保护。

---

## 3. 已知边界与不扩展声明

- 本设计仅限于单进程、同一 `Core` 实例及本地 SQLite Mock 原型（关闭 `CORE-REV3-F01`）。
- 若未持久化观察在调用进程崩溃前丢失、跨进程/多 `Core` 实例协调、真正 `RELEASED` 之后的迟到反证处置、分布式 CAS/fencing 及真实 Runtime 适配，均按授权 §7 留待后续阶段 / `G0-004` 联合设计，不纳入本次修订。
