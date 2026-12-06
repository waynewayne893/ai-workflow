# D10 — Preflight、资源合规与历史门禁清单

- **Review Node**: `WF5-CORE-G0-003-A-AGY-001`
- **Engineering Authorization**: `WF5-DEC-20261206-002` (`APPROVED / ACTIVE`, `R2 — SCOPED ISOLATED ENGINEERING VERIFICATION`)
- **Resource Policy**: 仅使用 Human 已批准的现有 Google AI Pro 订阅权益。

---

## 1. Preflight 与运行环境实测记录

| 核验项 | 实测结果 | 合规性 |
| --- | --- | --- |
| 执行环境身份与主机 | `antigravity` · `Linux devbox 6.18.65 #1-NixOS SMP PREEMPT_DYNAMIC x86_64 GNU/Linux` | **PASS** |
| Python / SQLite 版本 | `Python 3.12.16` · `sqlite3 module 2.6.0` / `SQLite 3.45.1`（均已预装，无安装动作） | **PASS** |
| Git / Checksum / Archive 工具 | `git 2.56.1` · `sha256sum (GNU coreutils) 9.4` · `/usr/bin/zip` · `gh 2.103.3` | **PASS** |
| 正式工作区隔离 | `/home/antigravity/waynewayne893/ai-workflow` 全程处于干净 `main` (`ed637c00109c206803b13dba512c190bf22c820f`)；所有运行在 `<ART_DIR>/scratch/` 与 `<ART_DIR>/wf5-core-g0-003-a-agy-001/` 隔离执行 | **PASS** |
| GitHub 访问范围 | 仅使用已有原生只读 Git/GitHub CLI 获取 `feat/wf5-g0-003-atomic-state-mock` 与对比基线/Bridge 参考；已移除临时 clone `origin` | **PASS** |

---

## 2. 禁止项与副作用合规核查

| 禁止项 | 实际执行记录 | 状态 |
| --- | --- | --- |
| 额外购买 / 自动充值 / 额度重置 / 付费外部模型 API | **0 次**；`credits / billing = UNKNOWN`（不因未购买外推实际费用为零） | **PASS** |
| 安装或升级依赖 | **0 次**（纯 Python 标准库 `sqlite3` / `unittest` / `threading` / `ast` / `zipfile`） | **PASS** |
| 新建凭据或扩大权限 | **0 次** | **PASS** |
| 启动其他子 Agent / 下游 Agent / 真实 Runtime | **0 次**（无 subagent，无真实 DSH / Codex / Claude 运行） | **PASS** |
| GitHub 远端写入（Push / PR / Issue 评论 / 建或删分支 / 合并） | **0 次**（将核对前后 `ls-remote` 确认完全未变） | **PASS** |
| 自动修复候选或合并 Core Mock 与 Bridge Mock | **0 次**（发现 D05 缺陷仅登记反例证据并停止于 `REQUEST CHANGES`） | **PASS** |
| 修改正式 `Shared Contract` 或历史门禁 | **0 次** | **PASS** |

---

## 3. 保留的 11 项历史治理门禁（全部原样保持）

1. `Shared Contract`: `0.3.0-draft / NOT FROZEN`
2. `Bridge B2`: `LIMITED ACCEPTED / CLOSED`
3. `DSH-M02/M03 Implementation`: `NOT AUTHORIZED`
4. `G0-003-B`: `NOT AUTHORIZED`
5. `P1-DSH-APPROVAL`: `OPEN`
6. `WF5-BR-R09`: `OPEN`
7. `WF5-G0-001-R3-DEVIATION-001`: `OPEN`
8. `DSH Engineering Write / E05-D`: `BLOCKED`
9. `E04-C`: `DEFERRED`
10. `CAP-C04`: `DEFERRED / NON-BLOCKING`
11. `Real Runtime Admission / Production Deployment`: `BLOCKED`
