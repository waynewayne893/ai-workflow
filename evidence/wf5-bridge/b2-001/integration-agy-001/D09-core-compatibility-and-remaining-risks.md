# D09 — Core Compatibility and Remaining Risks (`WF5-BR-B2-INTEGRATION-AGY-001`)

> **Dimension Verdict: `PARTIAL / BLOCKED FOR FREEZE`**

---

## 1. Bridge `INT-T` 与 `INT-U` 实际保障范围与边界核验

1. **`INT-T` 实际保障范围（不能关闭跨来源矛盾终态缺陷）**：
   - `INT-T` 仅覆盖单一狭窄时序：`start()` -> `consume(RUNNING@8)` -> `consume(FAILED@3)`（此时 `row.instance !== null` 且尚未调用 `reconcile()`）-> Ledger `SUCCEEDED` -> `reconcile()` -> 命中 `RECONCILIATION_CONFLICT`。
   - 独立边界测试 [B03/B04/B05](D07-boundary-tests/D07-boundary-tests-report.md) 证明 Bridge 自身仍在两条通用时序路径上**违反 `WF5-INV-009` 与 `WF5-INV-015`**：
     - **`DEFECT-1`**：一旦 `reconcile()` 在 `RUNNING` 阶段先置 `row.reconciled = true`，后续 Event 终态 `T1` 与 Ledger 终态 `T2` 发生跨来源矛盾时，`Bridge.releaseEvidence()` 与 `SyntheticCore.decideRelease()` 均不校验两端终态一致，直接错误释放 (`RELEASED`) 并启动后继 `instance-2`。
     - **`DEFECT-2`**：`launch: 'response-lost'` 使 `row.instance === null` 时，提前到达的可信 `MATCHED` 终态事件被 `Bridge.consume()` 归类为 `HISTORY_STALE` 而不入 `row.terminals`，后续 `reconcile()` 与释放均漏检该已归档终态，同样错误释放 (`RELEASED`) 并启动后继 `instance-2`。
2. **`INT-U` 实际保障范围与 `J03` 候选边界**：
   - `INT-U` 证明：当 Ledger 六域中 `remote_runs` 翻转为 `UNKNOWN` 后，`SyntheticCore.decideRelease()`（`src/core.ts:63`）在裁决释放时直接实时调用 `runtime.verify_stop()`，从而阻断释放。
   - **但 [B07](D07-boundary-tests/boundary-results.json) 揭示了两层限制**：
     1. `Bridge.releaseEvidence()`（`src/bridge.ts:267-280`）在未重新调用 `bridge.verify_stop()` 前，会继续提交**过时的 `STOP_CONFIRMED` 非空证据**并写入 `RELEASE_EVIDENCE_SUBMITTED`；真实跨进程/跨宿主部署中 Core 往往无法同步直连底层 Runtime，必须由 Bridge 提交新鲜证明或由 Core 验证证据鲜活度与撤销状态。
     2. **J03 候选边界**：当存在当前可核查反证（任意域 `UNKNOWN`/`ACTIVE` 或 `epoch` 失配）时必须阻断释放；若未来需要区分“当前失效”与“已销毁瞬态宿主上经权威不可变签发的不可逆历史停止证明”，必须由联合协议 `J03` 明确撤销策略与不可变存证模型。

---

## 2. Core 独立审查状态与联合协议约束

- **Core 独立审查 (`04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a`)**：`evidence/wf5-core/g0-003-a/agy-001/D09-independent-review-decision.md` 的裁决仍为 **`REQUEST CHANGES`**（Core FIX01 `atomic_state.py:387-404` `_record_run()` 未交叉核对 `event_receipt` 中的矛盾终态）。**Bridge `INT-T` 与本次 Bridge 集成测试绝不关闭或豁免 Core 的跨来源终态缺陷；本次亦未修改 Core 任何代码。**
- **协议与契约状态**：
  - `docs/v5/shared-contract.md` 保持 `0.3.0-draft / NOT FROZEN`（SHA-256 `d5bb20fc9dfc142183707582ac223fbdebfee5685862ef48eaacc03a4fa45d8e`）。
  - 正式 `WF5-INV-001`–`WF5-INV-018` 未修改。
  - `J01–J06`、`F01–F04`、`AT-01–AT-06` 仍为联合协议候选，不得冻结或视为已完成验收。
  - **Core 保持全局认领（Claim）与释放（Release）权威；Standalone Authority 不实施。**

---

## 3. Historical Gates Status (Unchanged)

| Gate / Item | Current Status |
| --- | --- |
| `P1-DSH-APPROVAL` | `OPEN` |
| `WF5-BR-R09` | `OPEN` |
| `WF5-G0-001-R3-DEVIATION-001` | `OPEN` |
| `DSH Engineering Write / E05-D` | `BLOCKED` |
| `E04-C` | `DEFERRED` |
| `CAP-C04` | `DEFERRED / NON-BLOCKING` |
| `G0-003-B` | `NOT AUTHORIZED` |
| `Shared Contract` | `0.3.0-draft / NOT FROZEN` |
| `B3 Real Runtime / Production Deployment` | `BLOCKED` |
