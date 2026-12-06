# D06 — Independent Fixture and Schema Verification (`WF5-BR-B2-INTEGRATION-AGY-001`)

> **Dimension Verdict: `PASS WITH NOTES`**
> 依据：[verify_fixtures_and_schemas.py](scripts/verify_fixtures_and_schemas.py) · [D06-schema-verification.json](D06-schema-verification.json)

---

## 1. Universal Draft 2020-12 Engine & Full Scope Coverage

本次审查未使用任何子集解析器替代通用引擎，而是直接调用系统预装的通用 JSON Schema Draft 2020-12 引擎 `/opt/pipx/venvs/check-jsonschema/bin/python`（`jsonschema 4.26.0`, `Draft202012Validator`）：

1. **三份 `0.2.0-experimental.3` 元 Schema 校验 (`Draft202012Validator.check_schema`)**:
   - `native-adapter-fixture.schema.json`: **VALID**
   - `native-event-envelope.schema.json`: **VALID**
   - `native-capability-descriptor.schema.json`: **VALID**（补齐了 Codex `D04-validate-schemas.py` 未显式调用通用引擎校验 Descriptor Schema 的缺口）
2. **实例全量校验与非空真值验证（负向探针）**:
   - 原 M03 固定 Fixture（`m03-001/D02..D05*.json`）: **16 / 16 PASS**，`CONTROL_DECISION` 数量为 **0**。
   - M03 衍生观测 Envelope: **25 / 25 PASS**。
   - M02 衍生样例 Envelope: **8 / 8 PASS**。
   - M02 附加 `PROCESS_EXIT_OBSERVED` Envelope: **1 / 1 PASS**（Envelope 总计 **34 / 34 PASS**）。
   - `dshDescriptor` / `D02-capability-descriptor.json#/descriptor`: **1 / 1 PASS**（与 `src/dsh/capabilities.ts` 运行时导出深层一致）。
   - 负向探针（错误 `interface_version`、Envelope 额外未授权字段 `extra_forged_key`、Descriptor 缺失 `verify_stop`）均被 `Draft202012Validator` 明确拒绝（`ValidationError`），证明校验非空洞通过。
   - `src/interfaces.ts` 内建 Node 校验器仅支持 16 个 Schema 关键词子集（`$schema, $id, title, $defs, $ref, type, enum, pattern, minimum, maximum, minItems, items, anyOf, properties, required, additionalProperties`），不构成通用 Draft 2020-12 引擎。

---

## 2. Deterministic Regeneration & Provenance Traceability

在独立隔离目录（`4b8b9222...` + `D12-source.patch`）运行 `node experiments/wf5-bridge-b2/test/dsh/generate.ts`：

- 再生输出字节与候选 [D04-fixtures.json](../../../../evidence/wf5-bridge/b2-001/integration-001/D04-fixtures.json) **100% 逐字节一致**（SHA-256 = `d3a7f15453edb61e5ee23024007cb8f28184cc1014a006b8c04d7599264fb224`）。
- 追溯核查：**25** 条 M03 观测全部具有唯一原 `evidence_ref`、`observed_at`、原 `source`（投影为 `fixture:m03:<source>`）及 `observation.kind = "SYNTHETIC"`；全部 16 项 M03 Fixture 与 8 项 M02 样例均完整保留非空原始 `unknowns` 数组。

---

## 3. Notes & Semantic Boundaries (`Schema PASS != Semantic Correctness`)

1. **`inputs.json` 中 `fx06` 的第二条观测重复首条作用域快照**：`fx06-process-tree-jobs-unknown` 与 `fx06-remote-other-writers` 在原始 M03 素材中有两条区分 `process_tree`/`background_jobs` 或 `remote_runs`/`other_writers` 的自然语言观测，但 [inputs.json](../../../../experiments/wf5-bridge-b2/test/dsh/inputs.json) 为两者的 `observations[0]` 与 `observations[1]` 提供了完全相同的 `STOP_SCOPE_OBSERVATION` JSON 载荷（均保留 `UNKNOWN`/`ACTIVE` 语义，未产生假阳性 `STOP_CONFIRMED`，但细节还原度有限）。
2. **`fx04-trusted-binding-conflict` 单绑定载荷限制**：原 M03 素材描述“dispatch A 与 dispatch B 同时引用同一 `sessionId`”，`inputs.json` 映射为单个 Envelope 附带 `association.correlation = "CONFLICT"`，而 `native-event-envelope.schema.json` 的 `binding` 字段仅容纳单条 Dispatch 绑定，无法在单 Envelope 内同时结构化表达冲突双方的 Dispatch 身份。
3. **`fx03-conflicting-terminal` 使用合成注入绑定**：`fixtures.ts` 为两条 `MOCK_EXECUTION` 注入了 `task()` 与 `instance-1`（seq `10` 与 `7`），属合成测试上下文，而非从 M03 原文档中直接读取出的控制绑定。
4. **Schema 通过不等于控制语义正确**：JSON Schema 验证仅约束静态字段形状与基础枚举，无法捕获控制层跨来源状态不一致、无 Session 绑定绕过（`DEFECT-4`）或时效窗口过滤错误（`DEFECT-3`）。
