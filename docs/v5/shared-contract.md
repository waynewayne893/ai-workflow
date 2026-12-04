# WF5 Shared Contract v0.3.0-draft

当前为设计草案。`WF5-B1-SYNC-001` 与 `WF5-JOINT-G0-002` 是历史输入，本版纳入 `WF5-JOINT-G0-003` 的设计反审查及 `WF5-JOINT-G0-004` 的合并裁决。FIX02 按 `WF5-JOINT-G0-009` 修正跨 Stage 排他并统一候选不变量。线协议、序列化、状态存储与厂商 RPC 映射待联合审查，接口未冻结。 [FIX01 修订依据](https://github.com/waynewayne893/ai-workflow/pull/4#issuecomment-7416392759) · [FIX02 联合修订裁决](https://github.com/waynewayne893/ai-workflow/pull/4#issuecomment-7417298661)

## 任务与执行身份

| 对象 | 候选规则 |
| --- | --- |
| Global Ownership Key | `(project_id, logical_task_id)`。Core 用此键认领和释放全局所有权。`project_id` 由 Project Harness 登记，`logical_task_id` 使用 Core 登记的项目内规范 ID。 |
| Stage Key | `(project_id, logical_task_id, stage)`。使用项目登记的规范阶段，关联阶段记录及依赖。FIX01 的 `logical_task_key` 三元组对应此阶段身份。 |
| Issue Reference | `issue_refs` 可记录多个 `owner/repo#number`。它们是 GitHub 工程入口及 DB-02 `task_id` 的兼容关联，独立于全局认领和阶段身份。重复登记由 Core 确认并映射到同一规范 ID。文本相似度可提示人工核对，映射冲突或无法确认身份时暂停认领。 |
| Attempt Key | `(stage_key, attempt)`，每个 Stage 从 1 起并严格递增。固定授权、验收版本、输入 SHA、候选 SHA（如有）、执行节点及参数。绑定冲突时阻断并保留原记录。 |
| Dispatch ID | `dispatch_id` 标识一次启动意图，先写入 Dispatch Intent，再提交初次启动请求。与 Attempt Key 分开，绑定规范化启动内容并用于对账。相同 ID 对应不同内容时进入 `BLOCKED`，保存冲突证据。 |
| Runtime / Session / Execution Instance | `runtime_id` 标识实际宿主，`session_id` 标识模型会话，`execution_instance_id` 标识受控的具体执行实例。关闭 Runtime、会话终态与实例终止分别记录。 |
| 关联身份 | `provider_id`、带版本的 `adapter_id`、`workspace_id`、原生 `run_id` 与 `dispatch_id`。厂商字段缺失时填空并记来源、原因和影响。 |

**Single Active Owner。** Core 按 Global Ownership Key 在任一时点只授予一个活动所有者。同一逻辑任务的所有 Stage、Issue、Attempt、执行节点和轨道共用该排他占用。`HELD` 和 `RELEASE_PENDING` 均保留占用。旧启动、实例或下游状态未知时，保留原占用，其他 Stage 零启动。切换 Stage 须由 Core 按对账和停止证据受控释放，再校验目标 Stage 的依赖、当前授权和数据资格，取得新认领后方可持久化新 Intent。

**本地执行权投影。** Core 是全局认领及释放的权威来源。Bridge 消费 Core 的当前授予，校验 Global Ownership Key、Stage Key、Attempt Key、获准节点及所有权版本的绑定。授予缺失、陈旧、与请求不符、存在冲突或当前有效性无法核验时阻断启动并保留证据。Bridge 记录本地执行和停止事实，提交给 Core 裁定。其本地状态变更无权授予或释放全局所有权。

- **跨 Issue 反例。** `owner/repo#101` 拟交给 Codex，`owner/repo#102` 拟交给 Grok Build。两者均映射到 `(PROJECT-001, TASK-001, implementation)` 时，第二条请求只可关联同一记录。首条请求持有所有权时，第二条请求无法认领或启动。
- **跨 Stage 反例。** `(PROJECT-001, TASK-001, implementation)` 为 `HELD` 或 `RELEASE_PENDING` 时，`(PROJECT-001, TASK-001, recovery)` 共用所有权键 `(PROJECT-001, TASK-001)`，不能认领或启动。仅在 Core 受控释放、重新校验并授予后，后续 Stage 才可启动。独立复核使用独立关联任务、固定候选与独立实例。

## Execution Journal

先核验授权、依赖、固定输入、资源及数据资格，再取得唯一认领并持久化 Dispatch Intent。Intent 保存 Global Ownership Key、Attempt Key、`dispatch_id`、所有者和所有权版本、目标节点、输入及请求指纹、授权与验收引用、状态和时间。持久化失败或耐久写入无法确认时零启动。启动后追加事件、对账结果、停止证据和释放决定。未知启动保留原 Intent 和占用，即使客户端重启或厂商记录过期也须沿原记录对账。

重复事件按绑定身份与事件标识归并。旧 Attempt、旧所有权版本或旧实例的迟到事件仅追加到其历史，禁止覆盖当前有效状态。同一实例的旧事件也不得回退已核验终态。冲突证据保留并阻断推进，直到对账。事件去重 TTL、厂商 TTL、租约到期、会话失联和客户端重启均不得释放所有权。

Journal 提供持久化和审计。按 Global Ownership Key 的全局唯一认领需要经验证的原子条件更新和旧写入者隔离，Journal 自身不具备原子锁语义。认领、Intent 与恢复之间的事务边界由 G0-003 研究。

## 启动对账、停止与接管

1. 启动返回绑定的运行身份后，持久化实际实例与原生 `run_id`（如有）。启动响应丢失时冻结后续启动操作，先以原 `dispatch_id` 和持久化输入调用 `reconcile(dispatch_id)`。匹配运行则补记原运行并跟踪。可靠的 `NOT_STARTED_CONFIRMED` 须覆盖实际提交与执行渠道。普通查无结果、查询不支持或证据不完整均为 `UNKNOWN`。身份或内容冲突时阻断并保留占用。
2. 相同 Dispatch ID 不提供重放授权。受控补投必须同时满足两项条件。第一，可靠对账确认从未启动，或厂商原生幂等启动已按目标版本、入口、作用域、载荷及有效窗口验证，能覆盖此次响应丢失并防止重复启动。第二，原授权仍有效并明确覆盖补投。补投前复核所有权、原 ID、原入口、原载荷、准入与记录，保存对账结论、依据及补投决定。其余情况为 `BLOCKED`，保留原占用。新 ID、新 Attempt 或改走其他启动入口均无法解除阻断。原生幂等补投仅限同一启动意图，无法授权接管。
3. `CANCEL_REQUESTED` 记录已发停止请求，Cancel Accepted 仅记录请求获接受。用 `verify_stop(execution_instance_id)` 核验绑定实例及其进程树、后台 Job、子 Agent、远端运行和其他可能写入的活动。DSH Shutdown RPC 成功、会话无输出、适配器显示 idle 或主进程退出都不能单独证明停止。证据应可追溯并记录覆盖范围、观测时间及局限。
4. 对曾启动的 Attempt，只有执行终态及 `STOP_CONFIRMED` 均有证据，且完成对账、权限核对和控制层释放决定，旧所有权才可进入 `RELEASED`。可靠的 `NOT_STARTED_CONFIRMED` 可作为单独的释放路径，仍须完成对账和释放决定。旧实例或其下游状态为 `UNKNOWN` 或 `STOP_UNKNOWN` 时保持占用并禁止接管。接管另需独立核验工程检查点、当前授权和新所有权。

## Execution、Stop Observation 与 Ownership

| 维度 | 候选状态与含义 |
| --- | --- |
| Execution | `NOT_STARTED`、`RUNNING`、`SUCCEEDED`、`FAILED`、`CANCELLED`、`UNKNOWN`，描述执行事实或证据缺口。 |
| Stop Observation | `NOT_REQUESTED`、`CANCEL_REQUESTED`、`STOP_CONFIRMED`、`STOP_UNKNOWN`，描述停止请求和停止证据。 |
| Ownership | `UNCLAIMED`、`HELD`、`RELEASE_PENDING`、`RELEASED`，由 Core 控制层管理全局认领和释放。 |

三个维度各凭证据推进。`SUCCEEDED` 或 `FAILED` 遇到 `STOP_UNKNOWN` 时保持占用。`CANCELLED` 与 `STOP_CONFIRMED` 并存时，若 Ownership 仍为 `HELD` 或 `RELEASE_PENDING`，依然禁止接管。`BLOCKED` 描述调度门禁或 DB-02 工程进度，阻断时保留底层执行事实。

回执保留 [DB-02](../../AGENTS.md#db-02--证据与验收) 的 `status.execution`、`status.review`、`status.acceptance` 及原有小写枚举。排队仍可记为 `queued`，被阻断的操作可依证据记为 `blocked`。候选运行事实、停止证据与所有权作为附加信息，历史回执缺少这些维度时标记无证据，禁止由 DB-02 状态推导停止或释放。原独立复核与人工验收分别推进。

## Adapter 逻辑接口

| 操作 | 候选语义 |
| --- | --- |
| `capabilities()` | 返回能力、证据、可用性、准入和版本。 |
| `health()` | 返回 Runtime、连接和节点健康及观测来源。 |
| `quota()` | 依可靠账本、厂商信息或其他授权来源返回 Resource Status。 |
| `start(task)` | 核对任务级唯一占用、绑定的当前授予与已持久化的 Dispatch Intent，按启动与补投规则发起执行。 |
| `status(run_id)` | 查询原生运行状态，映射并保留原始证据引用。 |
| `cancel(run_id)` | 请求停止，分别报告请求结果和停止证据。 |
| `checkpoint(run_id)` | 获取运行或工程检查点及验证信息。 |
| `resume(task, checkpoint)` | 在授权和所有权边界内接续。新 Attempt 经过完整接管门禁，未知停止禁止换实例。 |
| `receipt(run_id)` | 读取绑定输入、结果、失败及证据的结构化回执。 |
| `reconcile(dispatch_id)` | 对账启动结果，支持尚未获得 `run_id` 的情况。 |
| `verify_stop(execution_instance_id)` | 核验具体实例及下游终态，记录证据覆盖范围。 |

Adapter 可以报告 `UNSUPPORTED` 或 `UNKNOWN`。有原生方法不代表当前可用或已获准。调用方不得把 RPC 成功、静态文档或自报终态替代准入证据。

## Capability Manifest 与 Resource Status

| 维度 | 候选值 |
| --- | --- |
| Support | NATIVE、CONFIG、PLUGIN、CUSTOM、UNSUPPORTED 或 UNKNOWN |
| Evidence | DOCUMENTED、STATIC_VERIFIED、RUNTIME_VERIFIED 或 UNVERIFIED |
| Availability | AVAILABLE、UNAVAILABLE 或 UNKNOWN |
| Admission | ALLOWED、RESTRICTED、BLOCKED 或 PENDING |

每条能力记录具体版本、环境、限制与证据引用。当前 DSH 情况继承 Bridge 的提交，尚无本轮独立运行验证。

| DSH 能力 | Support | Evidence | Availability | Admission |
| --- | --- | --- | --- | --- |
| 独立 Session Cancel | UNSUPPORTED（固定审查版本） | STATIC_VERIFIED | UNAVAILABLE | BLOCKED |
| Runtime Shutdown · 受控 SDK 验证候选 | NATIVE | STATIC_VERIFIED | UNKNOWN | PENDING |
| Runtime Shutdown · 当前桌面宿主的 Bridge 实际执行与接管 | NATIVE | STATIC_VERIFIED | UNKNOWN | BLOCKED |
| 进程树及下游终止 | UNKNOWN | UNVERIFIED | UNKNOWN | PENDING |
| 多任务并发 | UNKNOWN | UNVERIFIED | UNKNOWN | BLOCKED |
| 配额可见性 | UNKNOWN | UNVERIFIED | UNKNOWN | PENDING |
| 工程写入 | UNKNOWN（历史仅限受控测试） | UNVERIFIED（工程安全准入） | UNKNOWN | BLOCKED |

Runtime Shutdown 的 `PENDING` 仅表示隔离环境下的 SDK 关停验证候选，须另获 Human 授权。B1 的 `BLOCKED` 适用于当前桌面宿主的 Bridge 实际执行与接管。两种状态均不放行，Shutdown 响应仍须与实例及下游停止证据分别核验。

DSH 首版单 Runtime 最多一个活动任务，本地节点并发上限为 1。Resource Status 至少标明测量范围、单位、来源和观测时间。来源缺失、过期或不可靠时返回 UNKNOWN，具体量保持空值。任何依赖额度或费用上限的授权在该未知状态下不能放行。

## 检查点与工程回执

- **Runtime Checkpoint** 记录原生会话、运行状态及同宿主恢复信息。可恢复性按厂商与版本验证，跨厂商可移植性无默认保证。
- **Engineering Checkpoint** 绑定 Global Ownership Key、来源 Stage Key 与 Attempt Key、固定 Input SHA、候选 Commit 或 Patch、已完成步骤、测试证据和剩余验收条件。记录不可变制品引用、可核验的提交或内容哈希，以及接收方身份、访问范围、校验时间与结果。接收方用获准的运行身份实际读回，校验版本、SHA 或摘要并记录证据。缺少可访问性证据、访问失败、内容不一致或超出数据权限时拒绝接续。
- **新 Attempt** 必须重新校验批准来源、目标节点和角色、任务及阶段、固定输入、权限与费用范围、时效和撤销状态，并校验目标工作区、模型服务及数据处理路径仍符合任务授权。既有记录可供审计。授权过期、撤销、资格不足或无法核验时进入 `BLOCKED`。检查点、释放决定和新认领各自具备证据后才可写入新 Intent。
- 回执记录 Global Ownership Key、Stage Key、Issue 关联、Attempt Key、`dispatch_id` 与实际执行身份，分别绑定输入、授权、候选、证据及状态。失败与未知保留最后可核验事实、证据及接管人。无可回查原生标识时留空并说明原因。

## Task Data Policy

| 等级 | 范围与规则 |
| --- | --- |
| PUBLIC | 公开文档和开源代码，按任务授权与许可处理。 |
| INTERNAL | 私有工程资产，只能由明确获准的节点和模型服务处理。 |
| RESTRICTED | 未公开论文、敏感业务等，要求明确模型服务与处理范围批准。 |
| SECRET | PAT、API Key、密码等，不得进入模型上下文、回执或提交。 |

```yaml
data_policy:
  classification: INTERNAL
  allowed_providers: []
  remote_processing_allowed: false
  external_transfer_allowed: false
  approval_ref: null
```

默认示例拒绝未列明的处理路径。数据范围、工作区读取权限、模型服务处理与对外传输分别校验。GitHub 访问权无法授予模型服务处理权。角色、阶段或节点变化时重新验证。遇到分类、授权、服务处理边界未知时停止相关读取或传输，保留有授权的独立工作。

## 协议不变量登记

Core 维护以下唯一候选编号，Bridge 复核本地投影和失败路径。编号登记用于联合复审。B2 用例为待授权的 Mock 证据计划，真实宿主、全局原子性及线协议分别验证。 [B2 用例](roadmap.md#bridge-b2-mock-验收计划)

| 候选编号 | 不变量 | 候选验证入口 |
| --- | --- | --- |
| WF5-INV-001 | 规范任务身份独立于 Issue。身份冲突阻断认领。阶段与 Attempt 各有固定身份和绑定。 | B2-T01、T13 |
| WF5-INV-002 | 同一 Global Ownership Key 最多一个活动所有者，覆盖所有 Stage、Issue、Attempt、节点及轨道。持有或待释放期间，共用该键的其他入口零启动。 | B2-T01、T05、T13 |
| WF5-INV-003 | 验证当前认领并确认 Intent 耐久写入后才启动。写入失败或不可确认时零启动。 | B2-T02、T15 |
| WF5-INV-004 | 启动 UNKNOWN 保留原 Intent 和占用，按原 Dispatch ID 对账。查无结果或证据不足保持 UNKNOWN。 | B2-T03、T15 |
| WF5-INV-005 | 去重或厂商 TTL、租约到期、失联及重启均不得释放占用。 | B2-T05、T15 |
| WF5-INV-006 | 同 Dispatch ID 不自动授予补投资格，异载荷阻断。补投需要有效且明确的授权，并具备可靠未启动证据或已验证原生幂等依据，沿用原绑定。 | B2-T03、T04、T16 |
| WF5-INV-007 | Execution、Stop Observation 与 Ownership 独立推进。调度阻断保留底层执行事实。 | B2-T06、T07、T12 |
| WF5-INV-008 | 取消受理不产生 STOP_CONFIRMED。停止核验覆盖绑定实例及其下游活动。 | B2-T06、T07 |
| WF5-INV-009 | 旧实例或下游未知时禁止接管。Core 按执行终态及停止证据，或可靠未启动证据，经对账受控释放。 | B2-T07、T12、T13 |
| WF5-INV-010 | 工程检查点具备完整性证据，获准接收方实际读回复算。Runtime 检查点的跨厂商恢复须另证。 | B2-T08、T09、T12 |
| WF5-INV-011 | 新 Attempt 复核授权来源、范围、时效、撤销、目标及数据资格。停止已失去授权依据的操作。 | B2-T10、T12 |
| WF5-INV-012 | Capability 保留 Support、Evidence、Availability、Admission 四维，支持与证据不能自动授予准入。 | B2-T17 |
| WF5-INV-013 | 缺可靠来源的资源与费用保持 UNKNOWN。依赖已知额度或费用的启动须阻断。 | B2-T18 |
| WF5-INV-014 | 数据分层，工作区读取、模型服务处理与对外传输分别校验授权。SECRET 不进入模型上下文、回执或提交。 | B2-T10、T12 |
| WF5-INV-015 | 重复事件按身份归并，旧 Attempt、所有权版本和实例的迟到事件仅入历史，不能覆盖有效状态或回退已核验终态。 | B2-T04、T11、T14 |
| WF5-INV-016 | Core 裁定全局认领和释放。Bridge 按任务、Stage、Attempt、节点及所有权版本验证和投影，缺失、陈旧或冲突时阻断启动。 | B2-T13、T14 |
| WF5-INV-017 | 以全局所有权键实施的原子条件更新、事务边界和旧写入者隔离须独立验证。Journal、Issue、评论或并发组本身不提供原子性证明。 | G0-003 |
| WF5-INV-018 | DB-02 执行、独立复核与 Human 验收分开记录。历史状态不推导停止或释放。 | B2-T19、独立复审 |

可核实的历史编号映射如下。Bridge 在 `WF5-JOINT-G0-003` 中的六项依次对应 003、004、005、008、010、011。Core 的 `WF5-JOINT-G0-004` 十四项与 Bridge 在 `WF5-JOINT-G0-005` 接受的 01–14 对应本表 001–014。`WF5-JOINT-G0-006` 确认投影边界及统一登记。`WF5-JOINT-G0-008` 完整版及 Core 的 `WF5-JOINT-G0-009` 裁决确定跨 Stage 排他修订与 015–018 的独立登记。Core 早期十二项的原编号仍待核对。 [联合设计与裁决](decisions.md#联合设计记录)

接口冻结、选型与运行准入须按[双轨协作](tracks.md)和[阶段路线](roadmap.md)验收。
