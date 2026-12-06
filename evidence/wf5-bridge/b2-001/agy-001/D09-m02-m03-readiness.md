# D09 — M02 / M03 分项接口准入建议

> 本报告基于固定候选 `c5ba2401d38fa6d07d80ed595b6de22bb701c595`（接口版本 `0.2.0-experimental.2`、共享契约 `0.3.0-draft / NOT FROZEN`）的独立验证结果给出分项建议。**本报告不批准启动 M02、M03、DSH 或任何真实 Runtime 接入。**

---

## 1. 分项准入结论总览

| 阶段 | 目标范围 | 独立准入建议 | 关键前提与门禁 |
| --- | --- | --- | --- |
| **M02** | 静态能力盘点与可用性证据录入 (`native-capability-descriptor.schema.json` + `normalize()`) | **`PASS WITH NOTES`**（仅限**只读静态能力盘点**的有条件准备就绪） | 仍受 `DSH-M02 NOT AUTHORIZED` 与 `Shared Contract NOT FROZEN` 约束；须由 Human 单独书面授权后方可在隔离只读边界启动，**不得**运行或写入 DeepSeek/DSH 生产环境。 |
| **M03** | 宿主侧原生事件、故障注入 Fixture 与接续/停止生命周期适配 (`native-event-envelope.schema.json` + `native-adapter-fixture.schema.json` + `Bridge`) | **`REQUEST CHANGES`**（当前**不足以**安全开展宿主侧正式适配器研发，**建议暂缓准入**） | 必须先修复 `BR-REV-F01`/`F02`/`F03` 安全缺陷，并补齐事件冲突来源信任、Schema/Runtime 对齐、进程树停止观测与 Fixture 运行时校验。 |

---

## 2. M02 详细准入评估 — `PASS WITH NOTES`（仅限只读静态能力盘点）

### 已满足条件（支持 M02 开展静态盘点材料整理）
1. `native-capability-descriptor.schema.json` 与 `src/capabilities.ts#normalize` 完整覆盖 11 项 Adapter 逻辑操作，且严格保持 `Support / Evidence / Availability / Admission` 四维独立。
2. 静态声明中的 `observed_availability` 与 `admission_hint` 不会在 `normalize()` 中自动升格为 `AVAILABLE` 或 `ALLOWED`；非法枚举或冲突决策均 fail-closed 为 `BLOCKED`。
3. 版本 (`0.2.0-experimental.2`) 与固定输入 (`ed637c00109c206803b13dba512c190bf22c820f`) 已双端锁定。

### 非阻塞备注与修订建议（Notes，建议在 M02 正式交付前/中补齐）
1. **Schema 对齐 (`IFACE-F01`)**：为 `native-capability-descriptor.schema.json:164-170` 的 `field_sources` 补充 `"minItems": 1`，并收紧 `nonempty` 与 Schema 对纯空格字符串的过滤 (`IFACE-F02`)。
2. **宿主元数据扩展 (`IFACE-F03`)**：M02 需响应 `WF5-BR-R09`（Windows 安全更新版本核验），建议在顶层或独立观测对象中增加结构化 `host_os`、`runtime_version` 与 `observed_at` 字段（否则只能暂记于 `limits` / `source_ref`）。
3. **保留门禁**：`DSH-M02 NOT AUTHORIZED`；禁止安装或调用未授权的 DSH SDK；不启动 DeepSeek。

---

## 3. M03 详细准入评估 — `REQUEST CHANGES`（阻断项清单）

若直接基于当前 `c5ba2401` 接口与 Bridge 内核开展 M03 宿主侧适配器与接续开发，存在以下**不可接受的契约违背与安全缺口**：

### 阻塞项（Blocking Defects）
1. **检查点无独立信任锚定 (`BR-REV-F01`, `RUNTIME REPRODUCED`)**：接管时 `verifyCheckpoint()` 只校验字节与检查点自带 `candidate_digest` 自洽，不校验 Core/Journal 中登记的候选摘要与不可变引用，导致中间替换工程制品可直接通过接管验证并启动新实例。
2. **可信身份冲突被静默忽略且接口无法鉴权 (`BR-REV-F02` / `IFACE-F04`, `RUNTIME REPRODUCED` + `STATIC FINDING`)**：真实宿主事件出现 `identity_correlation: 'CONFLICT'` 时会被 `eventUsable()` 直接丢入 `HISTORY_UNCORRELATED`，无法阻断释放与接管；同时 `NativeEvent` 缺少认证/来源边界字段，无法防止外部伪造冲突触发 DoS。
3. **检查点读取窗口撤销 `RESUME`/`CHECKPOINT` 权限仍放行启动 (`BR-REV-F03`, `RUNTIME REPRODUCED`)**：`Bridge.resume()` 在读取检查点后仅重检 `START`，不重检 `RESUME` 与 `CHECKPOINT`。
4. **事件标识与证据字段 Schema-vs-Runtime 严重漂移 (`IFACE-F05`/`F06`/`F07`, `RUNTIME REPRODUCED`)**：厂商常见包含 `@`、空格或 >128 字符的事件 ID 与空 `evidence_refs: []` 行为与 Schema 矛盾；合法 Schema 事件可能在运行时无告警地降级为 `HISTORY_UNCORRELATED`。
5. **M03 停止与下游观测缺少 Envelope 表达 (`IFACE-F08`, `STATIC FINDING`)**：`HANDOFF-M02-M03.md` 期望 M03 通过 Envelope 传递进程树/下游观察与启动回执丢失细节，但 `native-event-envelope.schema.json` 无对应字段。
6. **Fixture 缺少运行时校验且观测来源枚举锁死 (`IFACE-F10`/`F11`, `STATIC FINDING`)**：`native-adapter-fixture.schema.json` 的 `observations[].source` 仅支持合成枚举且全套代码无载荷校验器。

### M03 准入最低前置条件（Exit Criteria before M03 Start）
1. 在 Bridge B2 后续修订版中修复 `BR-REV-F01`、`BR-REV-F02`（含可信来源表达）、`BR-REV-F03` 及 `deny()` 缺失 `dispatch_id` 审计记录，并补充对应回归测试（复核通过）。
2. 将三个实验接口升级至新草稿版本（如 `0.2.0-experimental.3`），完成 Schema 与运行时约束对齐，补齐停止作用域观测载体及非合成观测来源。
3. 取得 `WF5-CORE` 对共享契约修订与跨轨兼容性的联合审查；保持 `Shared Contract NOT FROZEN`。
4. 继续保留全部历史门禁：`DSH-M02/M03 NOT AUTHORIZED`、`P1-DSH-APPROVAL OPEN`、`WF5-BR-R09 OPEN`、`DSH Engineering Write / E05-D BLOCKED`、`E04-C DEFERRED`、`G0-003-B NOT AUTHORIZED`。
