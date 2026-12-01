# 当前交接

## 基线与既有结论

正式仓库为 `waynewayne893/ai-workflow`，验收基线为 `ed7c043c275b8990a4e9a31b9cd562ff6669aa73`。R05 开始时，云端独立检出的 `work`、远端 `main` 与远端默认 HEAD 均指向该提交，工作区干净。

| 记录 | 可沿用的结论和证据范围 |
| --- | --- |
| DB-00-R01 | 静态选型已通过战略验收。原生能力与候选关键源码已核验，正式取舍见 [README](README.md)。账户权益、认证调用和端到端调度仍需实测。 |
| DB-00-R02 | 当前交接材料、基线和本仓库 Issue 检索没有取得单独的验收记录。保持待补证，不代填结论。 |
| DB-00-R03 | 战略层报告限定范围验收通过。本交接未取得可继续细分 R03 范围的独立记录。 |
| DB-00-R04 | 战略层确认限定范围验收。Codex Cloud 已从 GitHub 读取基线，确认完整 HEAD、五文件树和四份指定文档。Git、Python 和 Node 可执行，Docker 客户端及服务端查询可用。核验范围为工程接续和基础执行条件。 |
| DB-00-R05 | 冻结决策、DB-01 / DB-02 协议、任务模板和 PoC 设计已在云端工作区形成审查稿。待审查并进入远端基线。 |

据战略层交接，四份基线文档的哈希已与 GitHub 独立计算结果交叉比对。[V3 用户指南](docs/history/v3/PERSONAL-WORKFLOW-USER-GUIDE.md) SHA-256 为 `036524dca36be56c6fa0151ef8bd3905f02940f24cc499678aa7ad246677e25e`。V3 的受监督本地非生产能力、一次经授权的测试仓库写入试验和未开通自动接单的状态属于历史记录。先继承任务约束、证据校验和接管习惯，其余协议或脚本按实际需求和授权评估。

## 网络与 Cursor 迁移

R05 确认当前 Codex Cloud 的受限网络策略生效，GitHub Git 只读路径可用。R01 测得从该云端环境直连 `api.github.com`、OpenAI、Cursor、Gemini 和 DeepSeek API 的代理返回 `CONNECT 403`。这些直连路径保留为 **BLOCKED（R01 实测）**。GitHub Git / raw 源码和另一路读取的官方文档已核验。未来从 Actions 或厂商运行环境分别核验网络和账户权限。

2026-11-30 厂商公告将 Cursor 品牌并入 Grok Build，部分文档已迁移。公告要求自 2026-12-07 起改用 `@Build`。首次接入前，核验现有套餐与配额、GitHub App 安装及仓库范围、事件来源和权限、API 端点及密钥类型、真实 Agent ID / run ID 和取消方式。验证自动创建分支或 PR 的行为符合授权，再启用原生事件。 [迁移公告](https://forum.cursor.com/t/cursor-is-now-grok-build/179623) · [Cloud Agents API](https://docs.grok.com/build/agents-window/cloud-agent/api/endpoints)

## 下一阶段与未验证项

- 审查 R05 diff，择机纳入正式基线。执行前重新核对远端 HEAD、任务授权和本文件。
- [首个 PoC](docs/poc/first-cloud-handoff.md) 仅完成设计。另行批准隔离测试仓库、合成数据、工作流写入、一次性触发及厂商仓库授权。确认 Antigravity Remote Agents 现有个人套餐权益、区域可用性、私有仓库访问及运行证据入口。不可用时再评估 Cursor / Grok Build 复核路径。
- 四核心节点的完整互操作、真实 GitHub 事件消费、重复投递、跨平台失败接管和厂商运行证据尚待实测。Codex Action 的独立 API 认证、DeepSeek API 与隔离 DSH、DSH 会话日志配置、配额和费用也各自待验。
- Google Drive 备份、灾难恢复和需要 Windows 的历史组件按独立任务验证。
