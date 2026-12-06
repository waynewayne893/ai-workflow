# D00 — WF5-CORE-G0-003-A-AGY-001 独立工程回归与安全审查总报告

- **Authorization**: `WF5-DEC-20261206-002` (`APPROVED / ACTIVE`, `R2 — SCOPED ISOLATED ENGINEERING VERIFICATION`)
- **Corresponding Review / Strategic Decision**: `WF5-CORE-G0-003-A-REVIEW-002` · `WF5-DEC-20261206-001`
- **Repository**: `waynewayne893/ai-workflow` (Read-Only Verified; Formal `main`: `ed637c00109c206803b13dba512c190bf22c820f`)
- **Reviewed Candidate**: `523cd95a70ef00165f8b64bdb55cb17209cfdf95` (`feat/wf5-g0-003-atomic-state-mock`, Tree `c6141790197b2203027af29fa310832a2d0677a0`)
- **Original Baseline Candidate**: `08b06e14ec479602802759de6d358e0125d01dc6` (Tree `1bb3b79b0efd2bdbbaedf8002beee88dde209418`)
- **Shared Contract**: `0.3.0-draft / NOT FROZEN` (`docs/v5/shared-contract.md` blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8`)
- **Overall Review Verdict**: **`REQUEST CHANGES`**
- **DB-02 Status**: `execution = succeeded` · `review = failed` (`REQUEST CHANGES`) · `acceptance = pending`
- **Stop Point**: **`REQUEST CHANGES`**（停止交付后续推进；等待 ChatGPT 战略复核与 Human 决策）

---

## 1. 执行摘要

Antigravity 独立验证节点对 `G0-003-A-FIX01` (`523cd95a70ef00165f8b64bdb55cb17209cfdf95`) 完成了全量制品完整性核验、AST 级原测试保持审查、两轮独立 50 项测试复现以及 28 组独立反例与行为刻画测试。

**核心发现**：
1. **代码与自带测试稳定性符合申报，但存在关键跨源漏洞**：FIX01 的文件完整性（4 份清单 100% 匹配、`FIX01.patch` 10/10 逐字节等价）、原 32 项测试语义保持（0 行修改、AST 100% 等价、双负向对照持续触发预期缺陷）及两轮 50 项测试复现（两轮均 `50/50 ok`、`35 Fake calls / 31 instances`）均被独立确认。
2. **独立实证确认 D05 跨来源终态矛盾导致错误释放与错误接管（Blocking Defect）**：
   - 在 `D05-02`（ChatGPT 静态反例候选：`RUNNING@5` → 低序号 `Event(3, FAILED)` 写入 `event_receipt` 并被 `IGNORED` → `Runtime Observation` 返回 `SUCCEEDED` + `STOP_CONFIRMED`）、以及 `D05-03`（`SUCCEEDED@3` vs `Runtime FAILED`）和 `D05-04`（`CANCELLED@3` vs `Runtime SUCCEEDED`）中，**实测三例均发生**：
     - `AtomicState._record_run()`（`atomic_state.py:387-404`）仅检查 `row["execution"] in TERMINAL`，**完全未对 `event_receipt` 内同绑定的保留历史终态做互斥校验**；
     - `intent.execution` 被覆盖为单一终态且 `blocked` 保持 `0`；
     - **`core.release()` 成功将所有权转为 `RELEASED`**，随后 **`core.claim()` + `start()` 成功启动了未经授权的后继实例 `run-2` (`calls=2, launches=2`)**。
   - 该行为直接违反 **`WF5-INV-015`** 与 **`WF5-INV-009`**，即使 FIX01 自带 50 项测试全部通过亦不可抵消。
3. **补充发现与协议边界（Non-blocking Notes）**：
   - `D01`：`fix01/evidence/db02.json` 保留历史离线快照哈希，且 3 份离线 ZIP 不在 GitHub 树中，一律标为 **`UNVERIFIED`**。
   - `D04-07`：同任务同 Stage/Attempt/Dispatch ID 下变更 `node`/`owner` 按 `CLAIM_STALE_COLLISION` 处理（`blocked=0`）。
   - `D06-C2`：已保存 `(SUCCEEDED, STOP_CONFIRMED, drained=1)` 后，同一活跃绑定新近观测 `(RUNNING/SUCCEEDED, STOP_UNKNOWN, drained=False)` 不会撤销或阻断释放，需纳入 `G0-004 J03` 正式规范讨论。

---

## 2. 九项独立审查裁决汇总（详情见 [D09](./D09-independent-review-decision.md)）

| 审查维度 | 独立裁决 |
| --- | --- |
| Artifact Integrity | **`PASS WITH NOTES`** |
| Original Test Semantic Preservation | **`PASS`** |
| Independent Test Reproduction | **`PASS WITH NOTES`** |
| F01 Regression | **`PASS WITH NOTES`** |
| F02 Regression | **`PARTIAL`** |
| Cross-Source Terminal Consistency | **`REQUEST CHANGES`** |
| F03/F04 Characterization | **`PASS WITH NOTES`** |
| AT-01–AT-06 Evidence Coverage | **`PARTIAL`** |
| G0-004 Compatibility | **`PASS WITH NOTES`** |
| **Overall Decision** | **`REQUEST CHANGES`** |

---

## 3. 交付包内部文件索引

- [D00-independent-review-report.md](./D00-independent-review-report.md) — 本独立工程审查总报告
- [D01-fixed-inputs-and-integrity.md](./D01-fixed-inputs-and-integrity.md) · [D01-integrity-results.json](./D01-integrity-results.json) — 固定输入、Git Tree、清单、补丁一致性及离线 ZIP 独立登记
- [D02-original-32-preservation.md](./D02-original-32-preservation.md) · [D02-original-32-preservation.json](./D02-original-32-preservation.json) — 原 32 项测试逐成员 AST/源码语义保持核验
- [D03-repro-summary.md](./D03-reproduction/D03-repro-summary.md) · [D03-machine-results.json](./D03-reproduction/D03-machine-results.json) · [repro-1/2 原始输出](./D03-reproduction/repro-1.stdout.txt) · [历史探针重放](./D03-reproduction/historical-probe-fix01.stdout.txt) — 两轮完整 50 项复现与机器解析
- [D04-D07-f01-f04-matrix.md](./D04-D07-f01-f04-matrix.md) · [independent_counterexamples.py](./D04-D07-counterexamples/independent_counterexamples.py) · [counterexamples.stdout.txt](./D04-D07-counterexamples/counterexamples.stdout.txt) · [counterexamples-results.json](./D04-D07-counterexamples/counterexamples-results.json) — F01–F04 28 组独立反例及边界刻画证据
- [D08-at01-at06-and-g004-impact.md](./D08-at01-at06-and-g004-impact.md) — AT-01–AT-06 证据矩阵与 G0-004 (`J01–J06`) 协议影响（含 Bridge B2 只读协同边界）
- [D09-independent-review-decision.md](./D09-independent-review-decision.md) — 九项分项裁决及 FIX02 修复建议
- [D10-resource-and-compliance.md](./D10-resource-and-compliance.md) — Preflight、合规核查与 11 项保留历史门禁
- [D11-db02-review-receipt.json](./D11-db02-review-receipt.json) — DB-02 独立复核结构化回执
- [SHA256SUMS](./SHA256SUMS) — 交付包逐文件 SHA-256 清单
