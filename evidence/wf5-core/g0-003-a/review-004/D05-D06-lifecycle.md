# D05–D06 — 生命周期、入口、异常与活性

| 验证点 | 独立结果 |
| --- | --- |
| C01/C03，Observation 先取得 | release 在处理期间被拒。成功处理后持久化冲突仍阻止 release 和后继认领。 |
| C02，释放确实先提交 | 合法释放、旧 Grant 零外部调用且历史事件无污染。后继执行可推进。 |
| C04/C07，保护与活性 | 外部观察前已登记令牌。两个令牌重叠时完成其中一个，另一个仍阻止释放。无关事项和合法恢复继续推进。使用有界等待，工作线程完成。 |
| C05，start | before_submit 回调早于提交保护边界。释放若已完成，旧启动被拒。实际进入 Fake 提交后受到保护。 |
| C05，reconcile/cancel/event | reconcile/cancel 先登记再观察。事件先过基本校验，接纳后进入持久化。三个入口的普通异常缺口见下。 |
| C06，P01／P02 | 使用 SQLite 触发器回滚及 CommitUnknown 路径。交接期间保护未中断，精确重试只清对应键。已持久化冲突继续阻断，干净对照可恢复。 |

在同一 Core，证据登记、持久化及 release 使用证据锁形成顺序。SQLite 写事务中未调用外部 FakeStarter。暂停外部观察时，无关 Grant 可推进。固定 Core 范围内的观察由线程屏障和最终数据库读回交叉验证。

## REVIEW004-F01 — 可信反证在持久化异常后丢失

最小路径使用正常入口和真实 SQLite 回滚。先为已执行的 Grant 建立 `SUCCEEDED / STOP_CONFIRMED / drained=1`，并进入 `RELEASE_PENDING`。通过 reconcile 或 cancel 取得当前绑定的 RUNNING，或用 record_event 送入已接纳的矛盾终态。代理 `AtomicState._block` 调用原实现后、事务提交前抛出 `RuntimeError`。注入时令牌在位，事务已暂存冲突和 Journal。外层正常退出事务，SQLite 回滚。

`mock.py:296–305` 仅将 `StoreUnavailable` 或 `CommitUnknown` 加入未确认集合。普通处理异常传播，入口的 finally 移除令牌。持久冲突和 Journal 一并回滚，旧 `STOP_CONFIRMED` 继续有效，未确认集合为空。随后 release 成功提交 `RELEASED`，同一 Key 认领后继并实际启动 `run-2`。三个入口最终各为 2 次调用、2 个合成实例。观察路径暂存 `ACTIVE_AFTER_STOP_CONFLICT`，事件路径暂存 `CROSS_SOURCE_TERMINAL_CONFLICT`。对照在取得可信反证前抛出 `ValueError`，令牌清理后旧停止证明可依法释放。

满足同一存活 Core、同一绑定和已取得可信证据，属于 C04(5)/(7) 的有限反例。两个独立轮次比较时剔除随机资源 epoch，其余结果相同。原始的 SQLite 注入状态、回滚状态、最终 Journal、后继实例以及原始脚本随目录交付。复现入口为 [verify-lifecycle.py](verify-lifecycle.py)，两个独立最终轮输出为 [round 1](lifecycle-final-1.json) 和 [round 2](lifecycle-final-2.json)。
