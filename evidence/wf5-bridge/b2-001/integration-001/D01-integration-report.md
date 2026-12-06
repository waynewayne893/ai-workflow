# WF5-BR-B2-INTEGRATION-001

固定父提交 `4b8b92226e727385abc288f994b86e51ee0e4cef`，Tree `5b90099af3c8c72f6828b4dcf86e837774043d61`。工程范围为 DSH `0.2.2-rc.5` 的静态映射和 Bridge Mock。两轮各通过 88 项测试，含 B2 原有 42 项、FIX01 新增 25 项、本次新增 21 项。两轮均通过 16 份原始 Fixture 与候选 Envelope 的独立 Schema 校验。工程执行 `succeeded`，独立复核和人工验收均为 `pending`。 [固定输入](D12-fixed-inputs.json) · [逐项结果](D08-results.json) · [DB-02](D10-db02.json)

| 工作包 | 状态 | 结果及限制 |
| --- | --- | --- |
| WP01 | RESOLVED_STATICALLY | 十一项能力映射和 J05 候选有效性约束。M01-D03 原件单独登记为 PARTIAL。 [D02](D02-capability-descriptor.json) |
| WP02 | RESOLVED_IN_MOCK | SDK 方法及通知映射、八项合成转换、冲突和生命周期边界。导入类型和宿主行为的剩余缺口见 D09。 [D03](D03-native-event-mapping.md) |
| WP03 | RESOLVED_IN_MOCK | 16 项原始素材、25 条观测及全部来源索引、合成绑定、断言映射。 [D04](D04-fixtures.json) |
| WP04 | RESOLVED_IN_MOCK | 两轮各 88/88，原有 67 项逐项等价。完整 TypeScript 类型检查 UNVERIFIED。 [D05](D05-assertion-matrix.md) · [D06](D06-test-preservation.md) · [D07](D07-runs/) · [D08](D08-results.json) |
| WP05 | RESOLVED_STATICALLY | 新制品统一 UTF-8 无 BOM，D08 仍为重建，历史 D10 原件保留，新增标准回执。历史用量及费用为 UNKNOWN，外部活动 UNVERIFIED。 [D10](D10-receipt-and-archive.md) |
| WP06 | PARTIAL | 按 Human 授权给出的 J01–J06 与候选边界完成关联矩阵。G0-018 独立原文未取得。已读回 Core FIX01 独立审查，结论为 REQUEST CHANGES。 [D11](D11-core-coordination.md) |

## 发现处理

| 项目 | 状态 | 处理和依据 |
| --- | --- | --- |
| M01-D03 | PARTIAL | 当前获准材料中未找到原件。D02 区分 M02 已审查摘录、此次独立固定源码读回以及未知项。 [D02](D02-capability-descriptor.json) · [D03 源码索引](D03-protocol-sources.json) |
| M02-F01 | RESOLVED_IN_MOCK | 握手、入队、执行观测、结果四层分开，并显式记录作用范围。 [INT-A–D、P](D05-assertion-matrix.md) |
| M02-F02 | RESOLVED_IN_MOCK | 协议请求和回执、stdin EOF、适用平台终止、退出观测和独立停止证明分别建模。 [INT-K、L、U](D05-assertion-matrix.md) |
| M02-F03 | RESOLVED_IN_MOCK | 可信当前冲突和矛盾终态先于普通排序处理。低序号可保留为反证。 [INT-F–I、T](D05-assertion-matrix.md) |
| M02-F04 | RESOLVED_IN_MOCK | 八个原始样例生成八个候选 Envelope，另存样例 07 的退出观测。不可关联的控制字段保持 null。 [D04](D04-fixtures.json) |
| M02-F05 | RESOLVED_IN_MOCK | Supervisor 观测、Bridge 认证后投影与对账、Core 认领及释放三方分工。 [D03](D03-native-event-mapping.md) · [D11](D11-core-coordination.md) |
| M02-F06 | RESOLVED_STATICALLY | 核查类型表中的 8 项入站 RPC、6 项通知、2 项宿主请求，含 working-directory get/set；依赖类型剩余缺口单列。 [D03](D03-native-event-mapping.md) |
| M02-F07 | RESOLVED_STATICALLY | 从归档分项重组编码正常的 D08 和无 BOM 校验清单。保留原字节及摘要。 [D10](D10-receipt-and-archive.md) |
| M02-F08 | RESOLVED_STATICALLY | 记录历史 `delivered` 的归档语义并生成当前标准 DB-02。 [D10](D10-receipt-and-archive.md) |
| M03-F01 | RESOLVED_STATICALLY | D06/U01 的 Schema 缺口已覆盖。独立 Draft 2020-12 校验原始 16 项。 [校验结果](D08-results.json) |
| M03-F02 | RESOLVED_IN_MOCK | D06/U02、U04、U09 的 Envelope 和身份缺口由单独的结构化输入、独立合成绑定和可追踪的 null 表达。 [D04](D04-fixtures.json) |
| M03-F03 | RESOLVED_IN_MOCK | D06/U10 的候选断言已接入正式运行，逐个 Fixture 指向新增测试。 [D05](D05-assertion-matrix.md) |
| M03-F04 | RESOLVED_IN_MOCK | D06/U03、U05–U08 涉及的合成范围、停止证明、权限和未知值保留在测试及 D09，真实行为仍待各自验证。 [D05](D05-assertion-matrix.md) · [D09](D09-compatibility.md) |
| M03-F05 | RESOLVED_STATICALLY | 读取历史清单时只移除清单文件开头的 BOM，10 项均按原始字节复算。归档原清单保留。 [D10](D10-archive-normalization.json) |
| M03-F06 | PARTIAL | 当前资源实测与历史声明分列。历史调用、费用和平台外部活动缺少原始遥测。 [D12](D12-resource-compliance.md) |

M03-F01–F04 的处理项根据授权要求及 M03 固定 D06/D07 建立对应。独立审查中这四个编号的原始标题未从可访问归档查得。 [M03 固定 D06](../m03-001/D06-evidence-and-unknown-register.md) · [M03 固定 D07](../m03-001/D07-engineering-handoff.md)

## 制品索引

| 交付项 | 实际文件 |
| --- | --- |
| D01 报告与发现矩阵 | [D01-integration-report.md](D01-integration-report.md) |
| D02 十一项机器可读能力 | [capability-mapping.json](../../../../experiments/wf5-bridge-b2/src/dsh/capability-mapping.json) · [D02-capability-descriptor.json](D02-capability-descriptor.json) |
| D03 原生事件映射 | [events.ts](../../../../experiments/wf5-bridge-b2/src/dsh/events.ts) · [D03-native-event-mapping.md](D03-native-event-mapping.md) · [D03-protocol-sources.json](D03-protocol-sources.json) |
| D04 结构化测试素材与来源 | [D04-fixtures.json](D04-fixtures.json) · [Schema 校验器](D04-validate-schemas.py) · [手工映射输入](../../../../experiments/wf5-bridge-b2/test/dsh/inputs.json) |
| D05 正式测试和断言矩阵 | [D05-assertion-matrix.md](D05-assertion-matrix.md) · [测试源码](../../../../experiments/wf5-bridge-b2/test/dsh.integration.test.ts) |
| D06 原 67 项保持报告 | [D06-test-preservation.md](D06-test-preservation.md) · [D06-preservation.json](D06-preservation.json) |
| D07 两轮原始记录 | [第一轮](D07-runs/round-1/) · [第二轮](D07-runs/round-2/) · [复现脚本](D07-reproduce.sh) |
| D08 逐项结果 | [D08-results.json](D08-results.json) · [提取脚本](D08-collect-results.py) |
| D09 接口兼容和未知项 | [D09-compatibility.md](D09-compatibility.md) |
| D10 标准回执与历史归档映射 | [D10-db02.json](D10-db02.json) · [D10-receipt-and-archive.md](D10-receipt-and-archive.md) · [历史来源索引](D10-archive-normalization.json) |
| D11 Core 协调和 B3 准入 | [D11-core-coordination.md](D11-core-coordination.md) |
| D12 补丁、资源和哈希 | [D12-source.patch](D12-source.patch) · [D12-resource-compliance.md](D12-resource-compliance.md) · [D12-fixed-inputs.json](D12-fixed-inputs.json) · [SHA256SUMS](SHA256SUMS) |
