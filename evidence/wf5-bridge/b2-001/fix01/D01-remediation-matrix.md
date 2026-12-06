# WF5-BR-B2-001-FIX01 · 发现处理矩阵

输入候选 `c5ba2401d38fa6d07d80ed595b6de22bb701c595`，独立复核 `58623dc4ccd4a0b650d24a71e22307e229d9aafe`。执行授权 `WF5-BR-B2-FIX01-HAR-001`。固定输入已核验原候选 46 项及 AGY D11 的 30 项。AGY D11 SHA-256 为 `18f9ce338674d46a8e3601a9c8b16b3b731795e0cb4ee17fe5b7cef4a6518794`。

| 发现 | 处理状态 | 路径／验证证据 |
| --- | --- | --- |
| BR-REV-F01 | 已修复于 Mock | `src/checkpoint.ts` 独立候选登记绑定源 Attempt、Dispatch、固定输入、Commit 或 Patch、字节摘要、制品引用、接收范围和授权。FIX01-A01–A06 涵盖 D06 原始两项绕过与对照，并验证合法接续。 |
| BR-REV-F02 | 已修复于 Mock | `src/events.ts` 以独立注册的入口句柄验证来源，`src/bridge.ts` 核验当前绑定并保留可信冲突。FIX01-B01–B03 验证当前、旧 Attempt/实例/epoch、无关任务、未经验证和普通 UNKNOWN。未知启动仅在独立 Ledger 可以关联实例时接纳冲突。 |
| BR-REV-F03 | 已修复于 Mock | `src/bridge.ts` 在读前、写 Intent 前和 Runtime 提交前重查 RESUME/CHECKPOINT/START。FIX01-C 全组包含各权限撤销、依赖、所有权、数据和资源重新校验及补投限制。 |
| BR-REV-F04 | 本地原件已核验，远端原件仍未归档 | `D09-authorization-index.md` 补齐引用、路径及哈希。历史 DB-02 沿用其原值，原件未刊入候选。 |
| IFACE-F01 | 已修复 | Descriptor Schema 增 `field_sources.minItems`，FIX01-D01。 |
| IFACE-F02 | 已修复 | 三份 Schema 的非空白正则，FIX01-D01–D03。 |
| IFACE-F03 | 已修复 | 三接口的宿主、Runtime 版本、观测时间元数据，FIX01-D01/D03。 |
| IFACE-F04 | 已修复于 Mock | Envelope 只声明观察来源，实权来自独立入口句柄。FIX01-B01–B03。 |
| IFACE-F05 | 已修复 | Envelope 允许厂商原生 ID 含特殊字符和超过 128 字符，规范绑定不放宽。FIX01-D02。 |
| IFACE-F06 | 已修复 | Envelope 和独立停止观察的 `evidence_refs` 非空，FIX01-D02。 |
| IFACE-F07 | 已修复 | Schema 校验必需字段、血缘、类型和额外属性，FIX01-D02。 |
| IFACE-F08 | 已修复于表示层 | Envelope 含启动回执观测和六项停止观测，可标未知。原生观察不提供独立停止证明，FIX01-D02。 |
| IFACE-F09 | 已修复 | Envelope 与 Fixture 固定 `input_sha`，FIX01-D02/D03。 |
| IFACE-F10 | 已修复 | `src/interfaces.ts#validateFixture` 与例件测试，FIX01-D03。 |
| IFACE-F11 | 已修复于表示层 | Fixture 区分合成、原生与可信控制决定的记录类型，具有观察时间且新断言引用非空。FIX01-D03。 |
| AUDIT-F01 | 已修复 | 拒绝审计绑定有效 Dispatch，并记录阶段、权限动作及理由。FIX01-C，原 T13 继续运行。 |
| HIST-F01 | 历史未验证 | 原 HAR-002 中间源码未找到，不补造快照。保留原始日志及独立审查结论。本次固定差异、基线与最终复现独立可查。 |

D02/D03 为 [完整源码补丁](WF5-BR-B2-001-FIX01.patch) 与仓库实验目录，其中 `test/fix01.test.ts` 含 25 项安全回归。D04 见 [原测试保护说明](D04-original-test-protection.md)。D05/D06 位于 [两轮原始输出](repro-1.tap)、[第二轮](repro-2.tap) 和 [逐案 JSON](test-results.json)。D07/D08 在实验目录的 `INTERFACE-COMPATIBILITY.md` 与 `HANDOFF-M02-M03.md`。D09–D12 在本目录。
