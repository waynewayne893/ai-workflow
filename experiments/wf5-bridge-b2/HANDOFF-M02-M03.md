# M02/M03 工程交接与限制

基线 `ed637c00109c206803b13dba512c190bf22c820f`，实验接口 `0.2.0-experimental.3`。机器定义位于 `interfaces/*.schema.json`。使用本地 JSON Schema 文档作为交接资产，运行时只用 Node 内置模块，运行时直接检查仓库 Schema 子集，未安装通用 JSON Schema 引擎。

| 接口 | 来源与兼容规则 |
| --- | --- |
| Native Capability Descriptor | `interfaces/native-capability-descriptor.schema.json` 固定十一项 Adapter 操作，`test/fixtures.ts#descriptor` 为合成来源。原生支持、Bridge 补充、静态证据、实际观察和独立准入均有各自来源字段。版本或结构不匹配进入 fail closed。 |
| Native Event Envelope | `interfaces/native-event-envelope.schema.json` 完整保留原生 ID、序列、epoch、实例、Session/Message/Turn、血缘、原始状态、证据及观察时间。未知字段可按定义填 null。保留真实厂商映射的待证状态，禁止从 Session、Message 或 Turn 猜测实例。来源元数据不能替代独立可信入口。停机范围与未知子活动是观测事实，停止确认仍须独立核验。 |
| Native Adapter Fixture | `interfaces/native-adapter-fixture.schema.json` 及 `example-fixture.json`。原生输入、故障、独立观察、未知项与安全断言引用分别表达。宿主材料以后依各自授权补充。正式断言由 Codex 独立编写。 |

M02 后续材料可按十一项操作提供原生支持、静态来源与版本，单独列出可用性证据。M03 后续材料可按 Envelope 交付原生事件、关联失败、启动回执丢失和进程树/下游观察。使用原始证据引用和脱敏合成载荷。此交接资料仅供后续参考。

| 逻辑操作 | Mock 路径 |
| --- | --- |
| capabilities | `normalize` |
| health | `MockRuntimeAdapter.health` |
| quota | `Bridge.quota` |
| start | `Bridge.start` 至 Ledger intake |
| status | `Bridge.receipt` 的已绑定运行事实及 Ledger `status` |
| cancel | `Bridge.cancel`，保留请求结果，独立 `verify_stop` |
| checkpoint | 模拟原生定位用 `MockRuntimeAdapter.checkpoint`，工程接续用 `verifyCheckpoint` |
| resume | `Bridge.resume`，支持已绑定工程材料的新 Attempt |
| receipt | `Bridge.receipt`、Legacy DB-02 转换 |
| reconcile | `Bridge.reconcile` 按 Dispatch |
| verify_stop | `Bridge.verify_stop` 及 Ledger 独立观测 |

本候选将采集面与决定面分开。Synthetic Core 是可信测试 fixture，Journal 和 Ledger 各自为串行单写者文件。并发的真实跨进程写者、事务式拥有权与 Intent 提交、权限隔离、外部入口 fencing、供应商真实重放窗口、停止可靠性、掉电与多机恢复均未验证。T13 验证交错请求下排他。T15 使用实际本地进程退出，覆盖指定同步边界，未模拟电源故障。费用证据只针对合成输入。Node 仅剥离类型并运行测试，未执行完整 TypeScript 静态类型检查。

F01/F02 对照支持当前绑定冲突与低序号矛盾终态的试验。F03 用当前独立停止观测，历史停止证明生命周期仍待联合协调。F04 的同步 Mock intake 仅重查当前本地记录，真实入口接受、撤销和在途仍待联审。AT-01–AT-06 继续以 Core/Bridge 联合候选登记，本次未升级为正式不变量。共享契约 `0.3.0-draft` 保持 NOT FROZEN。真实 SDK、M02/M03 实施与 B2-P3 仍在本次授权之外。

M02 后续准备可使用 Descriptor 的宿主、Runtime 和观察元数据。M03 的接口缺口已在本地 Mock 修订，真实入口与安全准入继续等待独立复核、联合裁决及 Human 单独授权。见 [实验接口兼容报告](INTERFACE-COMPATIBILITY.md)。
