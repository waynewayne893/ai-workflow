# WF5-Core Architecture Baseline v0.2-draft

状态为 G0.3 工程候选。D01–D07 与 DEC-002 的批准范围见[决策登记](decisions.md)。共享契约版本为 `0.2.0-draft`，待双轨审查和 Human 批准。交付记录见 [WF5-CORE-G0-001](https://github.com/waynewayne893/ai-workflow/issues/3)。

## 目标与部署边界

系统服务多个项目及多个执行、研究和复核节点。项目可分解为具有依赖的阶段和任务，同一 Agent 可在隔离边界内服务多个项目。项目间共享可调度资源，分别维护上下文、工作区、会话、状态和授权。同一逻辑任务任一时点最多一个活动执行所有者。独立审查使用独立的关联任务及固定候选输入。

云端候选执行节点为 Codex Cloud、Grok Build 与 Antigravity。优先研究各自现有原生入口。Windows 在线且达到准入条件时，可按任务加入本地执行与弹性代工。云端基础链路在 Windows 离线时应继续可用。DSH Full SDK 是 Bridge 的优先研究路线，OpenCode 是第一替代候选。Core 的任务、停止、证据和权限语义保持宿主无关。当前每个 DSH Runtime 最多一个活动任务，DSH 本地节点并发上限为 1。

## 决策层与确定性控制层

| 单元 | 责任和边界 |
| --- | --- |
| Human | 批准目标、具体授权、费用、关键选型、合并和最终验收。 |
| ChatGPT Strategic Brain | 定义战略、验收和取舍，依据固定证据独立审查工程交付。 |
| Codex Engineering Brain | 核对固定输入与授权、拆分任务、维护依赖、核查证据并交接。自身执行的成果交独立节点复核。 |
| Task Registry / State Store | 保存任务、授权引用、依赖、活动所有权、Dispatch Intent 和结果指针。先研究 GitHub 原生原子状态方案，满足冲突与恢复要求后再选型。 |
| Dispatcher | 根据依赖、能力、授权、资源和优先级选择执行入口。只有取得唯一认领并持久化启动意图后才提交。缺可靠证据时冻结接管。 |
| Policy Guard | 在读取与传输数据、启动、写入和接续前核对授权、数据政策、隔离、能力准入与资源。Human 决策需能追溯到可信来源。 |
| Provider Adapter / 执行节点 | 将原生会话、运行标识、事件与停止证据映射到[共享契约](shared-contract.md)。节点在任务授权的工作区内执行。 |
| Evidence Store / Verifier | 将输入、候选、测试与运行记录绑定到同一尝试。保存失败与复核记录，支持独立读回。GitHub 保存正式任务和版本化资产。 |
| Workbench | 优先提供只读项目、依赖、占用、运行、风险、证据和状态视图。未知值显示 UNKNOWN，任何控制操作需另行设计与批准。 |

典型路径为 Human 授权与 ChatGPT 定义任务 → Codex 建立固定工程任务 → 控制层校验并认领 → Adapter 调用原生节点 → 证据归档、确定性核验 → ChatGPT 独立审查 → Human 验收。GitHub Issue 是工程入口。平台运行、独立复核与人工验收各有记录。GitHub Actions 可作为未来经授权的确定性验证载体。

## 原子状态研究与实施限制

GitHub Issues、评论和并发组已经有历史的受监督证据。Issue 开启状态与评论读回无法证明原子认领。G0-003 需比较 GitHub 原生候选状态操作的条件更新、旧写入者隔离、持久性、陈旧读、重复事件、响应丢失及重启对账，再确定是否存在可用方案。原生机制不足时记录缺口，新增基础设施须另外批准。G0.3 仅交付文档，控制层、各 Adapter 和工作台均属架构候选。

接口和边界详见[双轨协作](tracks.md)、[共享契约](shared-contract.md)、[风险登记](risks.md)和[阶段路线](roadmap.md)。V4 的证据与范围见[阶段归档](../history/v4/archive.md)。
