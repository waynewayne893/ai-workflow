# 风险登记

状态反映 G0 候选编制时已读到的证据。解除门禁须有独立复核及对应 Human 批准。

| 风险或历史门禁 | 当前状态与暴露 | 责任与解除需要 |
| --- | --- | --- |
| P1-DSH-APPROVAL | OPEN。E05-C 补测报告未解释的 `allowed-once`，Human 确认当次未操作。决策来源和宿主控制 UNKNOWN。人工拒绝未验证。 | Bridge 提出审批来源、最小权限和不可绕过的独立控制证据，Core 复核。Auto Review 不能充当 Human 授权。 |
| DSH Engineering Write / E05-D | BLOCKED。凭据、审批、工作区及本地执行隔离尚无完整可复核证据。 | Bridge 经另行授权补足 G2 证据，Core 审查，Human 批准准入。维持历史调度暂停边界。 |
| E04-C / 原子认领 | DEFERRED。历史 E04-A/B 模拟见到非原子认领、陈旧读和重启丢失证据风险。真实重复事件及厂商去重未验。 | Core 研究条件更新、跨节点写入顺序与崩溃恢复。无人值守前以单独获准的实际证据验收。 |
| 启动失联与旧实例未停 | OPEN。固定版 DSH 缺独立 Session Cancel。Runtime Shutdown 仅有静态证据，进程树及相关后台活动的停止条件未证实。 | Core 与 Bridge 按共享契约保存 Intent、对账和验证停机。UNKNOWN 保留占用，禁止接管。 |
| 宿主、认证及费用 | UNKNOWN。已登录、具备模型或可达均无法说明真实执行资格或成本。历史认证路线与当前账户口径分别核对。 | 各执行节点提交可靠状态、适用范围和来源，权限或费用无法核验时停止相关启动。 |
| 跨项目与模型服务数据 | OPEN。共享资源可能跨项目传递上下文，仓库访问和模型服务数据处理权有独立约束。 | Core 定义数据政策和项目身份，Bridge 明确本地及模型服务数据流，G2 独立核验。 |
| 检查点和证据可移植性 | OPEN。原生检查点可能只可在同一厂商恢复，并受平台留存影响。 | 两轨验证 Engineering Checkpoint 的固定 SHA、补丁、哈希、权限和接收方复算。保留失败、迟到及冲突记录。 |
| 原 E06-A 与历史结项误读 | 仅准备，本轮不执行。E05-C 综合 PARTIAL / CLOSED 及原测试失败并存。 | 以历史记录保留原裁决。新方案若借用准备资产，另建任务并逐段授权。 |

来源：[V4.0 阶段归档](../history/v4/archive.md)、[E04 限定验收](https://github.com/waynewayne893/ai-workflow-sandbox/issues/6)、[E05-C 最终裁决](https://github.com/waynewayne893/ai-workflow-sandbox/issues/8#issuecomment-7402934409)。能力约束见[共享契约](shared-contract.md)。
