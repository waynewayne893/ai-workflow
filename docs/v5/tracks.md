# Core / Bridge 双轨协作

| 轨道 | 负责范围 | G0 交接材料 |
| --- | --- | --- |
| Track A · WF5-Core | 整体架构、云端节点、多项目调度、权限治理、共享协议维护及联合验收协调。 | 架构草案、任务和状态语义、授权与证据规则、接口变更影响与阶段门禁。 |
| Track B · WF5-Bridge | 本地 Harness 选型、自用插件、适配与工作区隔离、审批安全、生命周期与弹性代工研究。 | 固定版本技术证据、能力缺口、停止证明方案、与候选共享契约的差异和反审查。 |

两轨按各自授权推进。Core 按 Global Ownership Key 裁定全局认领与释放，并维护共享契约的单一候选。Bridge 负责本地执行 Journal、Runtime 生命周期及检查点，消费 Core 授予，按任务、Stage、Attempt、节点及所有权版本校验本地执行权。授予缺失、陈旧、冲突或无法确认时拒绝启动。本地状态不能授予或释放全局所有权。双方影响接口、数据或安全边界的改动须进入同一变更记录。 [共享契约](shared-contract.md)

## 接口评审与变更

1. 提议轨记录版本、来源、字段或状态变化、失败语义、兼容影响、待验证项与证据。Core 维护单一候选契约。
2. 对方复核反例、版本兼容与权限边界，特别核对启动失联、延迟事件、停止未知、凭据范围和模型数据流向。未解决分歧进入[风险登记](risks.md)。
3. 双轨完成共同审查并由 Human 明确批准后，才冻结指定版本。运行、写入、部署或开放准入需按[路线门禁](roadmap.md)取得另行授权。

`WF5-B1-SYNC-001` 与 `WF5-JOINT-G0-002` 保留为历史设计输入。`WF5-JOINT-G0-004` 接受 Bridge 的 `WF5-JOINT-G0-003` 为设计修订输入，合并至 `0.3.0-draft`。联合 G0 仍在进行，候选仍待完整兼容性审查与 Human 批准。 [联合裁决](https://github.com/waynewayne893/ai-workflow/pull/4#issuecomment-7416392759)

`WF5-JOINT-G0-005` 与 `WF5-JOINT-G0-006` 确认 Core 权威与 Bridge 本地投影。完整版 `WF5-JOINT-G0-008` 保留 FIX01 八项限定文档整改通过的结论，并判定跨 Stage 排他冲突阻塞固定版的 G0-001 最终文档验收。Core 在 `WF5-JOINT-G0-009` 裁定以 FIX02 修正任务级所有权键、统一不变量与 B2 用例。FIX02 候选待独立复审及 Human 验收。 [联合修订裁决](https://github.com/waynewayne893/ai-workflow/pull/4#issuecomment-7417298661)

## B1 限定证据与宿主候选

- **B1-E01 · PARTIAL / ACCEPTED / CLOSED。** Human 限定验收本地环境盘点。Bridge 报告 DSH `0.2.2-rc.5`，上游参考源码 `9c2670d3bce5275e0d1610272958121af87787bb`，Windows 11 Home 21H2（Build 22000）。界面显示账号已登录、Auto Review 与 Session Log 上传开启、五个可见调度任务已暂停。当前 PATH 未找到 DSH CLI。证据限于所见界面及查询，实际认证路线、已装插件版本、SDK 运行兼容性及全局运行状态仍为 `UNKNOWN` 或 `UNVERIFIED`。静态参考中的 `deepseek-official` 与 `deepseek-account` 是不同认证路线。登录状态无法证明额度、费用或数据资格。
- **B1-R07 · 静态研究。** Codex-DSH Collab 固定源码 `abdc2368bdbc0b74cb58cd83e27254da8dc4784a` 报告四项静态发现：持久化失败仅记录警告、Prompt 提交异常后清除 `requestId`、取消后直接标记 `idle`、请求去重记录按 TTL 清理。Core 接收这些发现作为设计修订与负向验收输入，独立运行复现与实际影响仍待验证。Clutch Worktree 和 Usage Billing 仅提供工作区管理与用量采集参考。工作树独立性、真实账户额度及全局幂等、停止和权限控制分别验证。
- **Runtime 候选。** DSH Full SDK 为优先研究候选，OpenCode 为第一替代。两份固定 DSH 参考版本缺独立 Session Cancel RPC，其 Runtime Shutdown 为静态核验，进程树、后台 Job 停止与 SDK 运行兼容性待证。OpenCode 固定审查版本具备独立中断入口，异步清理仍需停止核验。DSH 初版每 Runtime 一个任务、本地节点并发上限为 1。参考 Minimal SDK 默认 Full Access，暂不优先，Auto Review 不充当 Human 授权来源。
- **WF5 Restricted Profile。** 研究独立受控 Profile，限定任务工作区、插件集合、凭据与数据范围，明确文件与网络权限、日志流向和进程生命周期。Windows Job Object 是生命周期控制候选，完整文件、网络和凭据隔离需要分别验证。当前宿主的安全支持风险为 `WF5-BR-R09 OPEN`。 [风险登记](risks.md) · [Microsoft Job Objects](https://learn.microsoft.com/en-us/windows/win32/procthread/job-objects)

Bridge 回报绑定审查版本、四维能力状态、证据来源、权限与资源边界以及未知项。DSH Engineering Write 与 E05-D 保持 `BLOCKED`，P1-DSH-APPROVAL 保持 `OPEN`。B2 纯合成 Mock 只列入候选计划，开发和测试由 Human 另行授权。 [阶段路线](roadmap.md#bridge-b2-mock-验收计划)
