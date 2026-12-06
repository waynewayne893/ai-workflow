# D06 — 实验接口兼容性审查报告 (`0.2.0-experimental.3`)

- 校验工具: [D06-validate-interfaces-v3.py](./D06-validate-interfaces-v3.py)（Python 3.12 标准库 Draft 2020-12 子集校验器）+ Node.js `v22.23.5` 直接运行 `src/interfaces.ts` (`validateDescriptor`, `validateEnvelope`, `validateFixture`) 与 `src/capabilities.ts` (`normalize`)
- 结构化结果: [D06-interface-check-results.json](./D06-interface-check-results.json) 与 [boundary-evidence.json](./D05-independent-boundary-tests/boundary-evidence.json) (`V06_node_parity_probes`)

---

## 1. 校验器覆盖范围与跨引擎一致性

- 三份 Schema (`native-capability-descriptor.schema.json`, `native-event-envelope.schema.json`, `native-adapter-fixture.schema.json`) 使用的全部 JSON Schema 关键字均 **100% 落入** `src/interfaces.ts` 与 `D06-validate-interfaces-v3.py` 的共同支持子集 (`unsupported_keywords: []`)：
  `$schema`, `$id`, `title`, `$defs`, `$ref`, `type`, `enum`, `pattern`, `minimum`, `maximum`, `minItems`, `items`, `anyOf`, `properties`, `required`, `additionalProperties`。
- 构造 **28 项跨引擎对照向量**（覆盖合法结构、v2 拒绝、空数组、纯空格字符串、非法枚举、额外字段、非 JSON 原语、厂商复杂 ID、停机/启动观测字段等），Python 校验器与 Node `src/interfaces.ts` 实现 **28/28 (100%) 一致**。

---

## 2. AGY-001 提出接口缺口 (`IFACE-F01`–`IFACE-F11`) 逐项复核

| 接口文件 | 版本 & `input_sha` | AGY-001 缺口修复核查结果 | 状态 |
| --- | --- | --- | --- |
| `native-capability-descriptor.schema.json` + `src/capabilities.ts` | `0.2.0-experimental.3` · `ed637c00109c206803b13dba512c190bf22c820f` | 1. 保留 11 项逻辑操作与四维独立 (`normalize` 仍禁止自我升格)；<br>2. 新增顶层 `host_os` (`name`, `version: string\|null`)、`runtime_version`、`observed_at` (`IFACE-F03`)；<br>3. `field_sources` 补充 `minItems: 1` (`IFACE-F01`)；<br>4. 字符串统一加 `pattern: "\\S"` 且 `capabilities.ts:20` 改用 `/\S/u.test()` 拒绝纯空格 (`IFACE-F02`)；<br>5. `normalize()` 直接调用 `validateDescriptor()` 作为唯一结构门禁 (`src/capabilities.ts:28`)。 | **ALIGNED & RESOLVED** |
| `native-event-envelope.schema.json` + `src/events.ts` + `src/bridge.ts` | `0.2.0-experimental.3` · `ed637c00109c206803b13dba512c190bf22c820f` | 1. 补充 `input_sha`、`host_os`、`runtime_version`、`observed_at` (`IFACE-F09`)；<br>2. `native_event_id` 改为 `pattern: "\\S"`（允许厂商 `@`/空格/Unicode/>128 字符 ID），而 `binding` 内部 ID 保持严格规范正则 `^[A-Za-z0-9_./:+-]{1,128}(?![\s\S])` (`IFACE-F05`)；<br>3. `evidence_refs` 补充 `minItems: 1` (`IFACE-F06`)；<br>4. `eventUsable()` 直接调用 `validateEnvelope()` 强制执行全量 Schema 校验，不再忽略 `lineage`/`raw_status`/`additionalProperties` (`IFACE-F07`)；<br>5. 新增必填 `observation: {kind: 'SYNTHETIC'\|'NATIVE', source_ref}` 并由进程内 `EventSources` 注册句柄验真 (`IFACE-F04`)；<br>6. 新增可空 `launch_observation` 与 `stop_observation`（六维 `scopes` + 非空 `evidence_refs`），且在测试与回归中验证该原生字段不会越权授予 `STOP_CONFIRMED` (`IFACE-F08`)。 | **ALIGNED & RESOLVED (in Mock scope)** |
| `native-adapter-fixture.schema.json` + `example-fixture.json` + `src/interfaces.ts` | `0.2.0-experimental.3` · `ed637c00109c206803b13dba512c190bf22c820f` | 1. 补充 `input_sha`、`host_os`、`runtime_version`、`observed_at` (`IFACE-F09`)；<br>2. `native_inputs`、`observations`、`formal_assertion_refs` 均有 `minItems: 1`；<br>3. `observations` 拆分为 `SYNTHETIC`\|`NATIVE`（禁止带 `decision_ref`）与 `CONTROL_DECISION`（强制带 `decision_ref`），`source` 放宽为非空白任意可溯源字符串 (`IFACE-F11`)；<br>4. `src/interfaces.ts#validateFixture` 与 `FIX01-D03` 实测校验 `example-fixture.json` (`IFACE-F10`)。 | **ALIGNED & RESOLVED** |

---

## 3. 版本兼容与残余非阻塞工程备注

1. **严格版本隔离 (Fail-Closed)**: `0.2.0-experimental.2` 载荷在全部三个校验器与 `normalize()`/`consume()` 中均被直接拒绝（`validateDescriptor/Envelope/Fixture` 返回 `false`，`normalize` 返回全 `BLOCKED`，`consume` 归入 `HISTORY_UNCORRELATED`），符合 `INTERFACE-COMPATIBILITY.md` 不自动升级的原则。
2. **非 JSON JS 值拦截**: Node 探针确认 `src/interfaces.ts#jsonValue` 可准确拒绝 `NaN`、`undefined`、`Symbol` 及循环引用对象，防止非法 `raw_status` 破坏 Journal JSON 序列化。
3. **非阻塞残余工程边界**（供后续联审参考，不构成 FIX01 Mock 缺陷）：
   - `capabilities.ts` 的外部 `Observation`/`Decision` 参数不校核其独立的 `observed_at` 时效或 `host_os`（仅做操作/适配器/环境匹配及 `nonempty` 校验）；
   - `EventSources` 是进程内 Mock 信任句柄机制，真实跨宿主适配器仍需传输层/控制层鉴权与重放保护（与 `D12-core-coordination.md` 一致）。
