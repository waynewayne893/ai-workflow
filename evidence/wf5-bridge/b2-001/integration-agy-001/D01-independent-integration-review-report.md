# D01 — Independent Static Integration Review Report (`WF5-BR-B2-INTEGRATION-AGY-001`)

> **Formal Independent Review Decision: ``REQUEST CHANGES``**
> **Stop Point: `READY FOR HUMAN INTEGRATION ACCEPTANCE REVIEW`**
> **Authorization**: `WF5-BR-B2-INTEGRATION-AGY-HAR-001` (`R2`) · **Task ID**: `waynewayne893/ai-workflow#5`
> **Candidate Commit**: `7dee54ff4b84439b08dc3c89699f862cef24a15c` (`experiment/wf5-bridge-b2-integration-001`) · **Tree**: `b6cf82d1af4c678e3115e4a3e5ac6f281429363d`

---

## 1. 裁决依据与核心发现摘要

虽然候选提交的制品完整性、两轮 88/88 合成基线复现与原 67 项语义保持均符合形式要求，但独立边界测试（[D07](D07-boundary-tests/D07-boundary-tests-report.md)）在候选工程中实证复现了 **4 项未解决缺陷（含 2 项 P0 核心不变量违例与 2 项新集成代码缺陷）**。遵照审查纪律：**不得以 `88/88` 自测通过率抵消核心不变量缺陷**，因此正式裁决为 **`REQUEST CHANGES`**，明确阻断本次集成候选验收及任何后续 B3 推进。

---

## 2. 分维度独立审查结论

| Dimension | Deliverable | Independent Verdict | Key Findings |
| --- | --- | --- | --- |
| Integrity & Patch Verification | [D02](D02-integrity-and-patch-verification.md) · [JSON](D02-integrity-results.json) | **`PASS`** | 8 项固定 SHA/血缘、Tree `b6cf82d1...`、51 项新增文件（0 修改/删除）、140 项历史文件（含 3 份 `experimental.3` Schema 及 `docs/v5/shared-contract.md`）全匹配；`D12-source.patch` (`582b596b...`) 与 `SHA256SUMS` (`6f404de0...`, 50/50) 独立复算全一致；隔离重建 7/7 逐字节一致。 |
| Two-Round Reproduction | [D03](D03-reproduction/D03-repro-summary.md) | **`PASS WITH NOTES`** | Node `v22.23.5` 两轮独立隔离复现均退出码 `0`、`88/88 ok`、`0` stderr。**Notes**：环境无 `tsc`，完整类型检查 **`UNVERIFIED`** (`INT-R04`)；88/88 自测未覆盖 D07 缺陷路径。 |
| Original 67-Test Preservation | [D04](D04-original-67-test-preservation.md) · [JSON](D04-original-67-preservation.json) | **`PASS`** | FIX01 全 14 项测试与核心源码逐字节未改；两轮 67 项（42 B2 + 25 FIX01）全部名称、计数（`61/53/53/113/9/1`）、详情、决策与历史 `fix01/test-results.json`、`agy-002`、`original-42.tap` 均 **0 差异**。 |
| Capability & Native Event Mapping | [D05](D05-capability-and-native-event-mapping-review.md) · [JSON](D05-upstream-protocol-verification.json) | **`REQUEST CHANGES`** | 11 项能力静态分离及上游 `9c2670d3...` 12 份源码（8 RPC + 6 通知 + 2 宿主请求）核对通过；但实证 **`DEFECT-3`**（J05 窗口过滤丢弃未来生效 `BLOCKED` 撤销、无来源独立性校验、`UNAVAILABLE` 未阻断 `ALLOWED`）与 **`DEFECT-4`**（无 Session Wire 消息绕过 `expected_session_id`）。 |
| Fixture & Schema Verification | [D06](D06-fixture-and-schema-verification.md) · [JSON](D06-schema-verification.json) | **`PASS WITH NOTES`** | 通用 `jsonschema 4.26.0` (`Draft202012Validator`) 全量通过 3 份元 Schema、16 项原 M03 Fixture、34 份衍生 Envelope（25 M03 + 8 M02 + 1 退出）及 `dshDescriptor`；再生 `D04-fixtures.json` (`d3a7f154...`) 逐字节一致。**Notes**：`fx06` obs-2 在 `inputs.json` 重复 obs-1 载荷；Schema 通过不等于控制语义正确。 |
| Independent Boundary Tests (B01–B12) | [D07](D07-boundary-tests/D07-boundary-tests-report.md) · [Raw](D07-boundary-tests/boundary-results.json) | **`REQUEST CHANGES`** | 12 项独立反例完整复现 **`DEFECT-1`** 与 **`DEFECT-2`**（跨来源矛盾终态在 6 对组合及多时序下错误释放 `RELEASED` 并允许非法后继 `instance-2` 启动，违反 `WF5-INV-009` / `WF5-INV-015`）以及 **`DEFECT-3`**、**`DEFECT-4`**。 |
| M01/M02/M03 Traceability Matrix | [D08](D08-m01-m02-m03-remediation-matrix.md) | **`PARTIAL`** | 重建 M03-F01–F04 原始含义映射并记录 `INT-R03` 编号差异；`M02-F03`、`M03-F02`、`M03-F04` 仍受开放缺陷阻塞；`M01-D03` (`INT-R01`)、`G0-018` (`INT-R02`) 与 `tsc` (`INT-R04`) 保持 `UNVERIFIED/PARTIAL`。 |
| Core Compatibility & Gates | [D09](D09-core-compatibility-and-remaining-risks.md) | **`PARTIAL`** | Core `04ec695f...` 独立审查保持 `REQUEST CHANGES`；`INT-T`/`INT-U` 不关闭 Bridge/Core 跨来源缺陷；Shared Contract `0.3.0-draft / NOT FROZEN` 未动；所有历史门禁保持原状。 |

---

## 3. 须修复缺陷清单（未修改候选源码，仅提交修订建议）

1. **`DEFECT-1` [P0 · 违反 `WF5-INV-009`, `WF5-INV-015`]**：`src/bridge.ts:180, 267-280` & `src/core.ts:54-65`。
   - *最小修复建议*：在 `Bridge.releaseEvidence()` 提交前强制实时对比 `row.execution` / `row.terminals` 与 `runtime.reconcile(t)`（及 `journal.events` 中所有当前可信终态）；在 `SyntheticCore.decideRelease()` 中显式校验证据终态 `e.execution === independent.instance.execution`（或对不一致置 `conflict=true` 并拒绝释放）。
2. **`DEFECT-2` [P0 · 违反 `WF5-INV-009`, `WF5-INV-015`]**：`src/bridge.ts:295-305, 168-185`。
   - *最小修复建议*：在 `Bridge.recordMatch()` / `reconcile()` 建立实例绑定时，同时扫描 `journal.events` 中所有未阻断的已验源且匹配当前 `(dispatch_id, binding, instance.id, instance.epoch)` 的历史终态事件；若存在与 `instance.execution` 或当前投影矛盾的终态，立即置 `conflict=true` 并拒绝释放。
3. **`DEFECT-3` [P1 · `WF5-INV-012` / J05]**：`src/dsh/capabilities.ts:46-50` & `src/capabilities.ts:40-50`。
   - *最小修复建议*：允许 `observed_at <= valid_from <= now < valid_until`（使预签发撤销按生效窗口生效）；强制 `evidence_ref`、`decision_ref` 与 `descriptor.source_ref` 互异且可追溯独立来源；当 `availability === 'UNAVAILABLE'` 时禁止输出 `admission === 'ALLOWED'`；将 `dshDescriptor` 冻结并在 `Bridge.guard()` 接入能力准入检查。
4. **`DEFECT-4` [P1 · J02 绑定边界]**：`src/dsh/events.ts:240-241`。
   - *最小修复建议*：当 `association.expected_session_id !== null` 时，要求 `!facts.session` 情况（无 Session Wire 消息）**不得**静默匹配，而应拒绝绑定（保持 `identity_correlation: 'UNKNOWN'`, `binding: null`）。

---

## 4. Resource, DB-02 & Stop Point

- 合规详情与完整工件清单见 [D10-resource-compliance.md](D10-resource-compliance.md) · [D10-db02-review-receipt.json](D10-db02-review-receipt.json) · [D11-SHA256SUMS](D11-SHA256SUMS)。
- DB-02：`execution = succeeded` · `review = failed` · `acceptance = pending`。
- 停止点：**`READY FOR HUMAN INTEGRATION ACCEPTANCE REVIEW`**（等待 Human 裁决，未启动任何 FIX 修订或 B3 后续任务）。
