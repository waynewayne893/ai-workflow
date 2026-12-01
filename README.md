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

R01 核验入口：[Codex Cloud](https://learn.chatgpt.com/docs/cloud)、[Antigravity Remote Agents](https://antigravity.google/docs/remote-agents)、[Grok Build Cloud Agents API](https://docs.grok.com/build/agents-window/cloud-agent/api/endpoints)、[DeepSeek API](https://api-docs.deepseek.com/)、[DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/tree/841f76d3c51966375ebed9b25512ebce4ac02079)。备用和参考的源码版本为 [Augani v0.7.1](https://github.com/Augani/agent-orchestrator/tree/8d9b897c49500e8e1b54ec8028352544db95618d)、[Spec Kit v1.4.5](https://github.com/github/spec-kit/tree/6ba8beefff8d6408cadd62038e92d459093e33a8)、[Codex Action v1.14](https://github.com/openai/codex-action/tree/306c6a196a99dcc6582530c396a19d2672d5e9ec)。

Cloud-first · GitHub-first · Local-on-demand · Reuse First · Native Integration First · Minimal Custom Development · Evidence-first · Human-in-the-loop · Model Independence · Token Efficiency。优先复用历史资产、原生集成、官方 SDK 和成熟方案，核对来源、许可证、安全、权限和适用性后再引入。

## 接续

依次读取 [协作协议](AGENTS.md)、[当前交接](HANDOFF.md) 与相关证据。使用 [工程任务模板](.github/ISSUE_TEMPLATE/engineering-task.md) 建立任务，并参照 [首个 PoC 设计](docs/poc/first-cloud-handoff.md) 准备验证。[V3 用户指南](docs/history/v3/PERSONAL-WORKFLOW-USER-GUIDE.md)保留原始字节，仅供历史参考。
