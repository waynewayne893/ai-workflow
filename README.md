# AI Workflow V4.0 — Dual-Brain Architecture

本仓库是 V4 工程决策、协议和交接的权威来源。当前运行证据和待验证项见 [HANDOFF.md](HANDOFF.md)。

## 架构与职责

| 角色 | 职责 |
| --- | --- |
| 用户 | 最高决策与授权主体。批准权限例外，决定合并和最终验收。 |
| ChatGPT Strategic Brain | 确定目标、优先级、约束和战略取舍，审阅关键证据与选型变更。 |
| Codex Engineering Brain | 核对基线和权限，拆分任务，选择执行节点，核查证据并交接。担任执行节点时，另由独立节点复核其产出。 |
| Codex Cloud / Workers | 在云端仓库环境中执行有范围的工程任务，交付补丁、测试和运行证据。 |
| Antigravity Remote Agents | 优先验证的独立云端节点，用于复算、交叉检查和独立研发。 |
| Cursor / Grok Build | 原生事件监听和工程研发。完成账户、GitHub App 和接口核验后再接通事件。 |
| DSH | 核心弹性执行节点。先独立验证 DeepSeek API 的推理能力，再验证隔离 DeepSeek Harness 的文件与工具执行。 |

Gemini、Grok 是独立认知和审查节点。Grok 的审查角色与 Cursor / Grok Build 的工程执行角色分别记录。Grokbot、ZCode、AutoClaw 按需补充。Google Drive 用于备份和灾难恢复，Windows 只在确有本地依赖时使用。

## 技术选型决策 · DB-00-R01 / R05

2026-12-01，战略层通过 R01 静态选型并冻结首版路线。适用基线为 `ed7c043c275b8990a4e9a31b9cd562ff6669aa73`。

- **GitHub Issues** 统一记录任务、授权、交接和验收。**GitHub Actions** 提供确定性测试、事件、运行日志和产物。厂商原生节点负责 Agent 执行。
- 保留 Augani 为备用 CLI 编排方案。仅借鉴 GitHub Spec Kit 的适用模板。Codex Action 留作后续独立 API 认证路线。
- 暂缓第三方 Orchestrator、n8n、常驻服务和额外数据库。首个任务可以用现有托管节点和一次性 runner 接续。模型 API、Agent Harness、运行环境和跨节点编排分别选型、分别验收。
- 变更冻结路线时，在 Issue 记录触发需求、原生方案的缺口、证据和取舍，经战略层裁决后更新本节。

Cloud-first · GitHub-first · Local-on-demand · Reuse First · Native Integration First · Minimal Custom Development · Evidence-first · Human-in-the-loop · Model Independence · Token Efficiency。优先复用历史资产、原生集成、官方 SDK 和成熟方案，核对来源、许可证、安全、权限和适用性后再引入。

### R01 证据索引

以下继承 2026-12-01 的 R01 静态选型报告。报告保存在本次会话中，仓库收录此索引。发布列保留当时所见标签或包版本，源码列固定实际静态审查的 HEAD。R01 检查了关键入口、许可证和代表性依赖，运行验证和完整供应链审计仍未完成。

| 候选 | 发布记录与许可证 | 静态审查快照 | 取舍及未验证事项 |
| --- | --- | --- | --- |
| Augani/agent-orchestrator | `v0.7.1` · MIT | [`8d9b897` · CLI 作业源码](https://github.com/Augani/agent-orchestrator/blob/8d9b897c49500e8e1b54ec8028352544db95618d/plugins/agent-orchestrator/scripts/cli_agent_job.py) | 保留为 CLI 备用。现有 CLI 的认证、版本适配和跨宿主接续待实测。 |
| Enderfga/claw-orchestrator | `v8.0.4` · MIT | [`c414d9b` · 入口与会话源码](https://github.com/Enderfga/claw-orchestrator/tree/c414d9bdf67d6c72a6baac3c8c5da0d47db2a050) | 首版不引入。会话和嵌入式服务增加状态与宿主权限，隔离及日志迁移待验证。 |
| aa-blinov/agent-orchestrator | `v0.4.5` · MIT | [`a289fea` · MCP 桥源码](https://github.com/aa-blinov/agent-orchestrator/blob/a289fea9e641a9ef7988130ddb5ab892ec8cefa9/src/agent_orchestrator.py) | 首版不引入。内建 CLI 覆盖不足，宿主凭据隔离及云端运行生命周期待验证。 |
| github/spec-kit | [`v1.4.5` 发布提交 `6ba8bee`](https://github.com/github/spec-kit/tree/6ba8beefff8d6408cadd62038e92d459093e33a8) · MIT | [`c46859e` · 模板与 CLI](https://github.com/github/spec-kit/tree/c46859e917409c58cf7ad2253866a9039cb8d75e) | 只借鉴适用模板，未安装或验证与四节点的实际适配。 |
| deepseek-ai/deepseek-harness | [npm `latest` 为 `0.2.2-rc.5`](https://www.npmjs.com/package/@deepseek-ai/dsh) · MIT | [`841f76d` · `0.2.3-alpha.3` 源码](https://github.com/deepseek-ai/deepseek-harness/tree/841f76d3c51966375ebed9b25512ebce4ac02079) | 保留独立 DSH 验证路线。API 认证、宿主隔离及默认会话日志上传配置待核验。 |
| openai/codex-action | [`v1.14` 发布提交 `306c6a1`](https://github.com/openai/codex-action/tree/306c6a196a99dcc6582530c396a19d2672d5e9ec) · Apache-2.0 | [`4aac6da` · Action 定义](https://github.com/openai/codex-action/blob/4aac6da4b686168e147798ca841cf64ff0f027b8/action.yml) | 保留独立 API 认证路线。项目凭据、CI 沙箱和实际费用待验。 |
| agentclientprotocol/agent-client-protocol | [`schema-v1.35.0` Schema 发布](https://github.com/agentclientprotocol/agent-client-protocol/releases/tag/schema-v1.35.0) · Apache-2.0 | [`cf69bdd` · 协议与 schema](https://github.com/agentclientprotocol/agent-client-protocol/tree/cf69bdd579bcf737bedb9be8ef6f7c379778fd57) | 保留为适配标准。实际协议线为 `1`，各节点能力协商和会话互操作待实测。 |

原生路径核验入口：[Codex Cloud](https://learn.chatgpt.com/docs/cloud)、[Antigravity Remote Agents](https://antigravity.google/docs/remote-agents)、[Grok Build Cloud Agents API](https://docs.grok.com/build/agents-window/cloud-agent/api/endpoints)、[DeepSeek API](https://api-docs.deepseek.com/)。

## 接续

依次读取 [协作协议](AGENTS.md)、[当前交接](HANDOFF.md) 与相关证据。使用 [工程任务模板](.github/ISSUE_TEMPLATE/engineering-task.md) 建立任务，并参照 [首个 PoC 设计](docs/poc/first-cloud-handoff.md) 准备验证。[V3 用户指南](docs/history/v3/PERSONAL-WORKFLOW-USER-GUIDE.md)保留原始字节，仅供历史参考。
