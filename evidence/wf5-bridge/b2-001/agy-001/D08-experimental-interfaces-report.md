# D08 — 三个实验接口兼容性报告 (`0.2.0-experimental.2`)

- 验证脚本: [D08-validate-interfaces.py](./D08-validate-interfaces.py)（仅使用 Python 3.12 标准库，未安装第三方 JSON Schema 校验器）
- 结构化结果: [D08-interface-check-results.json](./D08-interface-check-results.json) 及 [counterexamples-evidence.json](./D06-counterexamples/counterexamples-evidence.json) (`V06_runtime_probes`)

## 1. 确定性检查器覆盖范围声明

`D08-validate-interfaces.py` 实现了一个确定性 JSON Schema Draft 2020-12 子集校验器，支持并实际核验了以下全部在三份目标 Schema 中出现的关键字：
- `$schema`, `$id`, `title`, `$defs`, `$ref` (`#/$defs/...`), `type` (`object`, `array`, `string`, `integer`, `boolean`, `null`), `properties`, `required`, `additionalProperties`, `enum`（严格区分 `bool`/`int` 类型）, `minLength`, `minItems`, `minimum`, `maximum`, `items`, `anyOf`。
- **覆盖确认**：三份 Schema 中使用的所有关键字均 **100% 落入上述受支持子集**（`unsupported_keywords: []`）；但因未使用外部完整 Draft 2020-12 引擎，若后续扩展 Schema 新增 `pattern`、`format`、`if/then/else`、`dependentRequired` 或 `unevaluatedProperties` 等关键字，需同步更新或引入正式校验器。
- 运行时边缘对照探针（`V06_runtime_probes`）通过 Node.js `v22.23.5` 直接调用 `src/capabilities.ts#normalize` 与 `src/bridge.ts#consume` 实际执行验证。

---

## 2. 接口基线与四维/十一操作对照总表

| 接口文件 | `$id` | `interface_version` | `input_sha` 锚定 | 十一项 Adapter 操作 | 对应 TS 实现 | Schema vs 运行时一致性 |
| --- | --- | --- | --- | --- | --- | --- |
| `interfaces/native-capability-descriptor.schema.json` | `urn:wf5:bridge:b2:native-capability-descriptor:0.2.0-experimental.2` | `0.2.0-experimental.2` | `ed637c00109c206803b13dba512c190bf22c820f` | 11/11 完整匹配 | `src/capabilities.ts` (`normalize`) | **PARTIAL**（`field_sources: []` 漂移；空白串通过） |
| `interfaces/native-event-envelope.schema.json` | `urn:wf5:bridge:b2:native-event-envelope:0.2.0-experimental.2` | `0.2.0-experimental.2` | **缺失** | 不适用（`binding` 关联事件） | `src/events.ts` (`eventUsable`), `src/bridge.ts` (`consume`) | **REQUEST CHANGES**（多处验证漂移 + 缺可信冲突来源与停止观测字段） |
| `interfaces/native-adapter-fixture.schema.json` + `example-fixture.json` | `urn:wf5:bridge:b2:native-adapter-fixture:0.2.0-experimental.2` | `0.2.0-experimental.2` | **缺失** | `native_inputs[].operation` 11/11 完整匹配 | 无业务校验器（`test/b2.test.ts:463-467` 仅查 `$id` 与版本） | **PARTIAL**（`example-fixture.json` 结构通过；`observations.source` 限合成枚举且无运行时校验器） |

---

## 3. 逐接口详细核查发现

### 3.1 `native-capability-descriptor.schema.json` 与 `src/capabilities.ts`

1. **十一项 Adapter 逻辑操作 (`STATIC VERIFIED`)**：Schema `operations.properties` 与 `operations.required` 均精确包含并限定以下 11 项（`additionalProperties: false`）：
   `capabilities`, `health`, `quota`, `start`, `status`, `cancel`, `checkpoint`, `resume`, `receipt`, `reconcile`, `verify_stop`，与 `src/capabilities.ts:3-4` (`OPERATIONS`) 一致。
2. **四维 Capability 独立性 (`STATIC VERIFIED` + `RUNTIME REPRODUCED`)**：
   - `native_support` / `bridge_support`: `NATIVE|CONFIG|PLUGIN|CUSTOM|UNSUPPORTED|UNKNOWN`
   - `evidence`: `DOCUMENTED|STATIC_VERIFIED|RUNTIME_VERIFIED|UNVERIFIED`
   - `observed_availability`: `AVAILABLE|UNAVAILABLE|UNKNOWN`
   - `admission_hint`: `ALLOWED|RESTRICTED|BLOCKED|PENDING`
   - 运行时 `normalize()` (`src/capabilities.ts:55-65`) 严格分离静态声明与外部独立输入：`observed_availability` 与 `admission_hint` 不会自动授予 `availability` 或 `admission`；非法枚举（如 `BAD_ENUM`）或重复/冲突决定均 fail-closed 为 `UNKNOWN`/`UNVERIFIED`/`BLOCKED`。
3. **版本与固定输入 (`STATIC VERIFIED`)**：锁定 `interface_version = "0.2.0-experimental.2"` 与 `input_sha = "ed637c00109c206803b13dba512c190bf22c820f"`。
4. **发现差异与缺口**：
   - **IFACE-F01 (`RUNTIME REPRODUCED` — Schema 与运行时不对齐)**: `native-capability-descriptor.schema.json:164-170` 对 `field_sources` 缺少 `"minItems": 1`，允许 `field_sources: []` 通过 Schema 校验；而 `src/capabilities.ts:49` 要求 `row.field_sources.length > 0`，实际调用 `normalize()` 返回 `admission: "BLOCKED"`, `limits: ["INVALID_DESCRIPTOR"]` (`V06_runtime_probes.capability_empty_field_sources_normalized`)。
   - **IFACE-F02 (`RUNTIME REPRODUCED` — 空白字符串未拦截)**: Schema `minLength: 1` 与 `src/capabilities.ts:19` (`nonempty`) 均允许纯空格字符串（例如 `provider_id: "   "`）通过并产生 `support: "NATIVE"`。
   - **IFACE-F03 (`STATIC FINDING` — M02 宿主元数据字段缺口)**: 顶层仅含 `environment: string` 与 `compatibility: string`，缺少机器可读的宿主 OS 版本（对应 `WF5-BR-R09` 门禁需要核验 Windows 版本）、实际 Runtime/SDK 版本及观测时间戳，M02 若不补充将只能塞入自由文本 `limits` 或 `source_ref`。

---

### 3.2 `native-event-envelope.schema.json` 与 `src/events.ts` / `src/bridge.ts#consume`

1. **未知值与可空字段表达 (`STATIC VERIFIED`)**：
   - `native_event_id`、`native_sequence`、`runtime_epoch`、`execution_instance_id`、`session_id`、`message_id`、`turn_id`、`binding` 均支持 `null`，`semantics` 包含 `UNKNOWN`，`identity_correlation` 支持 `MATCHED|UNKNOWN|CONFLICT`。这符合 `HANDOFF-M02-M03.md` 关于原生标识缺失时不猜测的原则。
2. **发现差异与严重缺口**：
   - **IFACE-F04 (`RUNTIME REPRODUCED` + `STATIC FINDING` — 可信冲突来源无法表达且被静默丢弃，与 `BR-REV-F02` 耦合)**:
     - Schema 允许 `identity_correlation: "CONFLICT"`，但没有任何字段区分该冲突判定究竟来自**受信任的 Adapter/控制边界**还是**未认证外部调用者**（见 `BR-REV-F02`）。
     - 运行时 `eventUsable()` (`src/events.ts:14`) 只允许 `identity_correlation === 'MATCHED'`，导致合法 Schema 事件在 `consume()` 中被一律归类为 `HISTORY_UNCORRELATED`，不阻断释放。
   - **IFACE-F05 (`RUNTIME REPRODUCED` — 标识符字符集/长度 Schema-vs-Runtime 严重漂移)**:
     - Schema (`lines 12-56, 121-127, 167-170`) 对 `native_event_id`、`runtime_epoch`、`execution_instance_id`、`evidence_refs[*]`、`binding.dispatch_id` 仅要求 `minLength: 1`；
     - 运行时 `eventUsable()` (`src/events.ts:15-19`) 使用 `id()` (`src/model.ts:18`: `/^[\w./:+-]{1,128}$/`)。真实厂商事件 ID 常包含 `@`、空格、`#`、`=` 或超过 128 字符，实际运行探针证明 `native_event_id: "vendor@evt 1"` 与 129 字符 ID 均通过 Schema 校验却被运行时静默丢入 `HISTORY_UNCORRELATED`。
   - **IFACE-F06 (`RUNTIME REPRODUCED` — `evidence_refs: []` 漂移)**:
     - `native-event-envelope.schema.json:121-127` 缺少 `"minItems": 1`，允许空数组 `[]` 通过 Schema；而 `src/events.ts:19` 要求 `e.evidence_refs.length > 0`，探针证明 `evidence_refs: []` 被 `consume()` 丢为 `HISTORY_UNCORRELATED`。
   - **IFACE-F07 (`STATIC FINDING` — 运行时忽略多项 Schema 强约束)**:
     - Schema 在顶层、lineage 项与 `binding` 均声明 `"additionalProperties": false`，并要求 `lineage` 每项有 `kind`/`id`、`raw_status` 存在、`session_id`/`message_id`/`turn_id` 为 `string|null`；而 `eventUsable()` (`src/events.ts:13-20`) 完全不检查 `lineage` 内容、`session_id`/`message_id`/`turn_id` 类型、`raw_status` 或多余属性。
   - **IFACE-F08 (`STATIC FINDING` — M03 进程树/下游停机观测无法用 Envelope 表达)**:
     - `HANDOFF-M02-M03.md` L11 写明“M03 后续材料可按 Envelope 交付原生事件、关联失败、启动回执丢失和**进程树/下游观察**”；但 `native-event-envelope.schema.json` 中完全没有任何字段承载 `StopProof` / 六维 `scopes`（`instance`, `process_tree`, `background_jobs`, `child_agents`, `remote_runs`, `other_writers`）或启动回执丢失的对账状态。
   - **IFACE-F09 (`STATIC FINDING` — 缺少 `input_sha` 固定输入锚定)**: 与 `native-capability-descriptor.schema.json` 不同，本 Schema 未包含 `input_sha` 字段。

---

### 3.3 `native-adapter-fixture.schema.json` 与 `example-fixture.json`

1. **结构验证与职责分离 (`STATIC VERIFIED`)**：
   - `example-fixture.json` 经 `D08-validate-interfaces.py` 校验 **0 错误**（符合 `native-adapter-fixture.schema.json`）。
   - 结构上清晰分离了原生输入 (`native_inputs`)、故障注入 (`injected_faults`)、独立观测 (`observations`)、未知项 (`unknowns`) 与正式断言引用 (`formal_assertion_refs`，在 `example-fixture.json` 中指向 `test/b2.test.ts#B2-T03` 等独立测试文件)。
2. **发现差异与缺口**：
   - **IFACE-F10 (`STATIC FINDING` — 无任何运行时载荷校验器)**: 全仓库 `src/*.ts` 与 `test/*.ts` 中仅 `test/b2.test.ts:463-467` 读取该 Schema 的 `$id` 与 `interface_version` 枚举；既无加载/校验 `native-adapter-fixture` 的运行时代码，也未在测试中实际校验 `example-fixture.json`。
   - **IFACE-F11 (`STATIC FINDING` — `observations.source` 枚举锁死为合成测试名称)**: `native-adapter-fixture.schema.json:76-82` 将 `observations[].source` 限定为 `["RUNTIME_LEDGER", "CORE_FIXTURE", "CHECKPOINT_READER"]`，无法在不改 Schema 的情况下表达真实宿主观测来源（如 `HOST_OS_PROCESS_TREE`、`DSH_RUNTIME_LOG`、`ADAPTER_HTTP_TRACE`），且缺少 `observed_at` 时间戳、数组 `minItems` 约束与 `input_sha` 锚定。
