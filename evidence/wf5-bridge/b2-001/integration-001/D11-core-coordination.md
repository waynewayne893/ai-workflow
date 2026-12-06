# Core Joint Coordination and B3 Readiness

矩阵使用本任务授权列出的 J01–J06、固定 Shared Contract、Bridge FIX01 协调记录与 Core FIX01 候选文档。WF5-JOINT-G0-018 独立原文未取得，因此 WP06 保持 PARTIAL。Core FIX01 的独立审查为 REQUEST CHANGES，证据显示其跨来源矛盾终态路径可错误释放并启动后继，另有停止证据有效性缺口。可访问记录中未见 Core FIX01 的 Human 验收。 [Bridge FIX01 协调](../fix01/D12-core-coordination.md) · [Core 候选](https://github.com/waynewayne893/ai-workflow/blob/523cd95a70ef00165f8b64bdb55cb17209cfdf95/prototypes/g0-003-atomic-state-mock/fix01/WF5-G0-004-PROTOCOL-CANDIDATES.md) · [Core 独立审查](https://github.com/waynewayne893/ai-workflow/blob/04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a/evidence/wf5-core/g0-003-a/agy-001/D09-independent-review-decision.md)

| 项目 | 本次组件、实际证据 | 剩余边界 |
| --- | --- | --- |
| J01 | D02 的 Checkpoint/Resume 映射，INT-M 验证 Session 恢复与候选独立登记、摘要校验及操作授权分开。 | 生产签发、不可变引用、撤销和接收者绑定由联合裁决。 |
| J02 | D03/D04 的来源、当前关联和冲突通过既有 FIX01；INT-F–I、T 验证普通历史、可信冲突和 Bridge 跨来源对账。 | 网络身份认证、跨宿主时序及 Core 已报告的跨源缺陷仍未解决。 |
| J03 | INT-K、L、U 区分过程信号、六域观测和独立 Core 释放时的反证复查。 | 不可回查时历史证明是否继续有效、可信撤销及释放后的生产处置待定。 |
| J04 | INT-E、N、P 复用本地 Intent 持久化、Mock Ledger 和资源核验；UNKNOWN 保持原 Dispatch 并限制重放。 | 一次性发送资格、Runtime Intake 的厂商幂等、fencing 和跨边界事务无生产证明。 |
| J05 | D02、INT-Q 独立匹配 Observation/Decision 的适配器、环境、版本和有效期。 | 正式时效、来源、时钟、撤销与准入权威仍待定。模型配置只属于 Runtime 观测。 |
| J06 | D09 记录 experimental.3 的空值、作用范围与旁路描述，并沿用 DB-02 当前结构。 | INV-001–018、正式契约，以及 F01–F04 和 AT-01–AT-06 的候选状态保留。 |

Supervisor 提供独立观测，Bridge 负责验证、对账及状态投影，Core 保留全局认领和释放权威。合成来源句柄只在本进程有效，本地事务的结论限定于本地 Mock。Standalone Authority 仍为长期产品候选。

| 门禁 | 状态 |
| --- | --- |
| P1-DSH-APPROVAL | OPEN |
| WF5-BR-R09 | OPEN |
| WF5-G0-001-R3-DEVIATION-001 | OPEN |
| DSH Engineering Write / E05-D | BLOCKED |
| E04-C | DEFERRED |
| CAP-C04 | DEFERRED / NON-BLOCKING |
| G0-003-B | NOT AUTHORIZED |
| Shared Contract | 0.3.0-draft / NOT FROZEN |
| B3 Real Runtime / Production Deployment | BLOCKED |

工程停止点为 **READY FOR INDEPENDENT INTEGRATION REVIEW**。独立复核与 Human 验收分别等待实际裁决。
