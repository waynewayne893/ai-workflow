# D10 — Resource, Risk Waiver & Delivery Governance (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX05` · **Human Decision**: `WF5-DEC-20261206-015`
> **Authorization**: `R2 Engineering + Restricted Remote Delivery`
> **Resource Policy**: `SUBSCRIPTION_PREFERRED / HUMAN_MONITORED`

---

## 1. 执行资源与禁区遵循声明

- **使用环境**: 依托既有 Antigravity 订阅路径与本地云端沙箱完成设计与全部回归；全过程使用标准库 `python3 -B`、`sqlite3` 与 `git`。
- **禁止项零触发确认**:
  - 真实 DeepSeek Runtime 启动次数: `0`
  - 外部付费模型 API / 自动充值 / 新增额度采购: `0`
  - 新依赖安装或权限扩展: `0`
  - Subagent / Swarm / 主动调用 Cursor·Claude·GrokBuild·DSH: `0`
  - PR 创建、分支合并、Issue 编辑/评论、GitHub App/Webhook/Ruleset 修改、Shared Contract 改动: `0`
- **实际消耗度量**: 对话订阅后端与远端被动监听所产生的实际计费由 Human 账户侧监管，`ACTUAL_RESOURCE_USAGE = UNKNOWN`。

---

## 2. 交付预检结果与 Human 风险豁免 (§9.1–§9.2)

[github-preflight-readonly.txt](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/github-preflight-readonly.txt) 与 [remote-preflight.txt](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/remote-preflight.txt) 在交付前实测：

| 预检项 | 只读观测结果 | 治理/豁免处置 |
| --- | --- | --- |
| 目标远端分支 `refs/heads/fix/wf5-core-g0-003-a-fix05` | 远端不存在（`git ls-remote origin` 为空） | 允许**一次**正常非强制新建推送 (`--no-force`) |
| 仓库写入权限与 PR / Workflows | `permissions.push=true` · `workflows.total_count=0` · `open_prs=[]` | 符合推送前置，无误开 PR |
| 分支规则集查询 (`/rules/branches/...`) | `HTTP 403 Forbidden` (GitHub Pro / public repo restriction) | 已包含在 `WF5-DEC-20261206-015 §9.1` 针对本指定分支的书面风险豁免 |
| 仓库 Webhook 查询 (`/hooks`) | `HTTP 403 Resource not accessible by integration` | 已包含在 `WF5-DEC-20261206-015 §9.1` 书面风险豁免 |
| `check-suites` / `check-runs` 查询 | 在当前 OAuth 集成下返回 `HTTP 403 Resource not accessible by integration`；依据 `REVIEW-004` 已知存在 Cursor/Claude 被动推送监听及其潜在不可观测耗费 | 仅记录当前接口受限及已知被动监听事实；“零可见运行或 403”不作为“零外部运行或零费用”的依据 |
| 保护引用状态 | `main` (`ed637c00...`)、`fix02`–`fix04`、`review-003`–`004`、`agy-001`–`002` 与固定输入一致 | 严禁被本任务更改 |

---

## 3. 时间语义约束与停止点

- **DB-02 交付前时间语义**: 仓库内交付的 [D11-db02-engineering-receipt.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D11-db02-engineering-receipt.json) 记录推送前受控状态（`execution="succeeded"`, `review="pending"`, `acceptance="pending"`, `delivery.status="pending_authorized_push"`, `remote_push_count=0`），**绝不为更新该状态产生第二次推送**。
- **推送后独立回执**: `git push -u origin fix/wf5-core-g0-003-a-fix05` 成功并完成 §10 读回核验后，由独立会话回复 `WF5-CORE-G0-003-A-FIX05-REMOTE-DELIVERY-001` 记录真实远端状态，并停止于 **`READY FOR FOCUSED INDEPENDENT REGRESSION REVIEW`**。
