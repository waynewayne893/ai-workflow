# WF5-CORE-G0-003-A · Atomic State Mock

使用 Python 标准库 `sqlite3` 的单宿主 SQLite Mock。输入为 ai-workflow `ed637c00109c206803b13dba512c190bf22c820f`、ai-workflow-sandbox `bdd1dad076a6da610882965d87b9dd14e9e2cab2` 和共享契约 `0.3.0-draft`。本包可离线复核，运行时仅使用合成标识、临时 SQLite 文件和进程内 Fake Starter。

## 复现

在 `prototypes/g0-003-atomic-state-mock/` 目录执行。实测 Python 3.12.14 / SQLite 3.53.1。

```sh
sha256sum -c SHA256SUMS
python3 -B -m unittest discover -v
```

单独复现两个负向对照。

```sh
python3 -B -m unittest -v \
  test_atomic_state.AtomicMockTests.test_N01_split_check_and_unconditional_claim_issues_two_grants \
  test_atomic_state.AtomicMockTests.test_N02_split_check_and_unconditional_admission_double_starts
```

每个用例输出 `FAKE_STARTER` 行。`calls` 统计实际进入 `FakeStarter.submit` 的次数，含在 Fake 入口被封禁拒绝的调用。`launches` 统计真实创建的合成运行对象，也涵盖先进入在途队列、后由测试显式交付的请求。两项都逐用例断言。负向对照通过意味着重复行为被复现。

## 状态和对账

| 范围 | 实现 |
| --- | --- |
| 原子认领、Intent、资源和 Journal | `AtomicState._claim` 使用独立连接和 `BEGIN IMMEDIATE`。在相同事务内校验版本、Stage Attempt 序列、合成资源容量和全局键 `(project_id, logical_task_id)`，写 `HELD`、固定 Intent 及 Journal。容量计数使用 `HELD` 和 `RELEASE_PENDING` 的记录。 |
| 一次性资格 | `Core.consume` 检验模拟授予，使用另一条件事务写入唯一发送者实例与消费标识。只有该次成功确认返回后才生成内存许可。`Core.start` 仅接受本 Core 实例发出的许可，取用一次并在调用前复查当前状态。SQLite 连接异常、忙锁、资格拒绝和送达前已知冲突均阻断该次调用。 |
| 状态事务结果未知 | `Core.reconcile_claim` 按原 Dispatch ID、完整内容、原预期版本和 Fake epoch 确认原记录。缺记录返回 `UNKNOWN`，匹配仅确认该认领曾提交。送达前仍需遵守当前授予和资格门禁。 |
| 资格结果未知 | `AtomicState.reconcile_admission` 可读回 `CONSUMED`、发送者和消费标识。它不产生许可。消费成功但丢失确认、发送前崩溃、重开状态存储和过期观察都可能留下零启动的占用。 |
| 外部启动结果未知 | `Core.reconcile_external` 沿原绑定对账。匹配运行补写同一实例，普通查无或 Fake epoch 丢失保持 `UNKNOWN`。Fake 单一入口已封禁且在途队列已排空，并且运行记录从未创建时，才能持久化 `NOT_STARTED_CONFIRMED`。 |
| 事件、停止和释放 | Journal 区分重复、乱序、旧版本／Attempt／实例和冲突。Core 明确进入 `RELEASE_PENDING` 并作释放决定。已启动路径要求匹配的执行终态、父实例及下游停止、入口封禁、在途排空。执行事实、停止观察、所有权、DB-02 独立复核及人工验收各自记录。 |

`Core` 与 `AtomicState` 分别实施业务授权和事务接口。库中的 `Starter` 是逻辑边界，包内唯一实现是 `FakeStarter`。测试以模拟节点请求演示消费 Core 授予，合成资源池与账号扣费独立。

## 证据与边界

- [完整回执](WF5-CORE-G0-003-A-RECEIPT.md)、[Bridge 协调说明](WF5-JOINT-G0-013.md)、[测试原始输出](evidence/tests.txt)、[首次完整套件输出](evidence/tests-initial.txt) 和 [重复运行计数](evidence/repeats.txt)。
- 线程测试使用多个 SQLite 连接、屏障和显式事件，调度顺序无须固定，断言竞争结果和计数固定。进程崩溃测试用子进程 `os._exit`，复用同一数据库文件重开。响应丢失、运行查无、在途队列、发送者封禁及下游停止为 Mock 注入。S17 使用合成过期元数据，无实际计时等待。
- SQLite 使用本地回滚日志和 `synchronous=FULL`。连接暂不可用时不创建替代数据库。已确认的资格消费和外部调用之间仍有独立故障窗口。Fake 入口在接收请求时实施封禁，处理在途请求的模拟证据覆盖 S05–S08。
- 本 Mock 以可信单进程应用和单个 Fake 实例为安全模型。绕过 Core 直接调用 Fake/SQLite 属于负向对照路径。未实现 Provider 原生幂等、同 Intent 受控补投、真实资源账本、真实鉴权、外部服务、主机掉电恢复或跨宿主复制。Fake 运行及封禁证据仅在 Fake 实例内存中存活。
- 共享契约版本为 `0.3.0-draft`。独立复核和 Human 验收待完成。

## FIX02 跨来源终态与停止证据

本地 Mock 在相同 Dispatch、版本、epoch 和实例绑定下，交叉检查已持久化事件回执和 Runtime 观察。冲突保留原投影，追加结构化 Journal，并阻断释放。在 SQLite 释放事务内重复核对持久证据，提交阻断后再返回拒绝。独立状态标记仍保留执行、停止、所有权之区别。

完整历史停止证明在单纯查询不可用时保持有效。可信当期 RUNNING 反证产生持久冲突。相同终态伴随停止或排空不确定时保留原证明，冻结释放直到读到新的完整同绑定证明。真实跨宿主证据生命周期仍由 G0-004 联合审查。

运行 `python3 -B -m unittest discover -v` 可同时执行未修改的原 50 项和新增 FIX02 测试。原始独立 AGY 探针按固定审查提交保存，前后运行结果、事务故障注入和复现命令见 `evidence/wf5-core/g0-003-a/fix02/`。

## FIX03 同 Core 证据与释放串行化

`Core._persist_evidence` 与 `Core.release` 现持同一 `self._evidence_lock` 串行执行 SQLite 证据提交、未确认证据登记与释放检查/提交（不跨 `FakeStarter` 持锁，无锁序环）；自测与复现证据见 `evidence/wf5-core/g0-003-a/fix03/`。

## FIX04 完整证据生命周期与释放一致性维护

针对 REVIEW-003 遗留的 `CORE-REV3-F01`（原 `FIX03-R03 / T06`）观测已取得但尚未进入 `_persist_evidence` 时的并发释放窗口，同一 `Core` 新增受 `self._evidence_lock` 保护的在途证据登记表 `self._active_evidence` 与统一辅助入口 `_begin_evidence`、`_end_evidence`、`_observe_and_persist`：

- `Core.reconcile_external`、`Core.cancel`、`Core.record_event` 及 `Core.start` 均在调用外部 `FakeStarter` 或生成待提交证据前先通过 `_begin_evidence` 登记唯一 `token`，并在完成 `_persist_evidence`（或将 `StoreUnavailable` / `CommitUnknown` 写入 `_unconfirmed_evidence`）后的 `finally` 中通过 `_end_evidence` 清除 `token`。
- 锁获取仍严格保持无环顺序：`self._evidence_lock` 不跨越 `FakeStarter` 调用持有；`Core.release` 在持有 `self._evidence_lock` 期间依次核对 `_unconfirmed_evidence`、`_active_evidence` 与 `state._release`，遇在途或未确认证据即快速失败（fail-closed `Denied`），在真 release-first 时保持零外部调用并拒绝后续对账。
- `python3 -B -m unittest discover -v` 运行 88 项回归（原 50 项 + FIX02 18 项 + FIX03 8 项 + FIX04 12 项自测）；Phase A 设计、前后基线、隔离两轮复现与历史兼容回放证据见 `evidence/wf5-core/g0-003-a/fix04/`。

## FIX05 异常安全生命周期与未决证据责任交接

针对 REVIEW-004 识别的 `REVIEW004-F01`（同一 `Core` 已取得当前绑定可信反证后，在持久化提交前抛出普通处理异常导致 SQLite 回滚且在途 `token` 被清除、进而放行错误释放与后继认领），`Core` 新增完整处置语义并在不改变 `atomic_state.py` 的前提下最小修订 [mock.py](mock.py)：

- 拆分 `_acquire_observation(grant)` 与 `_end_evidence(token, *, unresolved=None)`：一旦 `FakeStarter.observe` / `submit` 返回观察或 `record_event` 接纳格式合法事件，任何未正常完成持久化或明确不适用裁决的退出路径均在同一个 `self._evidence_lock` 临界区内先把 `(grant, evidence)` 写入 `_unconfirmed_evidence` 再清除在途 `token`，消除责任转移空窗。
- `_persist_evidence(grant, evidence, write)` 对所有 `BaseException` 保留精确 `(grant, evidence)` 未决登记并继续向上抛出；取得前异常（`Denied`、外部取得失败或校验失败）不污染未决集合，已证明不适用（`STALE`）与已持久冲突 (`RUN_BINDING_CONFLICT`) 后正确清理内存未决状态并继续保留 SQLite `blocked=1`。
- `python3 -B -m unittest discover -v` 运行 102 项回归（原 50 项 + FIX02 18 项 + FIX03 8 项 + FIX04 12 项 + FIX05 14 项自测）；设计、基线对照、两轮复现与历史兼容回放证据见 `evidence/wf5-core/g0-003-a/fix05/`。
