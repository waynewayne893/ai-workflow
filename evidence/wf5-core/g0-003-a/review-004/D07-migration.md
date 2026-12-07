# D07 — 原 68 项保护及迁移审核

两份原测试源码对比 FIX02 和 FIX03 均无字节差异。独立两轮中 50 项原始测试和 18 项 FIX02 测试逐项匹配固定历史结构化结果。

| 用例或辅助逻辑 | 结论 | 实际差异及依据 |
| --- | --- | --- |
| F03-01、F03-02 | COVERAGE PRESERVED | SQLite 回滚、精确重试、释放互斥路径仍在。探针和有界等待结果由工作线程记录，断言在主线程检查。 |
| F03-03 | VALID MIGRATION | 旧分支在 observation 已取得时放行 release，复现原阻断。新分支先完成 SQLite release，再允许进入旧证据路径，使用 spy 证明未调用 observe。Part B 保持 retry 与 release 串行。 |
| F03-04、F03-05 | COVERAGE PRESERVED | 保留 Journal、继续阻断与合法后继的断言，握手最终通知与主线程结果收集，并覆盖 Part B 的嵌套 Fake。 |
| F03-06 | VALID MIGRATION | 轨迹区分 release 先提交或 evidence 先被保护。干净对照允许先拒绝、再顺序完成释放，结果检查实际终态。 |
| F03-07 | VALID MIGRATION | 暂停外部观察时探测证据锁及无关任务活性，并发操作从原四项扩展到包含真实 cancel 的五项。 |
| F03-08 | COVERAGE PRESERVED | 保留当前/旧绑定边界断言，新跟踪覆盖嵌套 Fake。 |
| 活动实例采样 | VALID MIGRATION | 从峰值常量改为实际 Fake start/finish 和 teardown 采样，主及嵌套实例纳入。独立计数还覆盖全量回归，范围见 D08。 |

迁移通过保留八项测试目的和独立运行检验。FIX04 新增 T10 覆盖已有清洁证明路径的异常或取证前异常，尚缺取得可信反证后、提交前普通异常的断言。该缺口由本轮单独复现。
