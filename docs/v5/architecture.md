# WF5-Core Architecture Baseline

状态为 G0.3 FIX02 工程候选。D01–D07 与 DEC-002 的批准范围见[决策登记](decisions.md)。共享契约候选为 `0.3.0-draft`，待双轨审查和 Human 批准。 [WF5-CORE-G0-001](https://github.com/waynewayne893/ai-workflow/issues/3)

## 目标与部署边界

系统服务多个项目及多个执行、研究和复核节点。项目可分解为具有依赖的阶段和任务，同一 Agent 可在隔离边界内服务多个项目。项目间共享可调度资源，分别维护上下文、工作区、会话、状态和授权。同一逻辑任务任一时点最多一个活动执行所有者。Global Ownership Key `(project_id, logical_task_id)` 覆盖全部 Stage、Issue、Attempt、执行节点和轨道。Stage Key 记录阶段身份与依赖。独立审查使用独立关联任务、固定候选输入及独立实例。

云端候选执行节点为 Codex Cloud、Grok Build 与 Antigravity。优先研究各自现有原生入口。Windows 在线且达到准入条件时，可按任务加入本地执行与弹性代工。云端基础链路在 Windows 离线时应继续可用。DSH Full SDK 是 Bridge 的优先研究路线，OpenCode 是第一替代候选。Core 的任务、停止、证据和权限语义保持宿主无关。当前每个 DSH Runtime 最多一个活动任务，DSH 本地节点并发上限为 1。

## 决策层与确定性控制层

| 单元 | 责任和边界 |
| --- | --- |
| Human | 批准目标、具体授权、费用、关键选型、合并和最终验收。 |
| ChatGPT Strategic Brain | 定义战略、验收和取舍，依据固定证据独立审查工程交付。 |
| Codex Engineering Brain | 核对固定输入与授权、拆分任务、维护依赖、选择执行节点、核查证据并交接。 |
| Codex Worker / 其他执行节点 | 在授权工作区内执行明确范围的任务，交付候选与证据。Codex Brain 若兼任工程执行，登记为执行实例。独立审查使用单独关联任务、固定候选输入和独立实例，隔离执行会话、写入权限和审查裁决。 |

以下 11 项是逻辑职责。实现可合并到现有模块或沿用经验证的原生能力，部署方式由后续证据和审批决定。

| 逻辑组件 | 责任和边界 |
| --- | --- |
| Global Control Plane | 维护跨项目优先级、资源协调与全局任务所有权。Core 按 Global Ownership Key 裁定唯一认领与受控释放。Task Registry / State Store 记录身份、依赖、授权引用、占用、所有权版本和结果指针，认领与释放需有独立证据。 |
| Project Harness | 登记稳定项目 ID、项目级边界及工程入口，维护任务依赖、阶段状态与动态团队成员及其角色，控制项目之间的工作区与上下文关联。 |
| Context Harness | 从经授权来源组装任务所需的最小上下文，绑定版本化记忆、来源与访问范围。按固定版本和权限恢复，避免跨项目继承会话或私有资料。 |
| Task Contract | 统一任务身份、固定输入、授权、数据政策、依赖与验收标准，关联工程 Issue 与证据。 |
| Adaptive Dispatcher | 根据依赖、能力、资源、授权和优先级选择入口，核验任务级唯一认领，持久化 Intent 后启动，并管理各 Attempt 的路由、取消、对账、停止和接续。旧占用未受控释放前，其他 Stage 零启动。 |
| Capability Registry | 按版本和环境登记能力四维、可用性、原生接口限制及准入证据，为符合任务范围的替代节点提供依据。 |
| Resource Manager | 关联厂商账户、共享资源池、跨项目预算和并发约束，按优先级分配容量、分流与保留占用。记录来源、观测时间及故障域，未知额度保持 `UNKNOWN`。 |
| Checkpoint Manager | 生成、校验和持久化 Runtime 或 Engineering Checkpoint，记录固定输入、完整性和接收方访问证据，支持同宿主恢复与经授权的跨 Agent 接续。 |
| Policy Guard | 在读取、传输、启动、写入与接续前校验授权有效期和撤销、数据资格、凭据隔离、能力准入与资源边界，保存可追溯的审批证据。 |
| Verification Harness | 可重复地核验输入、候选、测试和运行证据，保存失败记录，支持独立复核与阶段验收。 |
| Observability | 汇总 Execution Journal、原生事件、停止证据与对账差异，记录资源消耗、预算与效率统计、数据来源和审计轨迹。缺证据的指标保持未知。 |

| 执行与交互边界 | 责任 |
| --- | --- |
| Provider Adapter / 执行节点 | 将原生会话、运行标识、事件与停止证据映射到[共享契约](shared-contract.md)。节点在任务授权的工作区内执行。Bridge 校验 Core 授予的任务、阶段、Attempt、节点和所有权版本，本地执行权仅为该授予的投影。 |
| GitHub / Evidence Store | 保存正式任务、版本化资产及可复核证据。原生执行状态、持久化 Journal 和原子认领能力分别核验。 |
| Workbench | 优先提供只读项目、依赖、占用、运行、风险、证据和状态视图。未知值显示 UNKNOWN，任何控制操作需另行设计与批准。 |

典型路径为 Human 授权与 ChatGPT 定义任务 → Codex 建立固定工程任务 → 控制层校验并认领 → Adapter 调用原生节点 → 证据归档、确定性核验 → ChatGPT 独立审查 → Human 验收。GitHub Issue 是工程入口。平台运行、独立复核与人工验收各有记录。GitHub Actions 可作为未来经授权的确定性验证载体。

**双脑容灾。** ChatGPT 或 Codex 不可用时，控制层可按既有批准执行确定性状态管理、去重、对账及常规路由。未启动任务可在现有授权明确覆盖时改派合格节点。已启动任务须证实原实例和下游停止、检查点可交接、授权仍有效且所有权已受控释放，再按契约接续。共享账户或基础服务可能使两个节点同时受限。缺合格节点、需新增战略决策或工程裁量、需扩权，或缺独立审查时，停在相应门禁并交 Human 裁定。

## 原子状态研究与实施限制

GitHub Issues、评论和并发组已经有历史的受监督证据。Issue 开启状态与评论读回无法证明原子认领。Execution Journal 持久化意图、运行事实与证据。G0-003 需核对 Journal 与任务级认领之间的事务边界，并比较 GitHub 原生候选操作的条件更新、旧写入者隔离、持久性、陈旧读、重复事件、响应丢失及重启对账。原生机制不足时记录缺口，新增基础设施须另外批准。G0.3 仅交付文档，控制层、各 Adapter 和工作台均属架构候选。

接口和边界详见[双轨协作](tracks.md)、[共享契约](shared-contract.md)、[风险登记](risks.md)和[阶段路线](roadmap.md)。V4 的证据与范围见[阶段归档](../history/v4/archive.md)。
