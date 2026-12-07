# D02 — Complete Evidence Lifecycle Exit & Disposition Design (`WF5-CORE-G0-003-A-FIX05`)

> **Role**: `Engineering Implementation` · **Authorization**: `WF5-DEC-20261206-015` (`R2`)
> **Target Defect**: `REVIEW004-F01` (Blocking finding in `REVIEW-004`, commit `5d8500a846a11ff5f0f14341078f20de12b35a59`)
> **Design Status**: `PHASE A COMPLETED BEFORE SOURCE IMPLEMENTATION` (`EXECUTOR SELF-TEST` package)

---

## 1. 问题根因与设计目标

在 FIX04 (`87b94eff015c24b626a8ef51102901607fc1d9a2`) 中，`Core` 已通过 `_active_evidence`（受 `_evidence_lock` 保护）阻止了“观察已取得、尚未进入 `_persist_evidence`”窗口的并发释放，并通过 `_unconfirmed_evidence`（在 `_persist_evidence` 仅捕获 `(StoreUnavailable, CommitUnknown)`）保护了存储异常。但 `REVIEW-004` 通过 `verify-lifecycle.py` 证明了同一存活 `Core` 内的阻塞漏洞 **`REVIEW004-F01`**：

1. 当入口已取得当前绑定可信反证（如 `reconcile_external` / `cancel` 从 `FakeStarter.observe` 取回 `RUNNING`，或 `record_event` 接纳通过校验的矛盾终态 `Event`）后，若在进入 `_persist_evidence` 之前发生普通异常、或在持久化处理路径中（如 `AtomicState._block` 暂存冲突与 Journal 后、事务提交前）抛出 `RuntimeError` / `ValueError` 等**非 `(StoreUnavailable, CommitUnknown)` 的普通异常**：
   - SQLite 写事务因未提交而整体回滚；
   - `_persist_evidence` 的 `except (StoreUnavailable, CommitUnknown):` 未命中，未将该 `(grant, evidence)` 加入 `_unconfirmed_evidence`；
   - 入口 `finally` 随后调用 `_end_evidence(token)` 无条件移除了在途 `token`；
   - 原本已实际取得的当前绑定可信反证彻底失去全部内存及持久保护；
   - 紧随其后的 `Core.release()` 依据旧 `STOP_CONFIRMED / drained=1` 快照提交 `RELEASED`，并允许同一 `Global Ownership Key` 认领与启动后继实例（`run-2`）。

**FIX05 核心不变式**：在本限定局部 Mock 范围内，任何已实际取得且需处置的当前相关证据，在尚未完成合法最终处置（SQLite 成功持久提交或明确可信不适用裁决）前，不得因函数异常退出、事务回滚或清理在途 `token` 而失去对 `Core.release()` 的阻断保护。同时，**未实际取得证据之前的异常**不得错误污染 `_unconfirmed_evidence`，必须继续允许正常清理和合法释放。

---

## 2. Phase A 设计规范 (`A01`–`A07`)

### A01. Acquisition and Admission Boundary（语义分期界定）

在不新增正式协议枚举、不更改 SQLite Schema 或 `docs/v5/shared-contract.md` 的前提下，将单 `Core` 证据生命周期严格划分为七个语义阶段：

1. **尚未取得证据 (`Not Acquired`)**：
   - 入口校验未通过、Release-first 拦截或 `FakeStarter.observe` / `cancel` / `submit` 尚未成功返回证据前；或 `record_event` 参数基础校验失败前。此阶段不存在待处置证据对象。
2. **已取得但尚未完成适用性判断 (`Acquired / Applicability Unverified`)**：
   - `reconcile_external` / `cancel` 中 `FakeStarter.observe(grant)` 已返回 `Observation`、或 `start` 中 `FakeStarter.submit(...)` 已返回 `Observation`、或 `record_event` 已接纳格式合法的 `Event`，但 SQLite 事务尚未验证其绑定/版本/冲突/适用性。**不得通过重定义接纳时点排除此时已返回的反证。**
3. **已接纳当前相关证据 (`Admitted`)**：
   - 在 `_begin_evidence` 保护下，操作已进入证据生命周期且 `grant` 仍活跃，或处于受保护在途区等待持久化核验。
4. **持久化处理中 (`Persisting`)**：
   - 持有 `self._evidence_lock` 并执行 `AtomicState._transaction(write=True)`（例如 `_observe` 或 `_event`）。
5. **持久化完成 (`Persisted / Disposed`)**：
   - SQLite 写事务成功提交并返回（包含写入 `EXTERNAL_MATCHED`、升级 `ACTIVE_AFTER_STOP_CONFLICT` / `CROSS_SOURCE_TERMINAL_CONFLICT` / `RUN_BINDING_CONFLICT`、`STOP_EVIDENCE_UNCERTAIN`、`EVENT_APPLIED`、`DUPLICATE_EVENT` 或 `IGNORED_EVENT`）。
6. **已证明不适用 (`Proven Inapplicable / Disposed`)**：
   - 仅当受保护检查明确证明与当前活跃 `Grant` / 实例绑定不适用时成立：
     - `record_event` 事务内校验返回 `"STALE"`（已向 Journal 提交 `STALE_EVENT` 或 `STALE_INSTANCE`）；
     - `_begin_evidence(..., require_current=True)` 于取得外部观察前拒绝并抛出 `Denied`（此时尚无已取得外部证据）。
   - **异常类型（如 `ValueError`、`RuntimeError`）本身绝不作为证据不适用的证明。**
7. **处理未完成或结果未知 (`Unresolved / Disposition Unknown`)**：
   - 已取得或已接纳待写入的证据在完成持久化或证明不适用之前，因回滚、提交确认丢失（`CommitUnknown`）、存储故障（`StoreUnavailable`）、处理回调异常（`RuntimeError`/`ValueError`）或调用中断而异常退出。

---

### A02. Evidence Protection Responsibility（持续保护责任与零空窗交接）

| 机制 | 承担保护的阶段 | 清除条件 |
| --- | --- | --- |
| **In-Flight Token (`self._active_evidence[token] = grant`)** | 从 `_begin_evidence` 登记成功起，直至到达确定终态（`Disposed`）或转入 `_unconfirmed_evidence` 为止。 | 仅在 `_evidence_lock` 临界区内弹出：要么已确认处置完成（`disposed=True` / 尚无 `acquired`），要么同一把锁内已先把 `unresolved=(grant, evidence)` 加入 `_unconfirmed_evidence`。 |
| **已取得证据及其绑定 (`(grant, evidence)`)** | 局部变量 `(grant, observation)` / `(event.grant, event)` 固定绑定原始 `Grant`、版本、epoch 与完整证据内容；供异常交接时直接入账。 | 通过最终持久化或精确重试处置完成。 |
| **未决证据集合 (`self._unconfirmed_evidence`)** | 任何已取得但未完成合法处置的证据（无论是 `StoreUnavailable`、`CommitUnknown`、还是进入或未进入 `_persist_evidence` 的任何普通异常/回滚）。 | **仅**在严格精确同 `(grant, evidence)` 二元组的 `_persist_evidence` 正常提交返回（已持久落盘或已证明 `STALE`/不适用/重复）后由 `discard(key)` 清除。 |
| **SQLite 持久化事实 (`atomic_state.py`)** | `intent.blocked=1`、冲突 Journal、`STOP_EVIDENCE_UNCERTAIN` 记录或已提交 `RELEASED`。 | 冲突 `blocked=1` 在同一 `Grant`/任务内持久阻断释放与后继认领，不受内存清除影响。 |
| **明确不适用裁决** | `STALE_EVENT` / `STALE_INSTANCE` 已写入 Journal（返回 `"STALE"`），或取得前 `_require_current` 拒绝（零外部证据）。 | 释放与清理立即安全推进，不留滞留保护。 |

**连续交接不变式**：从进入 `_begin_evidence` 到完成或失败退出的任意时间点 $t$，对于任意已接纳且已取得但尚未合法处置的证据，均有：
$$(\exists\,\text{token} \in \text{core.\_active\_evidence}:\,\text{active}[\text{token}] = g) \;\lor\; ((g, e) \in \text{core.\_unconfirmed\_evidence}) \;\lor\; (\text{SQLite 已提交冲突或确定终态/不适用})$$
且转移均在同一个 `with self._evidence_lock:` 内执行“先增后减”，**绝无释放检查 `Core.release()` 可穿过的零空窗缝隙**。

---

### A03. Complete Evidence Lifecycle Exit and Disposition Matrix

| 退出路径 | 1. 已取得相关证据? | 2. 绑定及适用性明确? | 3. 持久化结果明确? | 4. 当前保护责任 | 5. 允许移除 Token? | 6. 允许 `release`? | 7. 恢复与合法处置方式 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **E1. 正常返回 (`MATCHED` / `NOT_STARTED_CONFIRMED` / `APPLIED` / `IGNORED`)** | 是 | 是（已核验） | 是（已提交） | SQLite 持久投影与 Journal（及 `STOP_EVIDENCE_UNCERTAIN` 检查） | **是** (`disposed=True`) | 若干净 `STOP_CONFIRMED` 且无其他未决则**是**；若不确定停止等则 SQLite **否** | 已处置；仅在同 Key 重试/释放阶段按 SQLite 事实裁决 |
| **E2. 证据取得前异常（`_begin_evidence` 抛 `Denied`、`FakeStarter.observe/cancel` 抛错、`submit` 抛 `StartUnknown`、`Event` 非法 `ValueError`）** | **否** (`acquired=None`) | 尚未产生证据 | 明确未提交新证据 | `submit` 队列由 `resolution='UNKNOWN'` 本身拒释放；其余路径无在途新证据 | **是** (`unresolved=None`) | 若原停止证明完备且无其他未决/未知发送则**是**；发送未知时 SQLite **否** | 若为 `StartUnknown` 则走 `fence + drain + reconcile_external`；其余正常修复调用即可 |
| **E3. 证据已取得后、`_persist_evidence` 进入前异常（白盒中断 / 异常 / 回调失败）** | **是** (`acquired=(g, e)`) | **不明确**（未核验） | **否**（未进入持久事务） | 由外层 `finally` 在同锁内 Atomically 移交至 `_unconfirmed_evidence` | **是**（先加 `_unconfirmed_evidence` 后弹出 `token`） | **否** (`Denied: "needs reconciliation"`) | 用完全相同的 `(grant, evidence)` 重新执行对应入口直到 `_persist_evidence` 正常提交 |
| **E4. SQLite 校验或处理期间普通异常（`AtomicState._block` / `_record_run` / `_event` 抛 `RuntimeError`/`ValueError` 等）** | **是** | 未完成（事务即将回滚） | **否**（SQLite 回滚） | `_persist_evidence` 捕获 `BaseException` 加入 `_unconfirmed_evidence`（外层兜底保证同加），然后弹出 `token` | **是**（责任已移交 `_unconfirmed_evidence`） | **否** (`Denied: "needs reconciliation"`) | 故障消除后精确重试同一 `(grant, evidence)`；若写入冲突则由 `blocked=1` 接管永久阻断 |
| **E5. SQLite 明确失败或回滚（触发器 / 锁超时引发 `StoreUnavailable`）** | **是** | 未完成（已回滚） | **否**（明确未提交） | `_unconfirmed_evidence` 保留 `(grant, evidence)` | **是** | **否** (`Denied: "needs reconciliation"`) | 故障解除后用严格相同 `(grant, evidence)` 精确重试 |
| **E6. `CommitUnknown`（提交确认丢失，可能已落盘冲突或已清洁落盘）** | **是** | 未知（不能假设提交结果） | **否（未知）** | `_unconfirmed_evidence` 保留 `(grant, evidence)`（加上 SQLite 可能已提交的事实） | **是** | **否** (`Denied: "needs reconciliation"`) | 精确重试相同 `(grant, evidence)`；SQLite 幂等返回 `"DUPLICATE"`/`"CONFLICT"`/`"MATCHED"` 后仅清本键，已落盘 `blocked=1` 仍有效 |
| **E7a. SQLite `commit` 已成功但回撤前 `_transaction` / `_observe` 内抛出异常（在 `_persist_evidence` 返回之前）** | **是** | 已写盘但调用者未获确认返回 | 按调用视角视为未知 | `_unconfirmed_evidence` 保留 `(grant, evidence)`，加上 SQLite 已落盘事实 | **是** | **否** (`Denied: "needs reconciliation"`) | 精确重试通过幂等重读完成确认、清除本内存键，若已写冲突则 `blocked=1` 继续阻断 |
| **E7b. `_persist_evidence` 正常返回确认后、外层函数返回前的后续行为（如 `Core.start` 在 `persisted=False` 时抛 `StartUnknown`）** | 是 | 是（已核验并写入 `CONFLICT`） | **是（明确已持久确认）** | SQLite 持久 `blocked=1` / Journal 已接管 | **是** (`disposed=True`, 不再加未决集) | 若写入冲突则为 **否**（SQLite `blocked=1`）；若成功写入非阻塞结果则依 SQLite 裁决 | 无需残留内存未决项（已在 SQLite 持久入账） |
| **E8. 正常处置输出 `CONFLICT` / `DUPLICATE` / `IGNORED` / `STALE`** | 是（`CONFLICT`/`STALE`/`DUP`/`IGN`） | 是（SQLite 原子判定，其中 `STALE` 证明不适用） | **是（已提交）** | 若 `CONFLICT` 或曾冲突则由 SQLite `blocked=1` 承担；若 `STALE` 则证明不适用无须阻断 | **是** (`disposed=True`) | `CONFLICT` -> **否**；`STALE`/`DUPLICATE`/`IGNORED` 若无其他冲突或未决 -> **是** | 仅当本次精确重试对应 `(grant, evidence)` 才清除其在 `_unconfirmed_evidence` 的记录 |
| **E9. 异常路径资源清理与 `token` 移除** | 依 `E2` vs `E3-E7a` | — | — | 若已有 `acquired` 且未 `disposed`，`finally` 先写 `_unconfirmed_evidence` 后 pop `token` | **是**（锁必释放，Token 必清空） | 依责任是否落盘/移交而定 | 无死锁、无泄漏 `_evidence_lock` 或悬空 Token |
| **E10. 精确重试与恢复完成** | 已存在原证据 | 原绑定经正常 `write()` 完成核验 | **是** | 冲突则由 SQLite `blocked=1` 永久接管；干净且无他项未决则恢复可放行 | **是** | 冲突 -> **否**；干净/已证 `STALE` 且无他项 -> **是** | 精确清除且仅清除已成功核验的 `(grant, evidence)` 键 |

---

### A04. Recovery and Disposition Semantics（恢复、隔离与禁止清除原则）

1. **原始证据与完整绑定保留**：`key = (grant, evidence)` 完整固化 `Grant(intent, version, runtime_epoch)` 与原始 `Observation` / `Event` 字段（均为 `@dataclass(frozen=True)`）。
2. **多未决证据严格隔离**：`self._unconfirmed_evidence` 为 `(grant, evidence)` 的集合，`discard(key)` 仅删除严格等值的二元组。相同 `grant` 下不同的 `Observation` 或 `Event` 彼此独立存在，重放其中一个**绝不会**清除另一个未决证据；同一 `grant` 上来自 `FakeStarter.observe` 的干净 `STOP_CONFIRMED` 观察与先前失败的 `RUNNING` / 矛盾事件不相等，不能清除后者的保护责任。
3. **无“顺便消除 / TTL / 对象重建失效”**：
   - 不设超时 TTL；
   - 不因其他干净观察返回而自动忽略先前的未决反证；
   - 不因 `RuntimeError` / `ValueError` 被捕或传播而清除责任；
   - 对已持久写入 SQLite 的冲突（如 `ACTIVE_AFTER_STOP_CONFLICT`、`CROSS_SOURCE_TERMINAL_CONFLICT`），即使内存未决项在精确重试后已清除，SQLite 中的 `blocked=1` 仍继续不可绕过地阻止任何后续 `release` 或同任务后继认领。
4. **已证明不适用的安全清除**：若未决的 `Event` 因并发 `release` 或历史原因在精确重试时进入 `state._event` 并被 SQLite 证实为 `STALE_EVENT` / `STALE_INSTANCE`（提交日志后正常返回 `"STALE"`），`disposed=True` 成立，对应未决内存键被合法移除，不造成永久假死锁或跨任务/跨阶段污染。

---

### A05. Entry Point Coverage（全部九个入口分析与最小设计方案）

| 入口方法 | FIX04 状态与漏洞 | FIX05 最小设计变更 |
| --- | --- | --- |
| `Core.__init__` & `Core._begin_evidence` | 已成立（`_evidence_lock`、`require_current`、`self._active_evidence[token] = grant`）。 | **保持不变**。 |
| `Core._end_evidence(self, token, *, unresolved=None)` | 仅盲目 `pop(token, None)`。 | 新增可选关键字参数 `unresolved=None`：在同一个 `with self._evidence_lock:` 块内，若 `unresolved is not None` 则**先** `self._unconfirmed_evidence.add(unresolved)`，再 `self._active_evidence.pop(token, None)`。 |
| `Core._acquire_observation(self, grant)` | 内联于 `_observe_and_persist`。 | 新增清晰私有边界封装：`self._starter.observe(grant)`（epoch 不匹配返回 `Observation("UNKNOWN", False)`），严格界定 `acquired` 获取点。 |
| `Core._observe_and_persist(self, grant, *, token=None)` | `FakeStarter.observe` 返回后若发生异常即丢失；未负责传递 `token`。 | 初始化 `acquired = None; disposed = False`；`_acquire_observation` 返回即赋 `acquired = (grant, observation)`；`_persist_evidence` 正常返回即赋 `disposed = True`；`finally` 调用 `self._end_evidence(token, unresolved=None if disposed else acquired)`。 |
| `Core._persist_evidence(self, grant, evidence, write)` | 仅 `except (StoreUnavailable, CommitUnknown):` 加入未决集合；普通异常直接跳过。 | 扩展为 `except BaseException:`（在 `with self._evidence_lock:` 内先 `self._unconfirmed_evidence.add(key)` 再 `raise`），覆盖所有 SQLite 回滚、内部异常与未确认提交，同时仅在 `write()` 正常返回后执行 `discard(key)`。 |
| `Core.reconcile_external(self, grant)` | 无内部处理异常保留。 | 在 `_begin_evidence(grant, require_current=True)` 后将 `token` 交由 `_observe_and_persist(grant, token=token)` 统一管理。 |
| `Core.cancel(self, grant)` | 无内部处理异常保留；`cancel` 调用失败时需保证清 `token`。 | `_begin_evidence(grant, require_current=True)` -> 在 `self._starter.cancel(grant)` 期间若失败（尚未取得 `Observation`），按 E2 路径 `self._end_evidence(token)` 清理并传播异常；成功请求取消后委托 `_observe_and_persist(grant, token=token)` 统一保护观察与持久化。 |
| `Core.record_event(self, event)` | 验证通过后进入 `_persist_evidence`，普通异常回滚后丢失保护。 | 在 `ValueError` 前置校验后进入 `_begin_evidence(event.grant, require_current=False)`；跟踪 `disposed = False`；`_persist_evidence` 正常返回置 `disposed = True`；`finally` 执行 `self._end_evidence(token, unresolved=None if disposed else (event.grant, event))`。 |
| `Core.start(self, permit, checks, *, before_submit=None)` | 虽未被 `REVIEW-004` 注入，但源码分析表明存在**同类 E3/E4 窗口**：一旦 `self._starter.submit(...)` 返回了实际 `Observation`，`FakeStarter` 已创建活跃 run-1；若随后在进入 `_persist_evidence` 前或 `_observe` 处理中发生异常（例如普通 `RuntimeError`），`token` 被清且未加入 `_unconfirmed_evidence`（尽管 SQLite 的 `resolution='UNKNOWN'` 还能拒绝部分释放，但若此时恰已有历史或特殊状态则缺少一致的已取得证据保护）。 | 在 `before_submit()` 之后维持 `_begin_evidence(grant, require_current=False)`；仅在 `self._starter.submit(...)` **正常返回 `observation` 后**置 `acquired = (grant, observation)`（`StartUnknown` 或 `submit` 前 `Denied` 时 `acquired` 仍为 `None`，不污染 `_unconfirmed_evidence`）；在 `_persist_evidence` **正常返回后**（早于 `if not persisted: raise StartUnknown(...)`）置 `disposed = True`，从而既保留“确认写盘 `RUN_BINDING_CONFLICT` 后 `StartUnknown` 不留虚假设未决项”，又消除 `submit()` 返回后至持久化成功前的全路径缺口！ |
| `Core.release(self, grant, decision_ref, *, fault=None)` | 已在 `_evidence_lock` 内先后检验 `_unconfirmed_evidence`、`_active_evidence` 与 `state._release`。 | **保持不变**。 |

---

### A06. Synchronization & Liveness Guarantees

1. **锁序无环 (DAG)**：
   - `Core._permit_lock`（叶锁）
   - `Core._evidence_lock -> AtomicState._transaction`（绝不反序获取 `_evidence_lock`，绝不跨越 `FakeStarter` 调用持有 `_evidence_lock`）
   - `FakeStarter._lock -> AtomicState._transaction`（仅用于 `submit` 的 `intake_guard`）
2. **原子职责转移**：`_end_evidence(token, unresolved=...)` 与 `_persist_evidence` 的异常处理块均在 `with self._evidence_lock:` 持有期间登记 `unresolved` 并退出在途表；并发 `Core.release()` 只会在同一互斥锁上观察到“未转交前在途 Token 存在”或“转交后 `_unconfirmed_evidence` 存在”，绝不可能跳过保护。
3. **不吞异常与资源释放**：全部异常原样向上传播；所有 `with self._evidence_lock:` 退出即释放锁，工作线程正常结束。
4. **隔离与恢复活性**：跨 `Grant`、跨任务、同 `Grant` 多 Token 均保持严格按 `(grant, evidence)` / `token` 隔离；取得前异常与干净重试均具备完整可验证释放与后继推进路径。

---

### A07. Design Gate Conclusion

上述 `A01`–`A06` 完全在单进程、同 `Core` 实例及现有 Python/SQLite Mock 边界内闭环关闭 `REVIEW004-F01` 与同源入口缺口，无需修改正式 `Shared Contract`、无需多 `Core` 状态同步或跨进程机制，可直接进入 Step 3 最小工程实施。
