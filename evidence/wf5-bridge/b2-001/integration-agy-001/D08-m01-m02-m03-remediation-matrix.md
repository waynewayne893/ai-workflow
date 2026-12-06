# D08 — M01/M02/M03 Remediation and Traceability Matrix (`WF5-BR-B2-INTEGRATION-AGY-001`)

> **Dimension Verdict: `PARTIAL`（含 `M02-F03`、`M03-F02`、`M03-F04` 未闭环缺陷及 `INT-R01`/`R02`/`R04` 历史限制）**

---

## 1. M02 Findings (`M02-F01`–`M02-F08`) 逐项复核

| Finding | Original Requirement | Candidate Evidence & Code | Independent Review Status | Notes & Gaps |
| --- | --- | --- | --- | --- |
| **M02-F01** | 区分握手、入队、执行观测与结果四层及作用范围 | `src/dsh/events.ts`, `INT-A–D, P`, [B01](D07-boundary-tests/boundary-results.json) | `RESOLVED_IN_MOCK` | `initialize` (`RUNTIME`), `messageId` (`SESSION`), `session.status` (`SESSION`), `query.completed` (`COMMAND`) 均保持 Dispatch `semantics='UNKNOWN'`。 |
| **M02-F02** | 区分协议 shutdown、EOF、平台终止、单进程退出与六域停止证明 | `SHUTDOWN_STEPS`, `STOP_SCOPES`, `INT-K, L, U`, [B08](D07-boundary-tests/boundary-results.json) | `RESOLVED_IN_MOCK_WITH_NOTES` | 真实进程树/后台作业/远端停止仍未实测；`Bridge.releaseEvidence()` 提交过时缓存（由 Core 兜底拦截，见 B07）。 |
| **M02-F03** | 可信冲突和矛盾终态先于排序；低序号矛盾终态保留反证 | `src/bridge.ts`, `INT-F–I, T`, [B03–B05](D07-boundary-tests/boundary-results.json) | **`PARTIAL / OPEN DEFECT`** | **`DEFECT-1` & `DEFECT-2`**：若 `reconcile()` 先于终态在 `RUNNING` 时置位 `row.reconciled=true`，或 `response-lost` 阶段可信事件被标 `HISTORY_STALE` 丢入历史而未入 `row.terminals`，后续对账与释放均漏检矛盾终态并允许非法 `RELEASED` 与 `instance-2` 启动。 |
| **M02-F04** | 8 项 M02 样例及退出观测转换为 `experimental.3` Envelope 且不伪造控制身份 | `D04-fixtures.json`, `convertDshObservation`, [D06](D06-fixture-and-schema-verification.md) | `RESOLVED_IN_MOCK` | 全部 8+1 项经 Draft 2020-12 校验且保留不可关联字段为 `null`。 |
| **M02-F05** | Supervisor 观测、Bridge 投影对账、Core 全局认领释放三方职责分离 | `src/core.ts`, `src/bridge.ts`, `src/runtime.ts`, [B08](D07-boundary-tests/boundary-results.json) | `RESOLVED_IN_MOCK_WITH_NOTES` | 受控分工仅限于同进程合成 Mock（`EventSources` WeakMap 句柄与进程内对象调用）。 |
| **M02-F06** | 覆盖 8 RPC、6 通知、2 宿主请求（含目录读写）；明确剩余类型缺口 | [D05-upstream-protocol-verification.json](D05-upstream-protocol-verification.json), `INT-R` | `RESOLVED_STATICALLY` | 与上游 `9c2670d3...` 12 份源码逐项一致；扩展 `SessionEvent` 载荷按不透明字段处理。 |
| **M02-F07** | 修复 M02 `D08` 编码与 `D11` BOM 校验，同时保留原字节证据 | `D10-normalized/m02-*`, [D02](D02-integrity-and-patch-verification.md) | `RESOLVED_STATICALLY` | 原 `m02-001/D11-SHA256SUMS` 含 BOM 保留未改，剥离 BOM 后 10/10 字节复算一致。 |
| **M02-F08** | 说明历史 `delivered` 语义并生成标准 DB-02 | `integration-001/D10-receipt-and-archive.md`, `D10-db02.json` | `RESOLVED_STATICALLY` | `delivered` 明确界定为归档交付；本次审查另补齐独立 `review=failed` DB-02 回执。 |

---

## 2. M03 Findings (`M03-F01`–`M03-F06`) 按原始固定含义重新核对与对账（含 `INT-R03`）

Codex `integration-001/D01-integration-report.md` 将 `M03-F01..F04` 对应至 M03 `D06` 的 `U01`、`U02/U04/U09`、`U10`、`U03/U05-U08`（因未能取得独立原编号表）。按本次独立审查授权 §9 固定的 M03 原始含义，重新对账如下：

| Finding | Fixed Original Meaning (Authorization §9) | Codex D01 Mapping Discrepancy (`INT-R03`) | Independent Review Status | Evidence & Remaining Gaps |
| --- | --- | --- | --- | --- |
| **M03-F01** | 自然语言观测到确定性事件载荷的转换 | Codex 映射至 `D06/U01` (Schema 缺口) | `RESOLVED_IN_MOCK_WITH_NOTES` | `test/dsh/inputs.json` + `fixtures.ts` + `convertDshObservation` 将 25 条 M03 自然语言观测确定性转换为 25 个通过 Draft 2020-12 校验的 Envelope（SHA-256 精确可复现）。**Note**: `fx06` 的两项 `obs-2` 载荷在 `inputs.json` 中重复 `obs-1`；真实线协议转换未接入运行时。 |
| **M03-F02** | 可信绑定冲突缺少完整结构化身份和独立来源证据 | Codex 映射至 `D06/U02, U04, U09` (近似接近) | **`PARTIAL / OPEN DEFECT`** | 独立合成绑定与 `EventSources` 句柄在 `INT-G`/`fx04` 建立，但：(1) **`DEFECT-4`**（`src/dsh/events.ts:240-241`）使无 Session Wire 消息绕过 `expected_session_id` 检查并触发伪/跨作用域 `TRUSTED_IDENTITY_CONFLICT`；(2) `native-event-envelope.schema.json` `binding` 只能表达单方绑定而非冲突双方的结构化身份；(3) `EventSources` 仅为同进程 WeakMap Mock，无真实加密/认证来源证明。 |
| **M03-F03** | 六项停止作用域未在相关素材中完整结构化 | Codex 映射至 `D06/U10` (测试断言，错位) | `RESOLVED_IN_MOCK_WITH_NOTES` | `events.ts` (`STOP_SCOPES`)、`fx05`/`fx06`、`INT-K/L/U` 与 [B07/B08](D07-boundary-tests/boundary-results.json) 均结构化全部 6 域 (`instance`, `process_tree`, `background_jobs`, `child_agents`, `remote_runs`, `other_writers`) 及 `evidence_refs`。**Note**: `fx06` obs-2 载荷重复，且 `Bridge.releaseEvidence()` 缓存过期 `STOP_CONFIRMED`（B07）。 |
| **M03-F04** | 逻辑测试引用转换为可执行断言 | Codex 映射至 `D06/U03, U05-U08` (错位) | **`PARTIAL / OPEN DEFECT`** | 原 M03 `B2-Txx` 逻辑引用已通过 `INT-A–U` 21 条可执行测试接入 `node --test` 运行。但 21 条自测**未发现 `DEFECT-1`、`DEFECT-2`、`DEFECT-3`、`DEFECT-4`**，对关键时序与边界覆盖不足。 |
| **M03-F05** | D11 SHA256SUMS BOM | Codex 映射一致 | `RESOLVED_STATICALLY` | 原 `m03-001/D11-SHA256SUMS` 含 UTF-8 BOM 保留；剥离清单 BOM 后 10/10 原始字节复算一致。 |
| **M03-F06** | 实际消息数和工具调用次数缺失 | Codex 映射一致 | `PARTIAL` | 历史阶段实际消息数、工具调用次数与计费遥测均真实保持 `UNKNOWN`，不补造。 |

---

## 3. 专项遗留项核查 (`INT-R01`–`INT-R04`)

| ID | Description | Independent Status | Handling |
| --- | --- | --- | --- |
| **INT-R01** | `M01-D03` 原始制品缺失 | **`UNVERIFIED / PARTIAL`** | 本地与远端固定分支均不可取得该历史原件；不补造证据，保留限制。 |
| **INT-R02** | `WF5-JOINT-G0-018` 独立原文缺失 | **`UNVERIFIED / PARTIAL`** | 仅见于派生/引用记录，独立原文未取得；不补造证据，联合 WP06/G0-004 保留 `PARTIAL`。 |
| **INT-R03** | 原始审查编号差异（Codex D01 vs M03 原 F01–F04） | **RECONCILED** | 已按 §9 固定原始含义重建第 2 节完整对账矩阵，修正 `M03-F01`–`F04` 语义与状态。 |
| **INT-R04** | 完整 TypeScript 静态类型检查 | **`UNVERIFIED`** | 环境中无 `tsc`（未安装新依赖）；测试通过 Node `v22.23.5` built-in type stripping 执行，不替代完整类型检查。 |
