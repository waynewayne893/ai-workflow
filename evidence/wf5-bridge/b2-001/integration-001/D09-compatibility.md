# Interface Compatibility and Remaining Unknowns

`0.2.0-experimental.3` 的三份 Schema、FIX01 Bridge 内核和正式 Shared Contract `0.3.0-draft` 的文件字节均由固定父提交继承。本次校验对象为 FIX01 Schema 中的 Fixture、Envelope 和静态 Descriptor。Runtime-ready、入队、作用范围、部分 Dispatch 引用和详细生命周期留在转换结果旁的附加记录。现行 Envelope 的 `semantics` 在缺乏 WF5 事实时使用 UNKNOWN。 [D02 Descriptor](D02-capability-descriptor.json) · [D04 转换结果](D04-fixtures.json)

| 缺口 | 本次证据与剩余限制 |
| --- | --- |
| 主机、凭据与预算 | 固定 SDK 版本来自上游源码。实际宿主、登录、额度、费用、执行权限和运行次数 UNVERIFIED 或 UNKNOWN。 |
| 导入协议结构 | 核验了基础 `SessionEvent`、序列和部分 turn/step 数据。扩展事件联合、完整 ContentBlock、CommandExecution、子 Agent 停止原因和宿主问题类型仍按不透明输入保留。转换器对固定的观测字段做静态结构检查，全量 wire payload 合规留待后续。 |
| 事件身份与跨线序列 | Session 序列局部有效。跨连接顺序、稳定 turn ID 与重启身份待验证。Session 或命令 ID 不映射成当前执行实例或所有者。 |
| 生命周期、停机及远端后代 | 暂无真机退出、进程树、后台任务、非本地子 Agent、远端运行、其他写入者或资源回收证明。SDK/协议层信息仅形成各自范围的记录。 |
| 准入与负载 | J05 的本地观察和决策窗口是候选。真实来源认证、撤销、时钟策略、资源模型、Runtime Intake、幂等、分布式 fencing 和事务边界待联合裁决和专项取证。 |
| TypeScript | 现有 Node 执行了所有 TypeScript 测试。Cloud 环境无可用的独立 `tsc`，完整静态类型检查 UNVERIFIED。 |
| Schema 引擎 | Python 独立引擎以 Draft 2020-12 运行本次 Fixture 和 Envelope 校验。FIX01 自带的 Node 校验器仍限于其已列出的 Schema 关键词子集，对其他模式无通用符合性结论。 |
| 研究原件 | M01-D03 原件与 G0-018 独立原文未取得。M02 审查摘录与本次固定源码读回各自保留来源。 |

该转换器只在本实验中生成观测及合成上下文。Socket/stdio 接入、实际进程管理和 production release 需分别获得真实证据及授权。 [协议源码索引](D03-protocol-sources.json) · [联合协调](D11-core-coordination.md)
