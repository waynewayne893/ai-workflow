# FIX02 发现处理、原测试保持与回归

| 范围 | 结果 | 实际验证 |
| --- | --- | --- |
| R01/R02 · D05-02/03/04 | 按同一不可变绑定合并 Event 历史和 Runtime 观察。矛盾双方及证据引用写 Journal，旧 execution 不覆盖。保留停止维度时仍拒绝释放。 | FIX02 T01–T03、T07–T09。三例 Runtime 对账返回 CONFLICT、保留 dispatch-1 且 blocked=1、后继零调用或实例。每例从 2/2 降为 1/1。 |
| R03 · 释放一致性 | 释放事务看同绑定已提交终态与停止证据。遇冲突先提交 blocked 与 Journal，再返回 Denied。 | T10/T11/T12/T18/T19，真实 SQLite 事务、触发器故障、子进程读回及双顺序并发。 |
| R04 · D06-C2 Sub-case 1 | 已确认停止后的可信当期 RUNNING 产生 ACTIVE_AFTER_STOP_CONFLICT，历史终态和停止记录仍在。 | T16、T10 中的事务最终检查。阻断释放和接管。 |
| R04 · D06-C2 Sub-case 2 | 相同终态但停止或排空未确认，保留历次事实。释放事务判定证明适用性不足，拒绝释放，blocked 仍为 0。 | T17，单纯 UNKNOWN 不消除之前的适用性疑问，新同绑定的完整证明才可恢复本地释放。 |
| R05 · 原语义保护 | `test_atomic_state.py` 逐字节一致。方法、Fixture、断言、故障注入、发现及 Fake 计数原样。 | 原 50 项，包含 T14/T15 已有 F03 行为和 T20 两个负对照。两轮原项目逐用例分类及计数与基线完全一致。 |
| 匹配、陈旧及重复控制 | 同终态可正常对账释放。历史 RUNNING、旧 epoch/版本/实例不污染当前项。重复观察不清除冲突。 | T04–T08、T13、T19。 |
| D04-07 | 原行为保留。 | node/owner 不同仍按陈旧碰撞，正式可信边界由 G0-004 J02 裁定。 |

两轮独立应用补丁后各 **68 PASS / 0 FAIL**，各含 50 项原测试与 18 项新增。每轮旧套件 35 请求 / 31 实例，新增 20 请求 / 20 实例。活动峰值来自新增用例逐个单任务单 Fake 的观察边界，均 ≤1。原两项负向对照分别持续复现缺陷，不适用该峰值断言。

`test-results.json` 保留逐用例计数、当前 Execution / Stop / Ownership / blocked、Reconciliation 和 Journal 类型。机器比较覆盖 AGY 全部 28 组，去除随机 epoch 和运行计时后只有 D05-02/03/04 与 D06-C2 的摘要有语义变化。D05-01 已阻断的结果保持，新增 Runtime 交叉核对日志。D06-C1 分类从旧 RUN_BINDING_CONFLICT 细化为 CROSS_SOURCE_TERMINAL_CONFLICT，拒绝结果不变。原始证据均可读回。
