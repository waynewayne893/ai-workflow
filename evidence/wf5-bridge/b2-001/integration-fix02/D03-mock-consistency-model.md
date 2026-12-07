# D03 · Mock Consistency Model and Linearization Boundaries

## Control Decision Linearization

模型覆盖一个 Node.js isolate、一个合成宿主和固定 Mock 组件。Journal、Core store、Runtime ledger 的每个规范化路径共享单调递增的进程内 revision。提交以同一文件的同步 rename 为线性化点。条件更新检查草稿所读 revision、依赖条件和自己的 revision，随后无用户回调直至 rename。嵌套写入会提升 revision，即使字段恢复原值，旧草稿仍失效。重开文件可读取持久状态。重新启动进程需要重新取证，旧见证没有跨进程效力。

| 决定 | 权威及读取版本 | 可验证的提交条件与提交点 |
| --- | --- | --- |
| 物理未启动封口 | Runtime ledger 请求、pending、实例、封口及绑定 | Runtime 在 ledger rename 提交封口。Bridge 的未启动投影还须检查最新 Journal 的冲突和待关联证据。每次用于释放或补投都重新验证。 |
| 补投资格与消费 | Core 当前权属、Journal 绑定和未消费资格、Runtime 封口或原幂等证明、当前授权 | 通过重新对账后，在 Runtime 接受前按依赖版本条件提交 Journal 的 `REPLAY_ALLOWED`。该 Journal rename 消费一次资格。 |
| Runtime Intake | 固定权限控制器、Capability 登记器、Core、Journal、Runtime ledger | ledger rename 提交前运行受控鉴权。校验绑定及所需动作、依赖 revision 与消费状态。提交后可以失去应答，Runtime 承接事实通过对账确认。 |
| 当前停止证明与释放 | Journal 全部适用终态和身份事实、当前 Core 权属、绑定的 Runtime epoch、六范围停止证明、当前授权 | Bridge 条件更新 Journal，产生绑定 revision 的见证。Core 独立对账取证，并在其 store rename 前验证见证、Runtime revision 和授权。状态变化则保有所有权。 |
| 后继认领 | Core 持久 grant 及 predecessor 标记 | Core 的条件 store rename 决定认领。前任已启动时，Bridge 仍要求经验证的检查点才接受后继 Intake。 |
| Capability 执行资格 | 固定角色与记录绑定、可信时钟、当前原始四维、撤销历史 revision | 当前有效决策结合历史撤销计算。有生效撤销时先持久登记。真正生效的执行决定在 Runtime Intake 的同一条件提交处确认。 |

读取版本按文件跟踪，同一文件中无关任务的并发修改也可能使一次见证失效。重新收集后，其他任务仍可正常释放。单文件 rename 不提供多文件事务。Journal 消费和 Runtime 接受各有独立提交结果。文件系统外部写入、异步其他进程、生产级网络 fencing 和分布式运行不在此保证内。

## Evidence Lifecycle

保留收到的原始证据和来源决定。当前权属、完整任务绑定、Epoch、实例及提交代次构成适用性边界。可信待关联证据既不证明执行，也不证明历史无关。绑定成立后重新评估，未能证明代次时继续待决。已知旧 Attempt、旧 Epoch、旧代次、无关实例或未验证来源不会自动关联。历史对账仅证明其观察时刻。持久停止事实与当前停止适用性分别检查。

## Authority Lifecycle

控制器固定 Capability 和 Transport 登记器及事件来源。分别校验签发或观察时间、有效区间及可信当前时钟。BLOCKED 依现有信息保守视为明确撤销。当前窗口用到期状态展示 Admission，撤销历史仍阻断旧资格。同一作用域的较新合法授权需独立重签。登记器对象身份与角色绑定是合成进程内来源证明。

## Runtime Intake Boundary

预检可拒绝，持久 Intent 可恢复，资格消费记录一次提交权，Runtime ledger 提交记录接受。提交前撤销会阻断接受；资格已消费时保持消费事实。提交后撤销只能交给取消与对账，失去应答时以 UNKNOWN 表示观测缺口。详见 [Intake 判据](D08-admission-intake.md)。

可复核实现见 [StateFile](../../../../experiments/wf5-bridge-b2/src/store.ts)、[Bridge](../../../../experiments/wf5-bridge-b2/src/bridge.ts)、[SyntheticCore](../../../../experiments/wf5-bridge-b2/src/core.ts)、[Runtime](../../../../experiments/wf5-bridge-b2/src/runtime.ts)。四个边界仅作为 G0-004-P2 联合研究候选输入。
