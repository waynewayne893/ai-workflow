# B2 实验接口 0.2.0-experimental.3

适用于固定输入 `ed637c00109c206803b13dba512c190bf22c820f` 和本次 Mock。共享契约 `0.3.0-draft / NOT FROZEN`。

| 接口 | experimental.3 规则 |
| --- | --- |
| Capability Descriptor | 顶层增加 `host_os`、`runtime_version`、`observed_at`。保留 11 项操作及四维枚举。每项 `field_sources` 非空，`limits` 可为空。缺字段、错误版本或非法行使整个 Descriptor 不提供准入。 |
| Native Event Envelope | 固定输入与宿主元数据必填，原生 ID 可含厂商字符且无 128 字符限制，绑定 ID 仍遵循内部格式。证据引用非空，空血缘可用；落空 ID 显式为 null。必填 `observation` 只描述来源。启动回执丢失和六项停止观察分别用 `launch_observation`、`stop_observation` 表达。 |
| Native Adapter Fixture | 固定输入与宿主元数据必填。原生输入、观察及断言引用分别至少一项。故障或未知项可为空数组。观测区分 SYNTHETIC、NATIVE 和 CONTROL_DECISION。控制决定记录需要 `decision_ref`，记录本身没有授权效力。 |

三份 JSON Schema 是 JSON 结构的唯一运行时校验源。`src/interfaces.ts` 执行仓库定义所用的 Draft 2020-12 子集，并对非 JSON 对象拒绝。业务上的来源注册、当期身份、时序和授权属于独立门禁。Schema 合法的 UNKNOWN 或缺少实例归属的事件只能作为历史。普通事件须带序号；可信身份冲突已有完整当期绑定和可追查证据时，缺序号仍能保留并阻断。原生观察不会生成 `STOP_CONFIRMED`，该状态仍来自独立 Mock Ledger。

experimental.2 不自动升级，也不接收为 experimental.3。迁移时从原证据补齐新的元数据和来源字段，缺宿主版本或 Runtime 版本可按 Schema 使用 null；缺时间、固定输入或控制来源不得猜测。旧事件只能保留历史，除非用真实可核验信息重建并通过当期绑定与可信来源验证。旧持久化 Intent 缺路径时，补投按 RESUME 的完整权限检验。缺可信候选注册时接续阻断。该候选不提供生产数据迁移器。
