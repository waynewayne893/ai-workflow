# WF5 Shared Contract v0.2.0-draft

状态：设计草案，未冻结。依据 `WF5-B1-SYNC-001` 和 `WF5-JOINT-G0-002`。以下是 Core 与 Bridge 的逻辑契约，线协议、序列化、状态存储和厂商 RPC 映射待联合审查。

## 任务与执行身份

| 对象 | 候选规则 |
| --- | --- |
| Logical Task Key | `(repository, issue_number, stage)`，关联 GitHub Task ID 与独立阶段。仓库必须有明确作用域，项目身份另绑定，避免跨项目上下文复用。 |
| Attempt Key | `(logical_task_key, attempt)`，从 1 起并严格递增。固定授权、验收版本、输入 SHA、候选 SHA（如有）、执行节点及参数。绑定冲突时阻断并保留原记录。 |
| Dispatch ID | `dispatch_id` 先生成并写入 Dispatch Intent，再提交一次启动请求。与 Attempt Key 分开，可用来检索启动结果。通过网络补投不得自行换 ID 或创建新 Attempt。 |
| Runtime / Session / Execution Instance | `runtime_id` 标识实际宿主，`session_id` 标识模型会话，`execution_instance_id` 标识受控的具体执行实例。关闭 Runtime、会话终态与实例终止分别记录。 |
| 关联身份 | `provider_id`、带版本的 `adapter_id`、`workspace_id`、原生 `run_id` 与 `dispatch_id`。厂商字段缺失时填空并记来源、原因和影响。 |

**Single Active Owner。** 同一 Logical Task Key 最多一个活动所有者。先确认授权、依赖、固定输入、占用与数据资格，取得唯一认领后持久化 Dispatch Intent，再调用启动。Intent 记录 Attempt Key、`dispatch_id`、所有者、目标节点、输入绑定、授权与验收引用、状态和时间。持久化或唯一性无法证明时停止分发。租约过期、会话失联、迟到事件和客户端重新启动均不得自行释放占用。

## 启动对账、停止与接管

1. 启动返回已绑定的运行身份时，持久化实际实例和原生 `run_id`（如有）。相同输入及身份的重复事件复用原记录，迟到的非终态事件不得覆盖已确认终态，互斥或无法绑定的证据阻断并保留。
2. 响应丢失时，用原 `dispatch_id` 及持久化输入调用 `reconcile(dispatch_id)`。结果至少区分匹配运行、可靠证据确认从未启动、身份冲突及未知。匹配运行时补记身份并继续跟踪。从未启动需要覆盖实际提交和执行渠道的可靠证据，普通查无结果或不支持查询按未知处理。冲突或未知时保留原占用，禁发下一 Attempt。
3. `CANCEL_REQUESTED` 记录已发取消或关停请求。随后对绑定实例执行 `verify_stop(execution_instance_id)`，检查与运行有关的进程树、后台 Job、子 Agent、远端执行和其他写入途径。对 DSH，Shutdown RPC 成功、会话无输出或主进程退出本身都不足以证明停止。
4. `STOP_CONFIRMED` 记录可追溯证据证明原执行及其下游活动停止。证据不足则为 `STOP_UNKNOWN`，保留占用，禁止启动新 Attempt。只有原 Attempt 的终态和所需停止证据得到确认，或者可靠对账证实从未启动，才可审查释放。人工批准仍需有效，工程检查点、数据资格和新所有权仍须通过独立核验。

## Adapter 逻辑接口

| 操作 | 候选语义 |
| --- | --- |
| `capabilities()` | 返回能力、证据、可用性、准入和版本。 |
| `health()` | 返回 Runtime、连接和节点健康及观测来源。 |
| `quota()` | 依可靠账本、厂商信息或其他授权来源返回 Resource Status。 |
| `start(task)` | 使用已持久化的 Dispatch Intent 与 `dispatch_id` 发起执行。 |
| `status(run_id)` | 查询原生运行状态，映射并保留原始证据引用。 |
| `cancel(run_id)` | 请求停止，分别报告请求结果和停止证据。 |
| `checkpoint(run_id)` | 获取运行或工程检查点及验证信息。 |
| `resume(task, checkpoint)` | 在授权和所有权边界内接续。换执行实例时重新核验旧实例终态、检查点及数据权限。 |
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
| Runtime Shutdown | NATIVE | STATIC_VERIFIED | UNKNOWN | PENDING |
| 进程树及下游终止 | UNKNOWN | UNVERIFIED | UNKNOWN | PENDING |
| 多任务并发 | UNKNOWN | UNVERIFIED | UNKNOWN | BLOCKED |
| 配额可见性 | UNKNOWN | UNVERIFIED | UNKNOWN | PENDING |
| 工程写入 | UNKNOWN（历史仅限受控测试） | UNVERIFIED（工程安全准入） | UNKNOWN | BLOCKED |

DSH 首版单 Runtime 最多一个活动任务，本地节点并发上限为 1。Resource Status 至少标明测量范围、单位、来源和观测时间。来源缺失、过期或不可靠时返回 UNKNOWN，具体量保持空值。任何依赖额度或费用上限的授权在该未知状态下不能放行。

## 检查点与工程回执

- **Runtime Checkpoint** 记录原生会话、运行状态及同宿主恢复信息。可恢复性按厂商与版本验证，跨厂商可移植性无默认保证。
- **Engineering Checkpoint** 保存固定 Input SHA、候选 Commit 或 Patch、已完成步骤、测试证据及剩余验收条件。接收方先验证版本、文件、哈希及授权边界，再决定是否可接续。
- 回执沿用 [DB-02](../../AGENTS.md#db-02--证据与验收)，追加可取得的 `logical_task_key`、Attempt Key、`dispatch_id` 与实际执行身份。输入、授权、候选、证据和三维状态分别记录。失败与未知保留状态、最后证据及接管人。无可回查原生标识时留空并说明原因。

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

接口冻结、选型与运行准入须按[双轨协作](tracks.md)和[阶段路线](roadmap.md)验收。
