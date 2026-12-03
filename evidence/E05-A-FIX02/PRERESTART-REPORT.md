# E05-A-FIX02 整改报告（重启前阶段 / PRE-RESTART）

- 生成时间：2026-12-03T06:36:00-08:00（2026-12-03T14:36:00Z）
- 会话：session-c5a17ab9-f261-49fb-9477-1f9844f7b9d1
- 阶段：重启前；镜像关闭的最终验证与 E05-B 工作区启用需在 DSH 重启后完成
- 凭据：本文件不含任何 Token / Key / 私钥原文

## AUTHORIZATION_SCOPE

**Human 明确批准的 4 项操作**
1. 设置 DSH_GIT_MIRROR_PREFIX=off，并在安全检查后重启 DSH。
2. 创建独立 E05-B Workspace，启用 workspace-write 与人工审批。
3. 临时暂停三个 active 调度任务。
4. 删除 GCM 第三方镜像配置。

**附加交付授权**：Human 在任务中附加“将证据写入 waynewayne893/ai-workflow 的专属分支，后续用 GitHub 验收”。本报告据此提交到独立分支 `e05-a-fix02-evidence`，不触碰 main，不创建 Issue/PR，不触发 Actions。该附加授权优先于通用“禁止创建分支/Commit”条款，且仅限证据交付。

**未授权且未执行**：创建/轮换/撤销凭据；新增模型 API；修改插件源码；写 GitHub main；安装/升级组件；暂停之外的调度变更；访问第三方镜像。

## BEFORE_SNAPSHOT（VERIFIED）

| 项 | 值 |
|---|---|
| DSH 版本 | 0.2.2-rc.5 |
| 主进程 | PID 13924，start=2026-12-03T05:57:27.491-08:00，parent=explorer.exe(8688) |
| 监听进程 | PID 3168，127.0.0.1:6032 |
| 进程集合 | 3168/13744/13924/14340/17920/21068/21840（06:29 采样） |
| 会话 ID | session-c5a17ab9-f261-49fb-9477-1f9844f7b9d1 |
| CWD | C:\Users\86191\Documents\deepseek-harness\default-workspace |
| Profile | desktop；DSH_HOME=C:\Users\86191\.dsh |
| boot.json | okAt=2026-12-03T13:58:02.773Z；previousCrashes=0；bundleCount=18 |
| 当前会话权限 | sandbox/mode=danger-full-access（最后记录）；approval/policy=ask |
| 活动 Agent | 仅 lead；无子 Agent |
| 后台 Job | 0 |
| Workspace 注册 | 4 个；default-workspace 为 current |
| DSH_GIT_MIRROR_PREFIX | Process/User/Machine 均未设置（变更前） |
| GCM 镜像项 | credential.https://gh-proxy.com.provider=generic @ file:C:/Users/86191/.gitconfig |

## SCHEDULER_ISOLATION（VERIFIED）

按完整 ID + 标题 + rrule + 目标会话确认身份后，使用 DSH 原生 `schedule_edit` 设置 `active=false`。

| 任务 ID | 标题 | 状态（变更后） | paused updatedAt |
|---|---|---|---|
| schedule-1ad3203f-8442-4f79-a635-fb2557a10d19 | 每日Github AI 项目 | paused | 2026-12-03T14:30:13.891Z |
| schedule-ff95abe0-6c0b-429e-97b2-483c377f0631 | 每日科研简报 | paused | 2026-12-03T14:30:25.452Z |
| schedule-3d8bd593-f3b0-4466-82f0-9877fab56f01 | 每周人生问题 | paused | 2026-12-03T14:30:35.447Z |
| schedule-5e4c9f9b-c703-40c6-8dba-3d0cda4e28ab | GitHub-first 四仓库巡检 | paused（原有，保持） | 2026-11-09T09:24:55.770Z |
| schedule-2dc8c3bd-4e59-45d5-a3f3-e7b644bcbaf2 | P7-2 自动接单轮询 | paused（原有，保持） | 2026-11-09T09:22:53.930Z |

- 复核 `schedule_list`：5/5 paused，ACTIVE=0。
- 未删除、未重建、未修改 rrule/目标/Prompt。
- 暂停后未观察到补投；lastDelivery 仍为 2026-12-03T13:57:36/37Z（启动补投），无新投递。
- 恢复由 Human 在后续阶段决定；本次未自动恢复。

## MIRROR_DISABLED_VERIFICATION（PARTIAL）

| 检查 | 结果 | 状态 |
|---|---|---|
| User 作用域环境变量 | `HKCU:\Environment\DSH_GIT_MIRROR_PREFIX=off` | VERIFIED |
| 运行中 DSH Process 作用域 | 空（重启后才继承） | 预期 |
| 运行中插件 mirrorPrefix() | `"https://gh-proxy.com/"`（本地模块调用，未联网） | 尚未关闭 |
| 运行中 mirrorGitConfigEnv | 仍生成 `GIT_CONFIG_KEY_0=url.https://gh-proxy.com/https://github.com/.insteadOf` | 尚未关闭 |
| 重启后验证 | 未执行 | NOT_EXECUTED |

**判定：PARTIAL。** 环境变量已持久化到用户级，但当前 DSH 主进程未继承；不得宣称镜像已关闭。重启后必须复测 `mirrorPrefix()==""` 且 `mirrorGitConfigEnv` 不再注入 URL 重写，方可改判 VERIFIED。

## GCM_CONFIG_DIFF（VERIFIED）

| 项 | 变更前 | 变更后 |
|---|---|---|
| `credential.https://gh-proxy.com.provider` | `generic` @ file:C:/Users/86191/.gitconfig | 已删除（`git config --global --get` EXIT=1） |
| 其余 global 配置 | 10 项 | 10 项，逐项一致（safe.directory / core.longpaths / 4×lfs / user.name / user.email / http.proxy / https.proxy） |
| system `credential.helper` | manager | manager（未变） |
| http/https proxy | 127.0.0.1:7897 | 未变 |
| Windows Credential Manager | 未操作 | 未操作（无 cmdkey 写入/删除） |
| gh CLI 认证 | keyring, waynewayne893, scopes gist/read:org/repo/workflow | 未登录/未退出/未刷新，状态读取一致 |

删除命令：`git config --global --unset credential.https://gh-proxy.com.provider` → EXIT=0。
说明：该删除只减少 GCM 的错误认证入口；不代表 GCM 已禁止向第三方域名发送凭据，历史暴露状态仍为 UNKNOWN。

## RESTART_STATUS（RESTART_REQUIRED）

**未重启 DSH。** 原因：Agent 运行在 DSH 进程内，强杀会中断当前会话与证据写入；按任务要求输出人工重启步骤。

### 人工重启步骤（必须由 Human 执行）

1. 等待本回合结束（本报告已写入）。
2. 从 DSH 托盘/应用菜单正常退出（不要直接杀进程）。
3. 确认进程退出：`Get-Process 'DeepSeek Harness' -ErrorAction SilentlyContinue` 无输出。
4. 从开始菜单/桌面快捷方式重新启动 DSH（由 explorer.exe 启动可继承用户级环境变量）。
5. 打开会话 `session-c5a17ab9-f261-49fb-9477-1f9844f7b9d1`。
6. 发送“继续 FIX02 重启后核验”。

### 重启后必须完成的核验

1. 新主进程 PID / 启动时间 / 父进程。
2. 工具子进程 `DSH_GIT_MIRROR_PREFIX` Process 作用域 = off。
3. 本地调用插件 `mirrorPrefix()` 返回 `""`。
4. 本地调用 `mirrorGitConfigEnv()` 不产生 `GIT_CONFIG_COUNT/KEY_0`（或 KEY_0 为空）。
5. 五个调度仍 paused；无补投。
6. 无新增 Agent/Job。
7. boot.json 更新且无崩溃。
8. GCM 键仍不存在。

若第 2/3/4 项任一不满足，镜像状态保持 PARTIAL，并输出 `RESTART_REQUIRED` 或排查启动方式。

## RESTART_SIDE_EFFECTS（NOT_EXECUTED）

未发生重启，故无副作用。计划重启后检查：
- 启动补投：调度均已 paused，预期无投递；若出现，记录并停止。
- 插件加载：bundleCount 应仍为 18，boot.json previousCrashes 不增加。
- 会话恢复：当前会话日志继续追加；若无法恢复，使用本地 checkpoint。
- 环境变量：仅新增 user 级 DSH_GIT_MIRROR_PREFIX=off，不影响其他应用。

## WORKSPACE_ISOLATION（BLOCKED）

| 项 | 状态 | 证据 |
|---|---|---|
| 目标目录 | 已创建空目录 `C:\Users\86191\Documents\deepseek-harness\v4-e05b-workspace`（0 files） | VERIFIED |
| DSH Workspace 注册 | 仍为 4 个，未新增 | BLOCKED |
| E05-B 会话 | 未创建 | NOT_EXECUTED |
| workspace-write + approval=ask | 本版本存在该能力（本会话历史记录出现 workspace-write 预设与 approval/policy=ask），但未应用到 E05-B 会话 | BLOCKED（未确认生效） |

**阻塞原因**：DSH Web GUI 需要 `dsh web` 打印的 route token 才能访问 `/api`；该 token 属凭据，禁止读取。Agent 侧没有可用的 Workspace 创建/会话创建工具。为避免手工改 `workspace.json`（非原生、运行期可能被覆盖），未执行注册。

**人类 GUI 步骤（重启后）**
1. 打开 DSH，进入 Workspace/工作区管理，新增工作区并指向上述目录。
2. 新建 E05-B 会话，选择 `workspace-write` 权限预设与人工审批（ask）。
3. 读取会话日志确认 `sandbox/mode=workspace-write` 与 `approval/policy=ask` 实际生效。

未降低隔离要求，未使用 danger-full-access 运行 E05-B。

## APPROVAL_POLICY_VERIFICATION（PARTIAL）

- 本会话日志存在 `approval/policy => {"policy":"ask"}` 记录，说明版本支持人工审批策略。
- E05-B 会话未创建，`workspace-write` + `ask` 未在该会话生效 → 不能判定通过。
- 判定：**PARTIAL**；E05-B 实际权限模式待人类创建会话后复核。

## OFFICIAL_GITHUB_ROUTE（VERIFIED）

| 检查 | 结果 |
|---|---|
| `gh api` ai-workflow main | e137c9d17b0e1b6c1bf545aaf96758f7bbc8579c（与基线一致） |
| `gh api` sandbox main | bdd1dad076a6da610882965d87b9dd14e9e2cab2（与基线一致） |
| gh 认证 | keyring，waynewayne893，未变更 |
| 插件 Git 网络命令 | 未使用（无 git_sluice/git_clone） |
| 第三方镜像请求 | 未发起 |
| TLS 配置 | 未修改；无 sslVerify=false / GIT_SSL_NO_VERIFY / NODE_TLS_REJECT_UNAUTHORIZED |

## ROLLBACK_PLAN

1. 环境变量：`[Environment]::SetEnvironmentVariable('DSH_GIT_MIRROR_PREFIX',$null,'User')`，重启 DSH。
2. GCM：`git config --global credential.https://gh-proxy.com.provider generic`（原值/原层级）。
3. 调度：`schedule_edit(active=true)` 仅恢复 3 个指定任务；两个历史任务保持 paused。
4. 工作区目录：空目录可直接删除（若已注册，先在 GUI 移除）。
5. 回滚不等于授权镜像访问；不得在回滚后发起镜像请求。

## TOKEN_USAGE

- 采样：2026-12-03T06:34:48-08:00，会话日志 `usage` 记录去重后 **44 条**。
- 合计：input **123,277**；output **112,887**；cacheRead **7,139,328**；cacheWrite **0**；total **7,375,492** tokens。
- 说明：为可见口径，非账单口径；会话继续运行会增长。

## COST_STATUS

**UNKNOWN。** 未查询计费接口/价目表，不宣称零成本。

## REMAINING_RISKS

1. 运行中 DSH 仍启用镜像；重启前不得使用插件 Git 网络命令。
2. 历史凭据暴露状态保持 UNKNOWN；本次关闭动作不消除历史风险。
3. Workspace 注册与权限模式未生效，E05-B 不能启动。
4. 调度恢复需 Human 决定；恢复后是否存在补投未验证。
5. GCM 仅删除一个镜像 provider，不构成全局第三方域名阻断。
6. gh token 仍为 repo+workflow 宽权限；未授权轮换。
7. 本机代理 127.0.0.1:7897 是否 MITM 未验证。
8. 用户级环境变量只在 DSH 由 explorer 启动时继承；若从旧 shell/服务启动则不生效。

## E05-B_READINESS

**NOT READY。** 阻塞项：
- 镜像关闭未完成重启后验证（PARTIAL）；
- E05-B Workspace 未注册、权限模式未生效（BLOCKED）；
- 调度恢复策略未决定（当前全 paused）。
允许在重启后继续做只读 gh api 复核；不得进入 E05-B 工程任务。

## REQUIRED_HUMAN_APPROVAL

1. 执行重启（按 RESTART_STATUS 步骤），完成后通知继续。
2. 在 GUI 创建并注册 E05-B Workspace + 新建 workspace-write/ask 会话。
3. 决定 3 个调度的恢复时间（本次不自动恢复）。
4. 决定是否轮换历史可能暴露的凭据。
5. 最终证据（重启后核验）追加提交到 `e05-a-fix02-evidence` 分支。

## 证据路径

- 本地检查点：C:\Users\86191\Documents\deepseek-harness\e05-a-fix02-evidence\FIX02-CHECKPOINT.md
- 本地预检报告：C:\Users\86191\Documents\deepseek-harness\e05-a-fix02-evidence\PRERESTART-REPORT.md
- 会话日志：C:\Users\86191\.dsh\sessions\--C-Users-86191-Documents-deepseek-harness-default-workspace--\session-c5a17ab9-f261-49fb-9477-1f9844f7b9d1\session.v4.jsonl.zstd
- 调度存储：C:\Users\86191\.dsh\storages\schedule.json
- 工作区注册：C:\Users\86191\.dsh\storages\workspace.json
- GitHub 分支：e05-a-fix02-evidence（本文件所在分支）
