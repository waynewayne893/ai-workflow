# D01 — WF5-BR-B2-AGY-002 Independent Engineering Regression Report

- **Authorization**: `WF5-BR-B2-AGY-002-HAR-001` (`R2 — Isolated Software Engineering Verification`)
- **Repository / Issue**: `waynewayne893/ai-workflow` · [Issue #5](https://github.com/waynewayne893/ai-workflow/issues/5)
- **Original Candidate**: `c5ba2401d38fa6d07d80ed595b6de22bb701c595`
- **AGY-001 Review**: `58623dc4ccd4a0b650d24a71e22307e229d9aafe`
- **FIX01 Candidate**: `06eb9ce04e0aac9499aee8243e4235a40f9ec87d` (branch `fix/wf5-bridge-b2-fix01`, tree `c8fcb5d06f4794f607abce871e9cafb1781560a1`)
- **FIX01 Patch SHA-256**: `0d28a85bcfc417a1598ed8fbdd5a2626dfe2eff895b06e24494fbee15d11fb3a`
- **Interface Version / Shared Contract**: `0.2.0-experimental.3` · `0.3.0-draft / NOT FROZEN`
- **Stop Point**: **`READY FOR HUMAN ACCEPTANCE REVIEW`** (`Human Acceptance = PENDING`)

---

## 1. Final Judgments

| 审查维度 | 裁决 | 核心依据 |
| --- | --- | --- |
| **FIX01 Integrity & Patch Consistency** | **`PASS`** | Commit/Parent (`c5ba2401`)/Tree 完全匹配；44 个变更文件严格限定于 `experiments/wf5-bridge-b2/` (17) 与 `evidence/wf5-bridge/b2-001/fix01/` (27)，正式文档与历史 `b2-001` 证据 0 改动；`fix01/SHA256SUMS` 49/49 OK；补丁 SHA-256 匹配且基于 `c5ba2401` 干净应用后 23 个实验目录文件 100% 逐字节/权限模式一致。 |
| **Original 42-Test Semantic Preservation** | **`PASS`** | 原 42 项 `B2-T01`–`T19` 用例名称、计数（35 请求 / 27 实例 / 27 副作用 / 86 阻断 / 8 恢复 / 15 活动和 / 峰 1 / T15 `[71,72,72]`）及 `details` 100% 保持；`test/b2.test.ts` 仅增补 `trustCandidate()` 与 `, x.source` fixture 参数，未弱化任何断言；`decisions` 差异均为审计强化（`trust_ref`、`AUTHORIZATION_BOUNDARY`、绑定 `dispatch` 的 `BLOCKED`）。 |
| **Two-Round 67-Test Reproduction** | **`PASS WITH NOTES`** | 隔离环境两轮执行全部 **67 PASS / 0 FAIL**（exit=0，stderr=0 字节，源码 23 文件零篡改），两轮结果完全一致，且与 FIX01 `test-results.json` 的全部 67 个 `counters`/`details`/`decisions` 0 差异（61 请求 / 53 实例 / 113 阻断 / 9 恢复 / 19 活动和 / 峰 1）。备注：隔离环境预装 Node 为 `v22.23.5`（非 `v24.22.3`），且未安装 `tsc` 执行完整静态类型检查。 |
| **F01–F03 Remediation & Normal Execution** | **`PASS WITH NOTES`** | 在隔离目录独立编写并运行 7 组边界/对抗测试（7/7 PASS，exit=0，stderr=0）：在 Mock 范围独立证实 `BR-REV-F01`、`BR-REV-F02`、`BR-REV-F03` 及 `AUDIT-F01` 已修复，且合法正常执行与补丁/提交双路径接续均正常通过。注：原 AGY-001 10/10 仅复现旧缺陷，不构成修复证明；生产级跨宿主鉴权/存储签名/TOCTOU 仍超出 Mock 范围。 |
| **Experimental Interfaces (`0.2.0-experimental.3`)** | **`PASS WITH NOTES`** | 自研 Python stdlib Draft 2020-12 校验器与 Node `src/interfaces.ts` 在 28 组测试向量（含 `example-fixture.json`）达到 **28/28 (100%) 一致**，全部 3 份 Schema 锁定 `0.2.0-experimental.3` 与 `input_sha`，覆盖 `IFACE-F01`–`IFACE-F11` 并拒绝 `0.2.0-experimental.2` 及非 JSON 值。备注：外部 `Observation`/`Decision` 参数自身不含独立新鲜度校验。 |
| **F04 Authorization Evidence Index** | **`PASS WITH NOTES`** | `fix01/D09-authorization-index.md` 如实记录 `HAR-002` SHA-256 与路径映射，明确声明远端独立回查不可用，未伪造证据；`HAR-002-offline-input.txt` 原文在 GitHub 仍 **`UNVERIFIED`**。 |
| **M02 / M03 Readiness** | **`PASS WITH NOTES`** | **M02 (`PASS WITH NOTES`)**：仅限另获授权后开展只读静态能力盘点；**M03 (`PASS WITH NOTES`)**：实验接口与 Mock 内核已解除 AGY-001 阻塞并支持进入下一阶段联审与准备，真实宿主实现仍受全部历史门禁约束。 |
| **Final Judgment (Overall Regression)** | **`PASS WITH NOTES`** | FIX01 在离线 Mock 边界内已全面解决 AGY-001 提出的工程安全与接口对齐阻塞项，原 42 项语义保持完整且 67 项两轮可复现；保留以下限定范围说明：`BR-REV-F04` 原件 GitHub 不可直读（`UNVERIFIED`）、`HIST-F01` 中间版本源码 `UNVERIFIED`、Node `v22.23.5` 与缺 `tsc` 静态类型检查、以及 Mock-only 验证边界（不代表真实 DSH Runtime、分布式原子性或生产准入）。 |

---

## 2. 十项核验要求对照表

| 核验要求 | 实测结果 | 交付证据 |
| --- | --- | --- |
| 1. FIX01 Commit/Parent/Tree 与 44 个变更文件范围 | 精确 44 项（`experiments/wf5-bridge-b2/` 17 项，`fix01/` 27 项），范围外 0 变更 | [D02 MD](./D02-integrity-verification.md) · [D02 JSON](./D02-integrity-verification.json) |
| 2. 复算 FIX01 全部 49 项 SHA-256 | `sha256sum -c fix01/SHA256SUMS` 49/49 OK；同步复核 `baseline-hashes.txt` (46 OK)、`agy-hashes.txt` (30 OK)、`AGY-001 D11` (30/30 OK) | [D02 MD](./D02-integrity-verification.md) |
| 3. 补丁与候选源码一致 | 补丁 SHA-256 `0d28a85b...` 匹配；隔离应用后 23 文件 100% 逐字节与模式一致 (`diff -ruN` rc=0) | [D02 MD](./D02-integrity-verification.md) |
| 4. 原有 42 项测试验收语义保持 | 42/42 名称、计数与 `details` 完全保持，0 断言弱化；`decisions` 仅增安全审计信息 | [D04 Preservation JSON](./D04-original-42-preservation.json) |
| 5. 两独立目录运行完整 67 项测试 | Round 1 & Round 2 均 **67 PASS / 0 FAIL**，exit=0，stderr=0，两轮与 FIX01 `test-results.json` 0 差异 | [D03 Summary](./D03-repro-logs/D03-repro-summary.md) · [D04 Results JSON](./D04-independent-test-results.json) |
| 6. 独立复核 F01/F02/F03 解决情况 | 独立隔离边界测试 7/7 PASS，涵盖 AGY-001 原攻击路径及更深边界，均在 Mock 范围确认已修复 | [D05 Matrix](./D05-f01-f04-remediation-matrix.md) · [boundary-regression.test.ts](./D05-independent-boundary-tests/boundary-regression.test.ts) |
| 7. 检查合法接续与正常执行有效性 | 补丁版（含 `reopen()`）、固定提交版接续及 `t2` 正常执行→停止→释放→接续全部通过 | [D05 Matrix](./D05-f01-f04-remediation-matrix.md) · [boundary-evidence.json](./D05-independent-boundary-tests/boundary-evidence.json) |
| 8. 三个实验接口与实际校验行为一致 | Python stdlib 子集校验器与 Node `src/interfaces.ts` 28/28 (100%) 一致，覆盖 `IFACE-F01`–`F11` | [D06 Interface Report](./D06-interface-compatibility-review.md) · [D06 Validator](./D06-validate-interfaces-v3.py) · [D06 JSON](./D06-interface-check-results.json) |
| 9. F04 授权证据索引及原件回查限制 | `fix01/D09-authorization-index.md` 索引准确；`HAR-002` 原件在 GitHub 树仍缺失（原文 `UNVERIFIED`） | [f04-fix01-check.json](./D05-independent-boundary-tests/f04-fix01-check.json) · [D05 Matrix](./D05-f01-f04-remediation-matrix.md) |
| 10. M02、M03 接口准入建议 | M02 `PASS WITH NOTES`（只读静态盘点）；M03 `PASS WITH NOTES`（Mock/接口解除阻塞待联审与单独授权） | [D07 M02/M03 Readiness](./D07-m02-m03-readiness.md) |

---

## 3. 安全边界、资源合规与停止点

- **DB-02 / 合规 / 清单**：[D08 DB-02 Receipt](./D08-db02-review-receipt.json) · [D08 Compliance](./D08-resource-compliance.md) · [D09-SHA256SUMS](./D09-SHA256SUMS)
- **限制遵守**：零依赖安装、零凭据新增、零外部模型 API、零子 Agent、零 PR/合并、零真实 Runtime；`billing = UNKNOWN`。
- **历史门禁保留**：`DSH-M02/M03 NOT AUTHORIZED`、`P1-DSH-APPROVAL OPEN`、`WF5-BR-R09 OPEN`、`DSH Engineering Write / E05-D BLOCKED`、`E04-C DEFERRED`、`G0-003-B NOT AUTHORIZED`、`Shared Contract 0.3.0-draft NOT FROZEN`、`Human Acceptance PENDING`。
- **Stop Point**：**`READY FOR HUMAN ACCEPTANCE REVIEW`**。
