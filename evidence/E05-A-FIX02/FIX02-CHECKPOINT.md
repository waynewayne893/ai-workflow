# E05-A-FIX02 Checkpoint（重启前）

- 生成时间：2026-12-03T06:32:00-08:00（2026-12-03T14:32:00Z）
- 会话：session-c5a17ab9-f261-49fb-9477-1f9844f7b9d1
- 工作目录：C:\Users\86191\Documents\deepseek-harness\default-workspace
- 性质：重启前安全快照 + 已执行变更记录 + 回滚/接续步骤。不含任何凭据原文。

## 1. 授权范围（Human 明确批准）

1. 设置 DSH_GIT_MIRROR_PREFIX=off，并在安全检查后重启 DSH。
2. 创建独立 E05-B Workspace，启用 workspace-write 与人工审批。
3. 临时暂停三个 active 调度任务。
4. 删除 GCM 第三方镜像配置。

未列出的操作未授权；本次未创建/轮换/撤销任何凭据，未写 GitHub，未改插件源码。

## 2. 环境快照（实测）

| 项 | 值 |
|---|---|
| DSH 版本 | 0.2.2-rc.5（卸载注册表 + boot.json hostVersion） |
| 主进程 PID / 启动 | 13924 / 2026-12-03T05:57:27.491-08:00 |
| 父进程 | explorer.exe（PPID 8688）→ 从资源管理器/开始菜单启动 |
| 监听进程 | 3168（127.0.0.1:6032） |
| 进程列表 | 3168, 13744, 13924, 14340, 17920, 21068, 21840（采样时刻） |
| DSH_HOME | C:\Users\86191\.dsh |
| Profile | desktop |
| Web URL | http://127.0.0.1:6032 |
| boot.json | okAt=2026-12-03T13:58:02.773Z，previousCrashes=0，bundleCount=18 |
| 当前会话权限记录 | sandbox/mode=danger-full-access（最后记录）；approval/policy=ask |
| 活动 Agent | 仅 lead（无子 Agent） |
| 后台 Job | 0 |
| 未结束轮次 | 当前 FIX02 会话自身在运行；其它会话无活动调度 |

## 3. 已执行变更

### 3.1 调度暂停（FIX02-02）

变更前：3 active + 2 paused。
变更后：全部 5 个 paused（见下表）。未删除、未重建、未改 rrule/目标/Prompt。

| 任务 ID | 标题 | 规则 | 目标会话 | 状态 | updatedAt（暂停时刻） |
|---|---|---|---|---|---|
| schedule-1ad3203f-8442-4f79-a635-fb2557a10d19 | 每日Github AI 项目 | DAILY 16:00 (+08) | session-b86056d3-176f-4156-abaa-bda0c536e2c0 | paused | 2026-12-03T14:30:13.891Z |
| schedule-ff95abe0-6c0b-429e-97b2-483c377f0631 | 每日科研简报 | DAILY 20:00 (+08) | session-0598036a-759b-4e4f-91a7-95df1fa37ce5 | paused | 2026-12-03T14:30:25.452Z |
| schedule-3d8bd593-f3b0-4466-82f0-9877fab56f01 | 每周人生问题 | WEEKLY SU 17:05 (+08) | session-1a42d6bd-4be3-494f-9204-5ac71949af6a | paused | 2026-12-03T14:30:35.447Z |
| schedule-5e4c9f9b-c703-40c6-8dba-3d0cda4e28ab | GitHub-first 四仓库每日只读巡检 | DAILY 09:00 | session-fd92d328-2545-421e-87cf-33cf9e04ca3a | paused（原有） | 2026-11-09T09:24:55.770Z |
| schedule-2dc8c3bd-4e59-45d5-a3f3-e7b644bcbaf2 | P7-2 GitHub Issue #1 自动接单只读轮询 | MINUTELY/30 | session-3cc57136-e5d2-470a-9073-2d58894e85c6 | paused（原有） | 2026-11-09T09:22:53.930Z |

核验：FIX02 期间重新执行 `schedule_list`，5/5 均为 paused。

### 3.2 镜像环境变量（FIX02-03）

| 作用域 | 变更前 | 变更后 |
|---|---|---|
| User | 未设置 | `off` |
| Process（运行中的 DSH） | 未设置 | 未设置（重启后生效） |
| Machine | 未设置 | 未设置 |

命令：`[Environment]::SetEnvironmentVariable('DSH_GIT_MIRROR_PREFIX','off','User')`
生效条件：重启 DSH，使新主进程继承用户级环境变量。

### 3.3 GCM 镜像 provider（FIX02-04）

| 项 | 值 |
|---|---|
| 原始值 | `credential.https://gh-proxy.com.provider = generic` |
| 来源 | `file:C:/Users/86191/.gitconfig`（global 层级） |
| 删除命令 | `git config --global --unset credential.https://gh-proxy.com.provider` → EXIT=0 |
| 删除后核验 | `git config --global --get ...` → EXIT=1（不存在） |
| 其余 global 配置 | 10 项保持不变（safe.directory / core.longpaths / 4×lfs / user.name / user.email / http.proxy / https.proxy） |
| system 配置 | `credential.helper=manager` 保持不变 |
| Windows Credential Manager | 未执行任何删除；未改动 |
| gh 认证 | 未发起登录/退出/刷新 |

注：本操作只减少错误认证入口；历史凭据暴露状态仍为 UNKNOWN，不因本操作消除。

## 4. 回滚步骤（仅在 Human 批准后执行）

1. 环境变量（恢复为“原本不存在”）：
   `[Environment]::SetEnvironmentVariable('DSH_GIT_MIRROR_PREFIX',$null,'User')`
   然后重启 DSH。
2. GCM 配置（恢复原值/原层级）：
   `git config --global credential.https://gh-proxy.com.provider generic`
3. 调度（恢复为 active，仅三个指定任务；两个历史任务保持 paused）：
   `schedule_edit(active=true)` × 3（schedule-1ad3203f..., schedule-ff95abe0..., schedule-3d8bd593...）
4. 回滚配置不等于授权访问第三方镜像；不得在回滚后执行镜像网络请求。

## 5. 重启后核验清单（FIX02-05 / §7）

1. 记录新主进程 PID、启动时间、父进程。
2. 子进程环境 `DSH_GIT_MIRROR_PREFIX` 是否为 `off`（Process 作用域）。
3. 实际 DSH 环境调用插件 `mirrorPrefix()`，返回 `""`。
4. 本地调用 `mirrorGitConfigEnv` 检查：不出现 `GIT_CONFIG_KEY_0=url.<mirror>...insteadOf`。
5. `schedule_list` 5/5 paused，无补投。
6. 无新增 Agent / Job / 调度补投。
7. DSH 正常加载（boot.json okAt 更新，无崩溃）。
8. `git config --global --get credential.https://gh-proxy.com.provider` 仍 EXIT=1。

镜像验证仅本地模块 + 环境检查，不联网、不访问 gh-proxy.com。

## 6. 接续说明

- Human 退出 DSH（托盘/菜单正常退出），再从开始菜单启动。
- 重新打开本会话（session-c5a17ab9-f261-49fb-9477-1f9844f7b9d1），发送“继续 FIX02 重启后核验”。
- 本文件即检查点；不要重复执行已完成的三项变更（调度暂停/环境变量/GCM 删除）。
- 若重启后 `DSH_GIT_MIRROR_PREFIX` 仍为空，说明用户级变量未注入，需检查启动方式（是否由旧进程/服务启动）。

## 7. 证据位置

- 本检查点：C:\Users\86191\Documents\deepseek-harness\e05-a-fix02-evidence\FIX02-CHECKPOINT.md
- 会话日志：C:\Users\86191\.dsh\sessions\--C-Users-86191-Documents-deepseek-harness-default-workspace--\session-c5a17ab9-f261-49fb-9477-1f9844f7b9d1\session.v4.jsonl.zstd
- 调度存储：C:\Users\86191\.dsh\storages\schedule.json
- 工作区注册：C:\Users\86191\.dsh\storages\workspace.json
