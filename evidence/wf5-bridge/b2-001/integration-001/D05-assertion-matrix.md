# Formal Regression and Assertion Matrix

新增用例和完整测试命令见源码及两轮原始记录。D04 为每份归档素材保存测试字母、原始 B2 引用、观测路径、SOURCE、`evidence_ref`、unknowns 以及独立合成上下文。 [测试源码](../../../../experiments/wf5-bridge-b2/test/dsh.integration.test.ts) · [D04 机器映射](D04-fixtures.json) · [D07 原始记录](D07-runs/) · [D08 逐项结果](D08-results.json)

| 测试 | 独立预期及依据 |
| --- | --- |
| INT-A | `initialize` 仅输出 Runtime ready、无实例或启动回执，Dispatch 为 UNKNOWN。固定协议的 serverInfo 仅是握手结果。 |
| INT-B | prompt、query 的 `messageId` 均产生输入入队，Dispatch 为 UNKNOWN。协议只定义持久入队回执。 |
| INT-C | `running` 仅形成 Session 范围观测；`idle` 无 Dispatch 终态。FIX01 丢弃两者的 UNKNOWN 投影。 |
| INT-D | 命令完成是 COMMAND 范围结果。向 Bridge 投递也不能改变 Dispatch 的运行状态。 |
| INT-E | 丢失响应时用原 Dispatch 引用保留 UNKNOWN；独立 Ledger 匹配后才对账，无可靠证据时重放被拒。 |
| INT-F | 相同事件重投判为重复；不同低序号事件进入历史；规范化后的等价 JSON 使用相同事件内容。 |
| INT-G | 仅登记来源对应的可信当前绑定冲突进入阻断。即使独立停止确认，仍保留占用且无后继认领。 |
| INT-H | 同实例低序号的矛盾终态仍写入冲突历史，保留原投影并阻断释放。 |
| INT-I | 缺绑定、未核验来源、旧 Attempt、旧实例、旧 epoch、无关任务和不匹配 Session 均不污染当前投影。 |
| INT-J | 对虚构的 per-session cancel RPC 响应拒绝转换。固定 SDK 无该原生方法，因此无成功回执。 |
| INT-K | 协议回执、EOF、POSIX/Windows 终止及独立进程退出分别识别。即便合成 Envelope 声称六域全停，Bridge 仍须独立检查。 |
| INT-L | 六条历史 Supervisor 观测均保留六域；逐一缺失当前任一范围仍为 STOP_UNKNOWN。子 Agent 本地完成不覆盖远端。 |
| INT-M | Session 恢复没有 Checkpoint 的授信。缺授信时拒绝读制品，有合法登记时允许 Mock 工程接续。 |
| INT-N | 缺配额、缺费用各阻断 Runtime Intake（0 次请求）；两项独立、有效的合成测量才允许 Mock 正向。超时不证明回滚。 |
| INT-O | 输入结构、版本、必需身份、时间、枚举及来源类别无效时拒绝；自由文本和额外字段无控制权。 |
| INT-P | 合法合成 Dispatch 先推进执行和结果。独立匹配、终态、六域停止和 Core 决定齐备后释放。 |
| INT-Q | J05 观察和决策独立匹配环境、适配器版本、Runtime 版本与各自生效窗口；过期、未来、重复或冲突按候选策略保守处理。 |
| INT-R | 逐个覆盖 8 个固定 SDK RPC、6 种通知和 2 个宿主请求，含两条目录方法和宿主回复。已核验的 Session step 只能提供 Session 范围观测。 |
| INT-S | 8 项 M02 和 16 项 M03 可确定性重建；25 条 M03 观测原始来源和时间保持、全部 Envelope 通过实验 Schema。 |
| INT-T | Bridge 跨来源对账中，已写入的低序号矛盾终态继续构成反证，禁止释放和后继认领。结果限定于固定 Bridge Mock。 |
| INT-U | Core 决定时实时检查停止域；旧的完整证据遇到可信的当前 UNKNOWN 时保留占用。 |

在两轮中用 Python `jsonschema 4.26.0` 的 Draft202012Validator 独立校验原始 Fixture 与候选 Envelope。构建流程还调用 FIX01 自带的验证器。两轮分别通过 16 项原始 Fixture、25 条 M03 Envelope、8 项 M02 Envelope 和 1 项 M02 附加退出 Envelope。 [独立校验脚本](D04-validate-schemas.py) · [第一轮校验](D07-runs/round-1/schema.stdout.json) · [第二轮校验](D07-runs/round-2/schema.stdout.json)
