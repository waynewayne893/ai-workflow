# WF5-BR-DSH-PILOT-REVIEW-001

**独立研究裁决 `REQUEST RESEARCH CHANGES`。** DSH 可以继续承担限定静态研究，也可以提供供人审查的候选文本。当前报告需要修正 Bridge 能力基线、SDK Profile 激活语义和检查点设计。**DSH Engineering Write 仍为 `BLOCKED`。**

## R01 · 固定输入与原件完整性

从固定提交 `682b4bfd860620f4deaa5beb98f5f04c263be8bf` 读回报告，独立复算 SHA-256 为 `e6b740e625c65faaf3d0dc87d1b5c1c9390e5f4401ae9f7bf9e4b49278a7abc4`，与远端清单一致。你确认原始交付只有只读粘贴文本。远端文件与这份附件的 **19,410 字节逐字节一致**，D01–D10 十节齐全。附件和远端文件均保留 214 个 CRLF、Tab 表格和纯文本标题，均无 Markdown 标题标记或代码围栏。两份可核验记录之间没有格式或内容变化。DSH 界面的原始渲染未作为第二份输入提供。 [固定报告](https://github.com/waynewayne893/ai-workflow/blob/682b4bfd860620f4deaa5beb98f5f04c263be8bf/evidence/wf5-bridge/dsh-pilot-001/D01-D10-research-report.md) · [校验清单](https://github.com/waynewayne893/ai-workflow/blob/682b4bfd860620f4deaa5beb98f5f04c263be8bf/evidence/wf5-bridge/dsh-pilot-001/SHA256SUMS)

已核对指定的 DSH 上游、FIX02、AGY-003、M02、M03 和 P2 设计提交，以及仓库的 `AGENTS.md`、`README.md`、`HANDOFF.md` 和适用授权记录。本次独立裁决的对象是 DSH 研究报告。此前由 Codex 交付的 FIX02，其工程反例和独立裁决沿用 AGY-003。 [仓库规则](https://github.com/waynewayne893/ai-workflow/blob/ed637c00109c206803b13dba512c190bf22c820f/AGENTS.md) · [AGY-003](https://github.com/waynewayne893/ai-workflow/commit/ff7b5acbab0dd1af17084ab48eab2997fbc1b578) · [P2 候选](https://github.com/waynewayne893/ai-workflow/commit/eea671532ba64adf5fe6dd51ccebdc83ed416d4d)

## R02 · 固定上游源码核验

| 声明 | 独立核验结果 |
|---|---|
| Full SDK 扩展面 | 固定版支持 Profile、`dshHome`、patch、工作目录、模型路由、事件订阅及会话树订阅。`initialize` 校验路由。`prompt` 返回消息入队身份，`query` 区分 prompt 和原生命令。`serverInfo.version` 是 SDK 协议实现的标识，不能用于认定实际安装版本。 [客户端选项](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/sdk/client/src/types.ts#L23) · [SDK 服务端](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/sdk/server/src/server.ts#L227) |
| Approval 覆盖 | `approval/request` 需要显式启用，且仅转发 SDK 所拥有的 Agent 或其受管后代已经发起的审批。`allowed-once` 只针对该次请求，非法响应被拒绝。没有证据表明所有模型调用、工具副作用或 Host 权限操作均经过此入口。 [转发条件](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/sdk/server/src/server.ts#L123) · [协议字段](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/sdk/protocol/src/types.ts#L221) |
| 会话与事件 | `resume` 恢复既有持久会话，不发送新输入。可独立核验基础 `SessionEventMap`，而实际组合会由插件扩展事件类型。已核对的 SDK 事件可用作观察素材，WF5 Dispatch、实例和代次仍需独立绑定。 [会话恢复](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/sdk/server/src/server.ts#L334) · [事件类型](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/session/src/types.ts#L438) |
| Wait、Close 与取消 | `session/wait` 等根 Agent idle 和受管后代结束。SDK `close()` 先尝试协议 `shutdown`，再关闭 stdin 并按平台终止子进程，成功返回前确认该进程退出。固定 **SDK stdio** 请求面无 per-session cancel 或 close。独立 ACP 入口有会话取消，内部 Agent 也有取消接口。上述事实均不足以证明六范围停止。 [Wait](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/sdk/server/src/server.ts#L359) · [SDK 请求面](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/sdk/protocol/src/types.ts#L209) · [关闭](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/sdk/client/src/dispose.ts#L71) · [ACP 取消](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/acp/acp/src/index.ts#L367) |

以上为本轮固定源码核验。报告对 M01–M03 的复用属于历史证据。Human 当前安装包、实际 Profile、装载插件和宿主权限均未独立核验。

## R03 · 历史证据对账

- **已在 Mock 完成。** AGY-003 的 Draft 2020-12 结果覆盖 **3 份 Schema、16 个原始 M03 Fixture、34 个衍生 Envelope、1 份 Capability Descriptor**。三项负向探针均被拒绝，分别是错误 Fixture 版本、Envelope 额外字段和 Descriptor 缺失 `verify_stop`。34 个 Envelope 由 25 个 M03、8 个 M02 示例和 1 个进程退出观察组成。D05 与 D08 可保留 M03 原交付时尚未正式验证的历史事实，同时应登记后续已完成的验证。 [M03 原报告](https://github.com/waynewayne893/ai-workflow/blob/4b8b92226e727385abc288f994b86e51ee0e4cef/evidence/wf5-bridge/b2-001/m03-001/D08-original-delivery-report.md) · [AGY-003 机器结果](https://github.com/waynewayne893/ai-workflow/blob/ff7b5acbab0dd1af17084ab48eab2997fbc1b578/evidence/wf5-bridge/b2-001/integration-agy-003/D09-schema-and-fixture-results.json)
- **仍有 Mock 层缺口。** B2 Mock 在固定提交已有实现。FIX02 两轮各 115/115，AGY-003 总体仍为 `REQUEST CHANGES`。`INT-FIX02-F01`–`F03` 是阻断发现，`F04`–`F07` 保留原编号和裁决。`INT-R04` 完整类型检查仍为 `UNVERIFIED`。`M01-D03`、`WF5-JOINT-G0-018` 仍为 `PARTIAL`，`M03-F06` 的历史用量仍为 `UNKNOWN`。 [独立裁决](https://github.com/waynewayne893/ai-workflow/blob/ff7b5acbab0dd1af17084ab48eab2997fbc1b578/evidence/wf5-bridge/b2-001/integration-agy-003/D01-independent-fix02-review-decision.md) · [历史对账](https://github.com/waynewayne893/ai-workflow/blob/ff7b5acbab0dd1af17084ab48eab2997fbc1b578/evidence/wf5-bridge/b2-001/integration-agy-003/D09-historical-findings-and-joint-coordination.md)
- **仍缺真实环境证据。** 实例与代次的权威来源、当前宿主的审批与撤销、六范围停止、插件完整性和故障恢复均未获运行验证。D01、D09 应分别记录项目已有 Mock、本轮 R1 范围和未来 Runtime 门禁。Shared Contract 仍为 `0.3.0-draft / NOT FROZEN`。 [固定共享契约](https://github.com/waynewayne893/ai-workflow/blob/ed637c00109c206803b13dba512c190bf22c820f/docs/v5/shared-contract.md)

## R04 · BSCEA 能力与缺口矩阵

| 能力 | 分类与审查结论 |
|---|---|
| Dispatch / Instance 绑定 | `EXISTING PARTIAL IMPLEMENTATION`。FIX02 已有完整任务指纹、实例、Epoch 和提交代次。真实 Supervisor 的权威绑定仍缺证据。 |
| Logical Task Key / Attempt Key | `ALREADY IMPLEMENTED IN MOCK`。复用 Global Ownership、Stage、Attempt 和独立 Dispatch 键。 |
| Launch reconciliation | `EXISTING PARTIAL IMPLEMENTATION`。持久 Intent、丢失应答、原 Dispatch 对账及受控补投已实现。可信 `RUNNING` 与未启动结论的冲突仍受 `INT-FIX02-F03` 阻断。 |
| Approval boundary | `BLOCKED BY RUNTIME AUTHORIZATION`。Mock 已有准入和有效资格检查。真实强制拦截、审批来源和撤销属 P1-DSH-APPROVAL 与 E05-D 的验收范围。 |
| Event normalization | `ALREADY IMPLEMENTED IN MOCK`。已有 DSH normalizer、Envelope 和请求响应关联。真实来源证明与重开后的权威绑定仍有缺口。 |
| Checkpoint / Resume | `ALREADY IMPLEMENTED IN MOCK`。工程检查点已有候选摘要、独立登记和接收方校验。`checkpoint → sessionId` 可作辅助关联，若要成为新接口字段，属于 `NEW REQUIREMENT`。该映射无法提供工程检查点所需的制品和权限证据。 |
| Cancellation / stop proof | `EXISTING RESEARCH GAP`。Mock 已区分取消请求和六范围停止。真实 Supervisor 留证仍待授权。若 `cancel(dispatchId)` 依赖整进程关闭，必须先证明该 Runtime 只承载该任务及其下游。 |
| Evidence lifecycle | `BLOCKED BY JOINT PROTOCOL`。已有待关联、历史留存和条件提交。真实信任域、待决证据与释放见证的协议仍是 P2 候选。 |
| Core Claim / Release | `ALREADY IMPLEMENTED IN MOCK`。SyntheticCore 演示权威边界。`INT-FIX02-F01` 仍阻断接受释放见证的工程结论。全局 Claim 与 Release 继续归 Core。 |

BSCEA 可保留为**现有 Bridge 的缺口说明和接口草案**。目前没有建立独立模块的证据依据。 [任务身份](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/model.ts#L14) · [Bridge](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/bridge.ts#L354) · [工程检查点](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/checkpoint.ts#L34) · [P2 Bridge 候选](https://github.com/waynewayne893/ai-workflow/blob/eea671532ba64adf5fe6dd51ccebdc83ed416d4d/evidence/wf5-joint/g0-004-p2-design-001/D08-bridge-design-candidate.md)

## R05 · Creator Mode 与插件信任边界

Creator 与满足同一 Profile 条件的 Standard 使用同一 `plugin_manager` 和权限检查。插件可在 Host 进程中注册服务、工具和事件。Cordis 的 Agent scope 与 preset scope 管理注册可见性和释放周期。它们不提供独立 OS 权限边界，已核验材料也未建立可移植的“Session Plugin”安全契约。Profile 变更会持久化并影响共享该 Profile 的会话。支持 HMR 的配置可热激活，固定版本的 Full SDK `sdk` 配置是 startup-only，保存后须重启才应用。 [Creator 记录](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/.agents/notes/implemented/architecture/2026-09-16-creator-persistent-plugin-management.md#L11) · [Agent scope](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/core/agent/README.md#L72) · [SDK Profile](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/bundle/sdk-app/README.md#L65)

包管理实现已有版本和兼容性检查，部分拒绝路径会恢复 manifest、lockfile 并重装。下载缓存仍可能保留。总体供应链完整性、激活前独立验签、外部副作用和完整恢复仍未验证。 [包管理实现](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/boot/plugin-manager/src/operations.ts#L289)

## R06 · 宿主权限与审批判断

`danger-full-access` 和“审批提示禁用”保留为 **DSH 自报、未独立核验**。固定源码表明，`danger-full-access` 可跳过所调用的 DSH 沙箱路径。审批策略 `never` 会拒绝进入审批服务的请求，但仅凭“没有提示”无法判断实际策略或某个操作是否经过审批。模型产出的 `APPROVED`、Auto Review 和本轮自报零越权，都不足以证明外部审批或隔离成立。插件写入持久 Profile 会把风险带到其他会话与后续重启。 [审批服务](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/docs/subsystems/approval.md#L31) · [沙箱策略](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/docs/subsystems/sandbox.md#L15)

Windows Job Object 可提供受管进程的生命周期控制。完整宿主隔离还需独立核验受限令牌与 ACL、网络出口、凭据、后台任务、远端运行和其他写入者。主进程退出或会话 idle 时，只要仍有相关范围未知，就应保留所有权。 [Windows 进程实现](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/sandbox/sandbox-windows-acl/src/spawn.ts#L15) · [停止判据](https://github.com/waynewayne893/ai-workflow/blob/ed637c00109c206803b13dba512c190bf22c820f/docs/v5/shared-contract.md#L32)

## R07 · Engineering Write 最小前置条件

| 前置条件 | 未来独立验收所需的证据 |
|---|---|
| 外部强制的最小权限 | 固定安装、OS 与 Profile 身份。基线只读，仅任务工作区和隔离 Home 可写。文件、子进程、网络出口、凭据访问、包管理和 Profile 激活均有模型无法改写的拦截点。留存允许路径和禁止路径的实际结果。 |
| P1-DSH-APPROVAL | 查清 E05-C 中无 Human 操作的 `allowed-once` 来源。独立验证人工允许、拒绝、缺席、过期与撤销。授权绑定任务、动作、目标、制品、范围和期限。模型文本或旧审批不能产生有效授权。 |
| 插件完整性与职责分离 | 固定插件及依赖版本、核验制品摘要与来源。开发身份只交候选，审查身份核对证据，激活由独立受控身份操作。篡改、版本漂移及未审批的 Profile 变更均应被拒绝。 |
| 撤销、恢复与停止 | 在授权撤销后阻断新 Intake，对已接受请求独立对账。分别记录实例、进程树、后台 Job、子 Agent、远端和其他写入者。验证重启与失败回退后，授权和制品状态仍可核对，未知时仍维持占用。 |
| E05-D / Engineering Write | Bridge 汇集 G2 的宿主、工作区、凭据、审批和隔离证据，Core 独立复核，Human 明确批准。维持 `Single Active Owner` 与 `One Active Task per Runtime`。部署、插件激活和 B3 仍需各自授权。 |

这是一份未来验收方案，本轮未执行实验。 [历史门禁与解除条件](https://github.com/waynewayne893/ai-workflow/blob/ed637c00109c206803b13dba512c190bf22c820f/docs/v5/risks.md#L5)

## R08 · 四项成熟度判定

| 维度 | 判定 |
|---|---|
| A · 静态自身扩展研究 | **可承担限定研究。** 可做固定源码梳理、证据复用和风险分析。当前报告须完成下列修订。 |
| B · 候选代码提供 | **可提交供审查的文本草案。** 本次交付提供了接口和伪代码，尚无足以认定为可集成实现的候选制品。 |
| C · 隔离工程开发 | **未就绪。** 宿主强制隔离、审批来源和撤销缺独立实证，Engineering Write 维持 `BLOCKED`。 |
| D · 插件开发及运行 | **仅具备静态设计条件。** 构建、安装、加载和激活缺少完整性、隔离、职责分离与恢复证据。 |

## R09 · 独立发现与建议

| 等级 | 证据与受影响能力 | 建议处理 |
|---|---|---|
| **P1** | D06 把 `checkpoint → sessionId` 作为恢复映射，遗漏 Bridge 已有的工程制品、摘要、接收方和授权绑定。影响跨 Attempt 接续与接管。 [检查点校验](https://github.com/waynewayne893/ai-workflow/blob/b8dbdf258557c71550dcb134600471b98c91dd7a/experiments/wf5-bridge-b2/src/checkpoint.ts#L34) | 独立保存厂商会话恢复和 WF5 工程检查点。接管继续要求经验证的制品及 Core 新授予。 |
| **P2** | D01、D05、D06、D08 对 B2、正式 Schema 验证和 Adapter 缺口的描述停留在较早的证据视图。影响复用和拟议工程范围。 [AGY-003 对账](https://github.com/waynewayne893/ai-workflow/blob/ff7b5acbab0dd1af17084ab48eab2997fbc1b578/evidence/wf5-bridge/b2-001/integration-agy-003/D09-historical-findings-and-joint-coordination.md) | 在研究复审材料中补固定证据，将 BSCEA 收敛为现有 Bridge 的差距说明。沿用已完成的验证。 |
| **P2** | D03 对热激活的描述缺少 Profile 条件，对回退的描述遗漏已有包管理回滚。影响激活窗口和恢复预期。 [SDK Profile](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/bundle/sdk-app/README.md#L69) · [回退实现](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/boot/plugin-manager/src/operations.ts#L289) | 明记 Full SDK 重启边界，将包状态回退与 Host 副作用恢复分别验收。 |
| **P2** | D02 和 G4 的取消结论需要限定为 SDK stdio。ACP 已有会话取消，但它和 SDK 进程关闭均无法单独证明全范围停止。 [ACP 源码](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/acp/acp/src/index.ts#L367) | 按入口分别记录取消能力。保留 SDK 专用 Runtime 与外部停止证明要求。 |

`P1-DSH-APPROVAL` 继续 `OPEN`，`E05-D`、DSH Engineering Write 及 B3 继续 `BLOCKED`。AGY-003 发现沿用原编号。本次未新增正式 JT 编号。
