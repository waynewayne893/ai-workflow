# Native Event Mapping

固定协议来自 DSH `0.2.2-rc.5` 提交 `9c2670d3bce5275e0d1610272958121af87787bb`。独立核对 12 个公开源码或文档 blob 的 Git SHA 和字节数。请求、通知和宿主请求的名称集合与固定 TypeScript 协议表一致。M02 D01–D07 为已审查归档材料，D02 和 D05 为事件映射和合成样例的固定输入。 [源码清单](D03-protocol-sources.json) · [M02 归档](../m02-001/) · [事件转换器](../../../../experiments/wf5-bridge-b2/src/dsh/events.ts)

| 原生方法 | 静态转换语义 |
| --- | --- |
| `initialize` | 请求记录配置。有效响应只形成 Runtime 范围的 `RUNTIME_READY`。 |
| `session/prompt` | 请求携带 Session 和输入；响应的 `messageId` 表示输入入队。 |
| `session/query` | prompt 分支表示入队；command 分支是命令范围的结果。 |
| `session/resume` | 恢复已持久化 Session；工程 Checkpoint 的授信、授权和制品校验由 FIX01 管理。 |
| `session/wait` | 关联 Session 和受管后代的等待完成只形成独立事件。 |
| `session/working-directory/get` | `sessionId` 查得 `cwd`。未见 Session ID 时可按原生行为开设 Session，无模型轮次。 |
| `session/working-directory/set` | `sessionId`、`path` 请求换目录并返回 `cwd`。原生行为保留权限和 origin。 |
| `shutdown` | 请求与回执分开。回执先于 Runtime 根上下文清理和进程退出。 |
| `session.event` | 保留 Session 与原生序列。历史样例可只有 `type/seq`。有 `time` 和已检查的 `step/start` 数据时可形成 Session 范围的执行观测。轮次序号不转换成稳定的 WF5 turn ID。 |
| `session.status` | `running` 可形成 Session 范围的观测；`idle` 为 whole-agent 状态。两者都保留 Dispatch 执行为 UNKNOWN。 |
| `session.query.completed` | 命令范围结果。保留原生响应内容和完成原因，WF5 Dispatch 工程结果另取证。 |
| `subagent.started` / `subagent.finished` | 保留父、子 Session 线索；结束通知覆盖本地运行。 |
| `user-question.cancelled` | 宿主问题取消，以原生 `requestId` 关联。 |
| `user-question/ask` / `approval/request` | 宿主交互消息；允许单次工具操作的原生回答只限对应交互。 |

转换器接收结构化 SDK 观测片段，显式区分请求、响应、通知和宿主交互。无参数的协议调用在片段中使用空对象。归档片段按已核对字段投影，额外的原生事实保留在 `raw_status`。八项主样例和附加的退出观测均为 SYNTHETIC。M03 的 Dispatch 级执行事件仅来自显式 Mock Ledger 变体。 `UNKNOWN`、Session、Command 和 Dispatch 作用范围以独立字段表达。 [合成输入与例件](D04-fixtures.json)

Bridge 独立上下文才可注入控制绑定。没有完整绑定时，丢失启动回执可以保留独立 Journal 的原 Dispatch 引用。FIX01 的入口句柄仍须验证项目、提供者、版本和来源引用，并检查当前 Attempt、Ownership、epoch 和实例。排序只处理推进顺序。可信冲突和同实例矛盾终态留存，旧实例、无关任务和未证实来源只进入历史。 [测试 F–I、T](D05-assertion-matrix.md)

关闭先区分协议请求及回执，再区分 stdin EOF 和适用平台的终止动作。SDK 的 POSIX 退路为 SIGTERM 后 SIGKILL；Windows 跳过 SIGTERM，强制终止映射为 TerminateProcess。实际进程退出是下一项独立观测。Supervisor 独立检查实例、进程树、后台 Job、子 Agent、远端运行和其他写入者，Bridge 校验和投影，Core 保留全局释放权威。只收到单进程退出时，其余五项均为 UNKNOWN。 [停止边界测试](D05-assertion-matrix.md) · [固定 SDK dispose](https://github.com/deepseek-ai/deepseek-harness/blob/9c2670d3bce5275e0d1610272958121af87787bb/packages/sdk/client/src/dispose.ts)
