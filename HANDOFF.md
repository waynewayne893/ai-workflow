# 当前交接

## 基线与既有结论

正式仓库为 `waynewayne893/ai-workflow`，验收基线为 `ed7c043c275b8990a4e9a31b9cd562ff6669aa73`。R05 开始时，云端独立检出的 `work`、远端 `main` 与远端默认 HEAD 均指向该提交，工作区干净。

下表验收结论来自战略层在 FIX01 的交接。仓库链接供复核相关工程事实，验收决定以该交接为来源。

| 记录 | 状态 | 验收范围与证据 |
| --- | --- | --- |
| DB-00-R01 | PASS | 限定静态技术选型。原生能力与七个候选的关键源码见 [README 的选型与证据索引](README.md#r01-证据索引)。账户权益、认证调用和端到端调度待实测。 |
| DB-00-R02 | PASS | 限定历史资产迁移预检。依据战略层交接，未取得独立远端验收记录，也未对全部历史资产完成安全审计。 |
| DB-00-R03 | PASS | 限定 GitHub 最小基线迁移。战略层独立核验了远端五个文件、合计 7,978 字节、初始 Commit SHA 和历史指南哈希。可从 [验收基线](https://github.com/waynewayne893/ai-workflow/tree/ed7c043c275b8990a4e9a31b9cd562ff6669aa73) 复核版本与文件树。 |
| DB-00-R04 | PASS | 限定 Codex Cloud 工程上下文恢复与基础执行。Cloud 读回指定提交和四份文档，四份哈希与战略层独立读取一致。Git、Python、Node 基础执行及 Docker 客户端和服务端查询可用。 |
| DB-00-R05 | PARTIAL | 战略层已静态通过核心架构、DB-01 职责与风险分级、DB-02 协议和首个 PoC 场景。[被审查提交](https://github.com/waynewayne893/ai-workflow/commit/63b05848ce978f3b9c2740dc372d88eabc0eff94) 为 FIX01 的整改起点，综合状态待最终独立验收。 |

[V3 用户指南](docs/history/v3/PERSONAL-WORKFLOW-USER-GUIDE.md) SHA-256 为 `036524dca36be56c6fa0151ef8bd3905f02940f24cc499678aa7ad246677e25e`。V3 的受监督本地非生产能力、一次经授权的测试仓库写入试验和未开通自动接单的状态属于历史记录。先继承任务约束、证据校验和接管习惯，其余协议或脚本按实际需求和授权评估。

## 阶段路线

设计通过和工程运行通过分别记录。DB-00-R04 的云端接续证据可供 DB-03 使用，DB-03 仍需按阶段运行验收。

| 阶段 | 目标 | 设计与运行状态 |
| --- | --- | --- |
| DB-01 | 双大脑职责设计 | 职责与风险分级已通过静态审查，实际运行待验。 |
| DB-02 | 最小共享协作协议 | 协议已通过静态审查，真实任务、证据写回与接管待验。 |
| DB-03 | Codex 工程大脑自主执行验证 | 已有 R04 基础执行证据及首个 PoC 设计，阶段运行待授权和验收。 |
| DB-04 | 跨厂商最小协作闭环 | 首个 PoC 场景设计已通过静态审查，第二厂商独立复核与闭环待验。 |
| DB-05 | Grok Build、Antigravity、DSH 等原生集成 | 入口与路线已静态选定，账户认证、事件和隔离 Harness 待实测。 |
| DB-06 | 跨模型接管与故障恢复 | 共享协议已有接管规则，真实跨模型接管和恢复待验。 |
| DB-07 | 资源效率与稳定性评估 | 待收集实际用量、重试及稳定性数据，尚无阶段运行结果。 |
| DB-08 | 阶段验收与归档 | 待汇集各阶段运行证据、独立复核结果和人工验收决定。 |

## 网络与 Cursor 迁移

R05 确认当前 Codex Cloud 的受限网络策略生效，GitHub Git 只读路径可用。R01 测得从该云端环境直连 `api.github.com`、OpenAI、Cursor、Gemini 和 DeepSeek API 的代理返回 `CONNECT 403`。这些直连路径保留为 **BLOCKED（R01 实测）**。GitHub Git / raw 源码和另一路读取的官方文档已核验。未来从 Actions 或厂商运行环境分别核验网络和账户权限。

2026-11-30 厂商公告将 Cursor 品牌并入 Grok Build，部分文档已迁移。公告要求自 2026-12-07 起改用 `@Build`。首次接入前，核验现有套餐与配额、GitHub App 安装及仓库范围、事件来源和权限、API 端点及密钥类型、真实 Agent ID / run ID 和取消方式。验证自动创建分支或 PR 的行为符合授权，再启用原生事件。 [迁移公告](https://forum.cursor.com/t/cursor-is-now-grok-build/179623) · [Cloud Agents API](https://docs.grok.com/build/agents-window/cloud-agent/api/endpoints)

## 下一阶段与未验证项

- 独立验收 R05-FIX01，再决定是否纳入正式基线。执行前重新核对远端 HEAD、任务授权和本文件。
- [首个 PoC](docs/poc/first-cloud-handoff.md) 仅完成设计。另行批准隔离测试仓库、合成数据、工作流写入、一次性触发及厂商仓库授权。确认 Antigravity Remote Agents 现有个人套餐权益、区域可用性、私有仓库访问及运行证据入口。不可用时再评估 Cursor / Grok Build 复核路径。
- 四核心节点的完整互操作、真实 GitHub 事件消费、重复投递、跨平台失败接管和厂商运行证据尚待实测。Codex Action 的独立 API 认证、DeepSeek API 与隔离 DSH、DSH 会话日志配置、配额和费用也各自待验。
- Google Drive 备份、灾难恢复和需要 Windows 的历史组件按独立任务验证。
