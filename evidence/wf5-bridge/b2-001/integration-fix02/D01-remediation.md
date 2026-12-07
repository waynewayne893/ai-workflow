# WF5-BR-B2-INTEGRATION-FIX02

本候选依据 HAR-001 及 WF5-JOINT-G0-024/025，在固定父提交 `a5f7b3d25480e2979d16d7b9171f6ec89f57faf7` 的 Bridge 实验内修订单宿主合成 Mock。Core 继续拥有全局 Claim 与 Release 权威。执行完成后进入 **READY FOR INDEPENDENT FIX02 REVIEW**，DB-02 review 和 acceptance 均为 pending。

| 原审查发现 | 修订后的安全断言 | 实测 |
| --- | --- | --- |
| INT-FIX01-F01 · R03-A/B/C | 有效待关联证据阻断未启动结论和补投。已证明属于旧代次的证据留作历史。缺少代次证明时维持待决。独立绑定确认的身份冲突阻断释放。 | I2-A–C。对账前后到达、Journal 重开、准确和不明确的补投代次、合法释放和后继对照。 |
| INT-FIX01-F02 · R04 | 当前的角色绑定撤销生效后，旧资格在窗口结束时仍失效。仅显式重签可恢复同一作用域。 | I2-I、I2-K。窗口边界、撤销持久化和隔离、实际 START、RESUME 与 REPLAY。 |
| INT-FIX01-F03 · R08 | Journal、Runtime、Core 或授权在收集证据及最终提交之间变化会使释放见证失效。回调和旧快照均不能清除反证。 | I2-D–H。覆盖 RV01-A1/A2/B1/B2、状态变回原值、最终授权、重开、重复释放、单任务冲突与其他任务。 |
| INT-FIX01-F04 · R10 | 仅使用启动时固定的 Mock 权威实例。Descriptor 深层不可变。响应关联绑定固定 Transport、原请求和作用域。 | I2-J、IFIX-F/J。角色、复制、替换、跨 Dispatch、重复投递和登记来源。 |
| R09 · Intake | 在 Runtime 原子接受点验证当前授权。补投资格一经持久消费即保留消费事实。 | I2-K–M。持久 Intent、Runtime 入口及提交条件、重对账、消费回执丢失、接受后撤销。 |

两轮各 115/115，通过的 102 个历史用例包含 21 个 Integration 和 14 个 IFIX 用例。比较原有 67 项结果，65 项完全相同，两项只增加释放后审计。31 条原 IFIX 机器观测完全一致。固定历史文件和三份 experimental.3 Schema 保持原字节。

- [原审查复现](D02-original-defect-reproduction.md)
- [一致性模型](D03-mock-consistency-model.md) · [证据关联](D04-pending-evidence.md) · [授权生命周期](D05-capability-eligibility.md)
- [释放边界](D06-release-consistency.md) · [登记与关联](D07-trusted-registry.md) · [Intake](D08-admission-intake.md)
- [复跑与历史保留](D09-regression-preservation.md) · [机器结果](D10-results.json) · [DB-02](D11-db02.json)
- [源码补丁](D12-source.patch) · [范围清单](D12-changed-files.json) · [散列](SHA256SUMS)
