# E05-A-FIX02-REMEDIATION-REPORT（重启后最终版）

- 生成时间：2026-12-03T06:50:00-08:00（2026-12-03T14:50:00Z）
- 会话：session-c5a17ab9-f261-49fb-9477-1f9844f7b9d1
- 状态：授权范围内整改完成；镜像关闭已实际验证；E05-B Workspace 仍 BLOCKED
- 凭据：本文件不含任何 Token / Key / 私钥原文

---

## AUTHORIZATION_SCOPE — VERIFIED

**Human 批准的 4 项操作**
1. 设置 `DSH_GIT_MIRROR_PREFIX=off` 并重启 DSH → 已执行，重启后主进程环境已验证
2. 创建独立 E05-B Workspace（workspace-write + 人工审批）→ 目录已建，注册 BLOCKED
3. 临时暂停三个 active 调度 → 已执行，5/5 paused
4. 删除 GCM 第三方镜像配置 → 已执行并核验

**附加交付授权**：证据提交到 `waynewayne893/ai-workflow` 的专属分支 `e05-a-fix02-evidence`。已创建两个提交（预检 + 最终报告）；main 未触碰；未建 Issue/PR；未触发 Actions。

**未授权且未执行**：凭据创建/轮换/撤销；新增模型 API；插件源码修改；GitHub main 写入；组件安装/升级；镜像访问；额外探测。

---

## BEFORE_SNAPSHOT — VERIFIED

| 项 | 重启前 |
|---|---|
| DSH 版本 | 0.2.2-rc.5 |
| 主进程 | PID 13924，start 2026-12-03T05:57:27.491-08:00，parent=explorer.exe |
| 监听 | PID 3168 @ 127.0.0.1:6032 |
| 会话 / CWD | session-c5a17ab9… / `C:\Users\86191\Documents\deepseek-harness\default-workspace` |
| boot.json | okAt=2026-12-03T13:58:02.773Z，previousCrashes=0，bundleCount=18 |
| 当前会话权限 | sandbox/mode=danger-full-access（最后记录）；approval/policy=ask |
| Agent / Job | 仅 lead；0 Job |
| Workspace | 4 个已注册 |
| 镜像 env | Process/User/Machine 均未设置 |
| GCM 镜像项 | `credential.https://gh-proxy.com.provider=generic` @ `file:C:/Users/86191/.gitconfig` |
| 调度 | 3 active + 2 paused |

---

## SCHEDULER_ISOLATION — VERIFIED

按完整 ID + 标题 + rrule + 目标会话确认身份后，用原生 `schedule_edit` 设置 `active=false`；未删除、未重建、未改规则/目标/Prompt。

| 任务 ID | 标题 | 当前状态 | paused updatedAt | lastDelivery |
|---|---|---|---|---|
| schedule-1ad3203f-8442-4f79-a635-fb2557a10d19 | 每日Github AI 项目 | paused | 2026-12-03T14:30:13.891Z | 2026-12-03T13:57:36.311Z |
| schedule-ff95abe0-6c0b-429e-97b2-483c377f0631 | 每日科研简报 | paused | 2026-12-03T14:30:25.452Z | 2026-12-03T13:57:37.131Z |
| schedule-3d8bd593-f3b0-4466-82f0-9877fab56f01 | 每周人生问题 | paused | 2026-12-03T14:30:35.447Z | 2026-11-30T13:38:58.581Z |
| schedule-5e4c9f9b-c703-40c6-8dba-3d0cda4e28ab | GitHub-first 四仓库巡检 | paused（原有） | 2026-11-09T09:24:55.770Z | 2026-11-09T04:27:01.086Z |
| schedule-2dc8c3bd-4e59-45d5-a3f3-e7b644bcbaf2 | P7-2 自动接单轮询 | paused（原有） | 2026-11-09T09:22:53.930Z | 2026-11-09T09:17:47.520Z |

**重启后复核**：ACTIVE=0，PAUSED=5，TOTAL=5。
**补投核查**：两个目标会话的 `turn/start` 计数保持 32 / 28，未新增轮次；仅出现两条 `[SCHEDULE CHANGE]` 通知（内容明示“不是任务投递、无需动作”）与一条重启时 inbox 元数据记录，均未触发任务执行。
**恢复**：未自动恢复；恢复时间由 Human 决定。

---

## MIRROR_DISABLED_VERIFICATION — **VERIFIED**

| 检查 | 结果 | 状态 |
|---|---|---|
| User 作用域 | `HKCU:\Environment\DSH_GIT_MIRROR_PREFIX=off` | VERIFIED |
| 重启后主进程实际环境（psutil 读 PID 13972） | `DSH_GIT_MIRROR_PREFIX='off'` | VERIFIED |
| Web 监听进程 PID 26280 | `'off'` | VERIFIED |
| 其余 DSH 进程 | 13904/19176/22664/26280 = off；23616/25488 未见该变量（辅助进程，不影响插件主进程） | 记录 |
| 插件 in-process 行为（`git_sluice` 本地 `git config --list --show-origin`） | **无任何 `url.*.insteadOf` 条目**；command line 仅 `http.proxy/https.proxy/safe.directory/core.filemode/core.quotepath` | VERIFIED |
| 工具子进程 env | 不含 `DSH_GIT_MIRROR_PREFIX`（DSH 对工具子进程做了环境裁剪，故不能用工具 shell 的 `mirrorPrefix()` 判据） | 说明 |

**判定**：镜像已在实际 DSH 主进程关闭，且插件包装的 git 在进程内不再注入第三方 URL 重写。
**注意**：验证未联网、未访问 gh-proxy.com；`git_sluice` 仅执行本地 `git config` 读取，不是网络命令。

---

## GCM_CONFIG_DIFF — VERIFIED

| 项 | 变更前 | 变更后 |
|---|---|---|
| `credential.https://gh-proxy.com.provider` | `generic` @ `file:C:/Users/86191/.gitconfig` | **已删除**（`git config --global --get` → EXIT=1） |
| global 其余配置 | 10 项 | 10 项，逐项一致（safe.directory / core.longpaths / 4×lfs / user.name / user.email / http.proxy / https.proxy） |
| system `credential.helper` | `manager` | 未变 |
| 代理 | 127.0.0.1:7897 | 未变 |
| Windows Credential Manager | 未操作 | 未操作 |
| gh CLI 认证 | keyring / waynewayne893 | 未登录、未退出、未刷新 |

命令：`git config --global --unset credential.https://gh-proxy.com.provider` → EXIT=0。
说明：仅减少错误认证入口，不构成第三方域名全局阻断；历史暴露仍为 **UNKNOWN**。

---

## RESTART_STATUS — **VERIFIED（已完成）**

由 Human 正常重启；Agent 未强杀进程。

| 项 | 重启前 | 重启后 |
|---|---|---|
| 主进程 PID / 启动 | 13924 / 05:57:27 | **13972 / 06:42:08.263-08:00** |
| 父进程 | explorer.exe(8688) | explorer.exe(8688) |
| Web 监听 | 3168 @ 6032 | **26280 @ 127.0.0.1:13879** |
| 进程数 | 7 | 7 |
| boot.json okAt | 13:58:02.773Z | **14:42:36.661Z** |
| previousCrashes | 0 | **0** |
| bundleCount | 18 | **18** |
| 会话 | 继续同一 session id | 已恢复并追加日志 |

未观察到新增启动错误或崩溃。

---

## RESTART_SIDE_EFFECTS — VERIFIED

1. **无调度补投**：5/5 paused；两个目标会话 turn 计数未变（32/28），未启动新 turn。
2. **仅有通知类记录**：14:30:13/14:30:25 的 `[SCHEDULE CHANGE]` 通知（暂停操作产生，明示不是投递）；14:42:04 一条 inbox 元数据记录，无任务内容。
3. **无新增 Agent / Job**：list_agents 仅 lead；job_list 为空。
4. **Web URL 变化**：6032 → 13879（重启后端口变化，属正常）。
5. **镜像 env 生效**：主进程与监听进程已带 `off`。
6. **GCM 键保持删除**：EXIT=1。
7. **Provider/模型未变**：`provider: deepseek-official`、`model: deepseek-flash`、`reasoningEffort: max`。

---

## WORKSPACE_ISOLATION — **BLOCKED**

| 项 | 状态 |
|---|---|
| 目标目录 `C:\Users\86191\Documents\deepseek-harness\v4-e05b-workspace` | 已创建，0 文件（VERIFIED） |
| DSH Workspace 注册 | 仍为 4 个，未新增（BLOCKED） |
| E05-B 会话 | 未创建（NOT_EXECUTED） |
| workspace-write + approval=ask 生效 | 未应用，无法确认（BLOCKED） |

**阻塞原因**：DSH Web GUI 需要 `dsh web` 打印的 route token 才能访问 `/api`；该 token 属凭据，禁止读取。Agent 无 Workspace/会话创建工具；手工改 `workspace.json` 非原生且运行期可能被覆盖，故未执行。

**Human GUI 步骤**
1. DSH → Workspace/工作区管理 → 新增工作区，指向 `C:\Users\86191\Documents\deepseek-harness\v4-e05b-workspace`。
2. 新建 E05-B 会话，选择 `workspace-write` 权限预设与人工审批（ask）。
3. 读取该会话日志确认 `sandbox/mode=workspace-write` 与 `approval/policy=ask` 实际生效。

未降低隔离要求；未用 danger-full-access 运行 E05-B。

---

## APPROVAL_POLICY_VERIFICATION — **PARTIAL**

- 版本支持：本会话日志存在 `approval/policy => {"policy":"ask"}` 与 `workspace-write` 预设记录。
- E05-B 会话未创建，权限模式未应用到目标会话 → 不能判定通过。
- 判定：PARTIAL；待 Human 创建会话后复核实际生效配置。

---

## OFFICIAL_GITHUB_ROUTE — VERIFIED

| 检查 | 结果 |
|---|---|
| `gh api` ai-workflow main | `e137c9d17b0e1b6c1bf545aaf96758f7bbc8579c`（与基线一致，EXIT=0） |
| `gh api` sandbox main | `bdd1dad076a6da610882965d87b9dd14e9e2cab2`（与基线一致，EXIT=0） |
| 证据分支 | `e05-a-fix02-evidence` @ `f126dfad4141b3c1283f0e49a4a5c0d7a55f26eb`（预检提交） |
| gh 认证 | keyring / waynewayne893，未变更 |
| 插件 Git 网络命令 | 未使用（无网络 `git_sluice`/`git_clone`） |
| 第三方镜像请求 | 未发起 |
| TLS | 未修改；无关闭验证配置 |

---

## ROLLBACK_PLAN

1. 环境变量：`[Environment]::SetEnvironmentVariable('DSH_GIT_MIRROR_PREFIX',$null,'User')` → 重启 DSH。
2. GCM：`git config --global credential.https://gh-proxy.com.provider generic`（原值/原层级）。
3. 调度：仅对 3 个指定任务 `schedule_edit(active=true)`；两个历史任务保持 paused。
4. 工作区目录：空目录可直接删除；若已注册，先在 GUI 移除。
5. 回滚不等于授权镜像访问；不得在回滚后发起镜像请求。

---

## TOKEN_USAGE

- 采样：2026-12-03T06:49:23-08:00，去重后 **55 条** usage 记录。
- 合计：input **137,693**；output **144,501**；cacheRead **10,135,552**；cacheWrite **0**；**total 10,417,746** tokens。
- 会话继续运行会增长；该数值为 DSH 可见口径，不是账单口径。

## COST_STATUS — **UNKNOWN**

未查询计费接口/价目表，不宣称零成本。

---

## REMAINING_RISKS

1. 历史 gh-proxy 凭据暴露状态保持 **UNKNOWN**；关闭镜像不消除历史风险。
2. E05-B Workspace 未注册、workspace-write/ask 未生效 → E05-B 不能启动。
3. 调度全部 paused；恢复时间未定，恢复后是否存在补投未验证。
4. GCM 仅删除一个 provider，不是第三方域名全局阻断；本机代理 127.0.0.1:7897 是否 MITM 未验证。
5. gh token 仍为 repo+workflow 宽权限；未授权轮换。
6. 两个辅助 DSH 进程未见 mirror 变量（不影响插件主进程，但说明进程环境并非全部一致）。
7. 工具子进程 env 被裁剪，后续不要用工具 shell 的 `mirrorPrefix()` 做判据；以主进程 env + 插件 in-process 行为为准。

---

## E05-B_READINESS — **NOT READY**

- 镜像：VERIFIED 关闭（主进程 + 插件 in-process）
- GCM：VERIFIED 删除
- 调度：VERIFIED 全 paused
- 官方 GitHub 只读：VERIFIED（gh api）
- Workspace/权限：**BLOCKED**（未注册、未创建会话、workspace-write/ask 未生效）
- 结论：在 Workspace 与权限模式完成前，不得进入 E05-B 工程任务；只读 gh api 复核可继续。

---

## REQUIRED_HUMAN_APPROVAL

1. 在 GUI 创建/注册 E05-B Workspace，并新建 `workspace-write + ask` 会话（本次未授权读取 GUI route token）。
2. 决定 3 个调度的恢复时间（本次不自动恢复）。
3. 决定是否轮换历史可能暴露的凭据。
4. 如需要，再批准 E05-B 启动。

---

## 证据与提交

| 项 | 值 |
|---|---|
| 分支 | `e05-a-fix02-evidence` |
| 预检提交 | `f126dfad4141b3c1283f0e49a4a5c0d7a55f26eb` |
| 最终报告提交 | 见分支最新提交（本文件） |
| 文件 | `evidence/E05-A-FIX02/PRERESTART-REPORT.md`、`FIX02-CHECKPOINT.md`、`REMEDIATION-REPORT.md` |
| main | 未变：`e137c9d17b0e1b6c1bf545aaf96758f7bbc8579c` |
| 本地检查点 | `C:\Users\86191\Documents\deepseek-harness\e05-a-fix02-evidence\` |

> 本次仅提交证据文件到专属分支；未创建 Issue/PR、未触发 Actions、未改 main。
