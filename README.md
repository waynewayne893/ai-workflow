# AI Workflow V4.0 — Dual-Brain Architecture

本仓库是 AI Workflow V4.0 的正式工程成果与状态来源。本次提交建立最小工程基线；架构描述为设计目标，不表示各项能力已实现、部署或验收。

## 架构与职责

- 用户：最高决策与授权主体。
- ChatGPT：战略大脑；Codex Brain：工程大脑。
- Gemini、Grok：独立认知与审查。
- Codex Workers、Cursor、Antigravity、DSH：四大核心执行 Agent；Grokbot、ZCode、AutoClaw 按需补充。
- DeepSeek API：独立按量计费的弹性资源，实际运行能力待验证。
- GitHub：正式工程成果与状态的权威来源；Google Drive：备份与灾难恢复；Windows：仅按需本地执行。

## 原则

Cloud-first · GitHub-first · Local-on-demand · Reuse First · Native Integration First · Minimal Custom Development · Evidence-first · Human-in-the-loop · Model Independence · Token Efficiency。优先评估成熟开源项目、官方 SDK、插件和可配置部署方案，核验许可、安全与适用性；不为复用而跳过审查。

保留独立判断、前置风险识别、分级权限、证据验收与授权范围内的工程自主决策。高风险动作以明确授权为准；设计、历史试验和自报 PASS 不等于当前能力或人工验收。

## 接续

先读 [AGENTS.md](AGENTS.md) 与 [HANDOFF.md](HANDOFF.md)。[V3 用户指南](docs/history/v3/PERSONAL-WORKFLOW-USER-GUIDE.md)是原样保留的历史资料，不是 V4 当前能力说明。
