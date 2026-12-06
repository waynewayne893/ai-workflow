# D01 — WF5-BR-B2-AGY-001 Independent Engineering Verification Report

- **Authorization ID**: `WF5-BR-B2-AGY-001-HAR-001` (`R2 — Isolated Verification Only`)
- **Parent Review**: `WF5-BR-B2-001-REVIEW-001`
- **Repository / Task**: `waynewayne893/ai-workflow` · [Issue #5](https://github.com/waynewayne893/ai-workflow/issues/5)
- **Fixed Candidate**: branch `experiment/wf5-bridge-b2` · commit `c5ba2401d38fa6d07d80ed595b6de22bb701c595`
- **Parent Commit / Git Tree**: `ed637c00109c206803b13dba512c190bf22c820f` / `67cc77dfcbf71e00869f9cffcf7265c7973e643c`
- **Original Patch SHA-256**: `91a010beca98de658f431d04a45392862d3b354eccbc3b8bc0c18cb1d95fec0e`
- **Shared Contract / Interface Version**: `0.3.0-draft / NOT FROZEN` · `0.2.0-experimental.2`
- **Verification Stop Point**: **`READY FOR STRATEGIC REVIEW`**

---

## 1. Executive Judgments

| 审查维度 | 裁决 | 核心依据 |
| --- | --- | --- |
| **Artifact Integrity** | **`PASS WITH NOTES`** | Commit/Parent/Tree 完全匹配；相对 Parent 新增 47 文件严格限定于 `experiments/wf5-bridge-b2/` (20) 与 `evidence/wf5-bridge/b2-001/` (27)；`SHA256SUMS` 46/46 匹配；补丁 SHA-256 匹配且在隔离目录对 Parent 干净应用后 20 个文件逐字节/模式一致。备注：`ORIGINAL-PACKAGE-SHA256SUMS` 所列的 `evidence/HAR-002-offline-input.txt` 未进入 GitHub 候选树。 |
| **Original Evidence Consistency** | **`PASS WITH NOTES`** | 独立解析两份原始 TAP 与机器可读 JSON，42 项测试、T01–T19 全部 19 组、两轮一致性、全部计数基线及 T15 退出码 `[71, 72, 72]` 与 `test-results.json`/`restart-evidence.json`/`fault-evidence.json` 100% 一致。备注：`initial.tap` 使用 spec reporter；中间版本源码未交付（`UNVERIFIED`）。 |
| **Independent Test Reproduction** | **`PASS WITH NOTES`** | 两轮完全隔离复现全部 **42 PASS / 0 FAIL**（exit=0, stderr=0），两轮与原执行者 42 个用例的 `counters`/`details`/`decisions` 100% 一致，原候选无任何修改。备注：隔离环境无 Node 24（且禁止安装），实际在已有 `Node.js v22.23.5`（原生类型剥离）执行，且未安装 `tsc` 执行完整 TypeScript 静态类型检查。 |
| **Safety Counterexamples** | **`REQUEST CHANGES`** | 新增针对性反例 **3 项不变量违反实证 (`RUNTIME REPRODUCED`)** + **1 项授权证据链缺失 (`STATIC FINDING`)**：`BR-REV-F01`（检查点成对篡改绕过）、`BR-REV-F02`（可信绑定 `CONFLICT` 事件被静默丢弃不阻断释放，且缺来源鉴权字段）、`BR-REV-F03`（检查点读回窗口撤销 `RESUME`/`CHECKPOINT` 权限仍持久化并启动新实例）、`BR-REV-F04`（`HAR-002` 原件在 GitHub 候选树中缺失）。 |
| **Experimental Interfaces** | **`REQUEST CHANGES`** | 11 项 Adapter 操作与四维 Capability 枚举匹配，42 项内自检及 `example-fixture.json` 结构通过；但 `native-event-envelope` 存在严重的 Schema-vs-Runtime 校验漂移（`id()` 字符集/长度与 `evidence_refs: []`）、缺少可信冲突来源及进程树停机观测载体、`native-adapter-fixture` 无运行时载荷校验且观测来源锁定合成枚举、`native-capability-descriptor` `field_sources` 缺少 `minItems: 1`。 |
| **M02/M03 Readiness** | **`PARTIAL`** | 分项建议：**M02 为 `PASS WITH NOTES`**（在 Human 单独授权下仅限只读静态能力盘点，附 Schema/宿主元数据改进备注）；**M03 为 `REQUEST CHANGES`**（受 `BR-REV-F01`–`F03` 及事件/Fixture 接口缺陷阻塞，不足以开展宿主侧正式适配器研发）。 |
| **Overall Review** | **`REQUEST CHANGES`** | 尽管原 42 项测试可确定性复现通过，但针对性安全反例 `BR-REV-F01`/`F02`/`F03` 均在未修改的候选代码上动态复现成功并违反正式 Shared Contract 不变量，同时 `BR-REV-F04` 与实验接口存在阻塞性缺口，故不得给出完整 PASS。 |

---

## 2. Execution Preflight & Environment Summary

| 检查项 | 实测值 / 结论 |
| --- | --- |
| 环境身份与系统 | `antigravity` · `Linux devbox 6.18.65 #1-NixOS x86_64` |
| 已有 Node.js 环境 | 预装 `/opt/nvm/versions/node/`：`v18.20.8`, `v20.20.2`, **`v22.23.5`** (active)。**Node 24 未预装**；遵守禁止安装/升级依赖约束，确认 `v22.23.5` 原生支持 TS 类型剥离并执行验证。 |
| 工具链 | `git 2.56.1`, `Python 3.12.16`, `sha256sum 9.4`, `jq 1.7`（零安装、零外部校验器） |
| 原始工作区仓库 | `/home/antigravity/waynewayne893/ai-workflow` 全程处于 `main` (`ed637c00109c206803b13dba512c190bf22c820f`)，只读未改 |
| 隔离候选克隆 | 克隆 `experiment/wf5-bridge-b2` 并 detach 至 `c5ba2401d38fa6d07d80ed595b6de22bb701c595` |
| GitHub 只读状态 | `actions/runs?head_sha=c5ba2401...` 返回 `total_count: 0`；`commits/c5ba2401.../check-runs` 与 `/status` 返回 HTTP 403 (`Resource not accessible by integration`)；本任务全程 0 远端写入。 |

---

## 3. V01–V06 验证矩阵与交付清单索引

| 验证项 | 核心验证结果 | 对应交付物 |
| --- | --- | --- |
| **V01 · Artifact Integrity** | Git 对象完全一致；47 个新增文件限于允许目录（正式文档 0 变更）；`SHA256SUMS` 46/46 OK；补丁 SHA-256 匹配且在隔离目录对 Parent 干净应用后 20 个实验源码文件 100% 逐字节/权限模式一致；确认 `HAR-002-offline-input.txt` 为与原包清单的唯一文件缺失项。 | [D02 JSON](./D02-sha256-verification-manifest.json) · [D02 MD](./D02-sha256-verification-manifest.md) · [D03 JSON](./D03-patch-consistency-report.json) · [D03 MD](./D03-patch-consistency-report.md) |
| **V02 · Original Evidence** | 独立解析 `repro-1.tap` / `repro-2.tap`：42 PASS / 0 FAIL、T01–T19 全部覆盖、两轮完全一致；独立算出的 35/27/27/86/8/15/峰1/每Dispatch≤1/T15 `[71,72,72]` 与三份机器可读 JSON 100% 一致；`initial.tap` 独立解析 42 tests (40 PASS / 2 FAIL)。 | [D05 V02 Audit JSON](./D05-v02-original-evidence-audit.json) |
| **V03 · Independent Reproduction** | 静态核查 `src/`/`test/` 仅用 `node:*`、无网络、写隔离 `TMPDIR`。两轮独立目录执行均 exit=0、stderr=0、源码 20 文件 SHA-256 零变化、**42 PASS / 0 FAIL**；全部 42 个用例的 `counters`/`details`/`decisions` 与原 `test-results.json` **0 差异**。 | [D04 Logs & Summary](./D04-repro-logs/D04-repro-summary.md) · [D05 Independent Results JSON](./D05-independent-test-results.json) |
| **V04 · Original Failure Review** | 审查 `initial.tap`→`debug2.tap`→`interim-1.tap`→`interim-2.tap`→`repro-1/2.tap`：T05 (`creates: 1→0`) 与 T11 (`MATCHED→RECONCILIATION_CONFLICT`) 修订符合契约而非弱化断言；中间版本源码未交付标为 **`UNVERIFIED`**。 | [D07 Report MD](./D07-original-failure-review.md) · [D07 Diff JSON](./D07-historical-tap-diff.json) |
| **V05 · Targeted Counterexamples** | 隔离测试套 10/10 PASS (exit=0, stderr=0)，原候选零修改。`BR-REV-F01`/`F02`/`F03` 全部动态复现成功，`BR-REV-F04` 核实证据链缺失。 | [D06 Report MD](./D06-counterexamples/D06-counterexamples-report.md) · [counterexamples.test.ts](./D06-counterexamples/counterexamples.test.ts) · [counterexamples.tap](./D06-counterexamples/counterexamples.tap) · [Evidence JSON](./D06-counterexamples/counterexamples-evidence.json) · [F04 JSON](./D06-counterexamples/f04-evidence.json) |
| **V06 · Experimental Interfaces** | 自研 Python stdlib Draft 2020-12 子集校验器（覆盖目标 Schema 100% 关键字）+ Node 运行时探针实测 11 项 Schema/Runtime 差异与缺口，出具 M02/M03 分项准入建议。 | [D08 Validator](./D08-validate-interfaces.py) · [D08 Results JSON](./D08-interface-check-results.json) · [D08 Report MD](./D08-experimental-interfaces-report.md) · [D09 Readiness MD](./D09-m02-m03-readiness.md) |
| **DB-02 / 合规 / 交付清单** | 本轮独立审查 DB-02 结构化回执、资源合规声明与全套交付制品 SHA-256 清单。 | [D10 Compliance MD](./D10-resource-compliance.md) · [D10 DB-02 JSON](./D10-db02-review-receipt.json) · [D11-SHA256SUMS](./D11-SHA256SUMS) |

---

## 4. 独立复现基线对照表 (V02 / V03)

| 指标 | 原执行者报告 | 独立复现 Round 1 (`v22.23.5`) | 独立复现 Round 2 (`v22.23.5`) | 偏差 |
| --- | --- | --- | --- | --- |
| 测试总数 / PASS / FAIL | 42 / 42 / 0 | 42 / 42 / 0 | 42 / 42 / 0 | 0 |
| `start_request_count` | 35 | 35 | 35 | 0 |
| `created_instance_count` | 27 | 27 | 27 | 0 |
| `side_effect_count` | 27 | 27 | 27 | 0 |
| `blocked_operation_count` | 86 | 86 | 86 | 0 |
| `journal_recovery_count` | 8 (T02=1, T05=1, T15=2×3) | 8 | 8 | 0 |
| `active_instance_count` (独立场景和) | 15 | 15 | 15 | 0 |
| 单 Global Ownership Key 活动实例峰值 | 1 | 1 | 1 | 0 |
| 每 Dispatch 最多实例数 | ≤ 1 | ≤ 1 | ≤ 1 | 0 |
| T15 三子进程实际退出码 | `[71, 72, 72]` | `[71, 72, 72]` | `[71, 72, 72]` | 0 |
| stderr 字节数 | 0 | 0 | 0 | 0 |

---

## 5. 完整发现登记 (Findings Register)

### 5.1 安全反例与合规发现 (`BR-REV-F01`–`BR-REV-F04`)

#### `BR-REV-F01` — Checkpoint Trust Binding [**RUNTIME REPRODUCED** · P0/Blocking]
- **位置**: `experiments/wf5-bridge-b2/src/checkpoint.ts:10-29` (`verifyCheckpoint`), `experiments/wf5-bridge-b2/src/bridge.ts:76-86` (`Bridge.resume`)
- **复现命令**: `TMPDIR="$PWD/tmp" node --test --test-concurrency=1 --test-reporter=tap counterexamples.test.ts` (Test 2 & Test 3)
- **预期 (`WF5-INV-010`, `shared-contract.md:97`)**: 检查点读回校验必须将制品内容及检查点摘要绑定到预先登记的独立可信候选记录，篡改制品不应通过接管校验。
- **实际结果**:
  - `verifyCheckpoint()` 仅比对 `digest(bytes) === cp.candidate_digest`（`checkpoint.ts:28`），未对照前序 Task/Intent、Core 释放记录或授权记录校验候选摘要或不可变制品引用。
  - 成对替换字节与 `cp.candidate_digest` 后（甚至在固定 `candidate_commit_sha = "aaaa..."` 且篡改 `cp.artifact_ref` 的情况下），`resume()` 均记录 `CHECKPOINT_VERIFICATION: VERIFIED`，写入 `dispatch-2` Intent 并返回 **`{"status":"RUNNING","instance_id":"instance-2"}`**（`created_instance_count: 1→2`）。
- **最小修复建议**: 在前序 Intent / Core `predecessor` 或 Authorization 绑定独立可信的 `expected_candidate_digest` 与不可变 `artifact_ref` 锚点，由 `verifyCheckpoint()` 强制比对。

#### `BR-REV-F02` — Trusted Identity Conflict [**RUNTIME REPRODUCED** + **STATIC FINDING** · P0/Blocking]
- **位置**: `experiments/wf5-bridge-b2/src/events.ts:13-20` (`eventUsable`), `experiments/wf5-bridge-b2/src/bridge.ts:254-291` (`Bridge.consume`), `experiments/wf5-bridge-b2/interfaces/native-event-envelope.schema.json:133-139`
- **复现命令**: 同上 (Test 4)
- **预期 (`WF5-INV-015`, `shared-contract.md:28`)**: 来自当前绑定、报告 `identity_correlation === 'CONFLICT'` 的可信事件应保留冲突证据并阻断相关任务推进、释放与接管，同时不影响无关任务或旧 Attempt。
- **实际结果**:
  1. **`RUNTIME REPRODUCED`**: `eventUsable()` 在 `events.ts:14` 硬性要求 `e.identity_correlation === 'MATCHED'`。向活动任务 `t1` 投递匹配当前全部绑定（`project_id`/`logical_task_id`/`stage`/`attempt`/`owner_version`/`dispatch_id`/`runtime_epoch`/`execution_instance_id`）且 `identity_correlation: 'CONFLICT'` 的事件时，`consume()` 返回 **`HISTORY_UNCORRELATED`**；虽把原始事件写入 `journal.events`，但 **`CONFLICT` Journal 条目数 = 0**、`receipt(t1).conflict === false`。随后 `t1` 正常完成并 `release(t1)` 返回 **`true`**，继任者 `t1Next` 成功 `claim()` 并启动 **`instance-3`**。
  2. 对照验证：`UNKNOWN` 事件、`binding: null`/错误 `dispatch_id`/错误 `instance_id` 冲突事件、旧 Attempt 事件均隔离为 `HISTORY_UNCORRELATED` 或 `HISTORY_STALE`，并发无关任务 `t2` 保持 `conflict === false` 且干净释放（未污染无关任务）。
  3. **`STATIC FINDING`**: `NativeEvent` 与 `native-event-envelope.schema.json` 缺乏可信来源鉴权/溯源字段，单靠 `identity_correlation` 无法区分可信控制边界冲突与未认证输入伪造。
- **最小修复建议**: 在 Envelope Schema 与 TS 类型中增加受信任边界/来源认证字段；在 `consume()` 中使受信任来源且匹配当前有效绑定的 `identity_correlation === 'CONFLICT'` 事件触发 `row.conflict = true` 并写入 `CONFLICT` 阻断释放。

#### `BR-REV-F03` — Authorization Revocation During Checkpoint [**RUNTIME REPRODUCED** · P0/Blocking]
- **位置**: `experiments/wf5-bridge-b2/src/bridge.ts:76-86` (`Bridge.resume`), `experiments/wf5-bridge-b2/src/bridge.ts:87-128` (`Bridge.admit`), 对比 `bridge.ts:207` (`Bridge.replay`)
- **复现命令**: 同上 (Tests 5–9)
- **预期 (`WF5-INV-011`, `shared-contract.md:98`)**: 检查点读回与新 Attempt 持久化、启动之间若 `RESUME` 或 `CHECKPOINT` 授权被撤销，应立即阻断并记录 `BLOCKED`。
- **实际结果**:
  - `Bridge.resume()` 仅在调用 `reader()` 前校验 `RESUME` 与 `CHECKPOINT`（`bridge.ts:77`）；调用 `admit()`（`bridge.ts:85`）后，第 88 与第 125 行**只重检 `'START'`**。
  - 在 `reader()` 回调中撤销 `'RESUME'`、撤销 `'CHECKPOINT'` 或同时撤销两者（保留 `'START'`），`resume()` 均持久化 `dispatch-2` Intent 并返回 **`{"status":"RUNNING","instance_id":"instance-2"}`**，`BLOCKED` 条目数 = **`0`**。
  - 对照中若在 `reader()` 内撤销 `'START'` 或设置 `revoked: true`，`admit()` 第 88 行拦截并返回 `AUTHORIZATION_OR_DEPENDENCY`。
  - *注：本验证证明单宿主同步权限检查窗口缺陷，不扩大为真实分布式 fencing 研发。*
- **最小修复建议**: 在 `resume()` 通过 `verifyCheckpoint()` 后、调用 `admit()` 前，以及 `admit()` 持久化 Intent 后重检时（对照 `replay()` 第 207 行），重新校验 `RESUME`、`CHECKPOINT` 与 `START`。

#### `BR-REV-F04` — Authorization Evidence Missing in Candidate [**STATIC FINDING** · 原文 **UNVERIFIED** · Governance Gap]
- **位置**: `evidence/wf5-bridge/b2-001/DB-02-{preflight-attempt-2,P1-attempt-1,P2-attempt-1}.json`, `ORIGINAL-PACKAGE-SHA256SUMS`, `README.md`, GitHub Issue #5
- **预期 (`AGENTS.md` DB-01/DB-02)**: 授权记录必须可从 GitHub 工程权威来源独立回查。
- **实际结果**: 三份 DB-02 JSON 与 `ORIGINAL-PACKAGE-SHA256SUMS` 均指向 `evidence/HAR-002-offline-input.txt` (`sha256=3b9940880a728886d119ea88654a0a66e48719f2936a6f9ed3a2e720c61d2d01`)，但该文件与同哈希对象在固定候选 `c5ba2401` 仓库树中**完全不存在**；Issue #5 正文仍为 `实施授权 PENDING`，评论仅口头提及 `HAR-002`。另 `DB-02-P1-attempt-1.json` 使用了离线包相对路径 `source/experiments/wf5-bridge-b2/HANDOFF-M02-M03.md`。
- **最小修复建议**: 补录可回查的 `WF5-BR-B2-001-HAR-002` 批准原文/受控引用，并修正 DB-02 工件路径映射。

---

### 5.2 接口、审计与历史日志发现 (`V04` / `V06` / 静态审计)

| 编号 | 分类 | 位置 | 摘要与影响 |
| --- | --- | --- | --- |
| `IFACE-F01` | **RUNTIME REPRODUCED** | `native-capability-descriptor.schema.json:164-170` vs `src/capabilities.ts:49` | `field_sources: []` 通过 Schema 校验但 `normalize()` 判定 `INVALID_DESCRIPTOR / BLOCKED`（缺 `"minItems": 1`）。 |
| `IFACE-F02` | **RUNTIME REPRODUCED** | `native-capability-descriptor.schema.json` `minLength: 1` vs `src/capabilities.ts:19` | 纯空格字符串（`"   "`）同时绕过 Schema 与 `nonempty()`。 |
| `IFACE-F03` | **STATIC FINDING** | `native-capability-descriptor.schema.json` | 缺结构化宿主 OS 版本（对应 `WF5-BR-R09`）、Runtime 版本及观测时间戳字段。 |
| `IFACE-F04` | **RUNTIME REPRODUCED** + **STATIC FINDING** | `native-event-envelope.schema.json:133-139` vs `src/events.ts:14` | 同 `BR-REV-F02`：缺冲突可信来源字段且运行时静默丢弃 `CONFLICT`。 |
| `IFACE-F05` | **RUNTIME REPRODUCED** | `native-event-envelope.schema.json:12-56,167-170` vs `src/model.ts:18`, `src/events.ts:15-16` | Schema 仅要求 `minLength: 1`，而运行时 `id()` 正则拒绝含 `@`/空格 或 >128 字符的厂商 ID，导致合规载荷被静默丢弃为 `HISTORY_UNCORRELATED`。 |
| `IFACE-F06` | **RUNTIME REPRODUCED** | `native-event-envelope.schema.json:121-127` vs `src/events.ts:19` | `evidence_refs: []` 通过 Schema 校验但被 `eventUsable()` 静默拒绝（缺 `"minItems": 1`）。 |
| `IFACE-F07` | **STATIC FINDING** | `native-event-envelope.schema.json` vs `src/events.ts:13-20` | 运行时未校验 Schema 声明的 `additionalProperties: false`、`lineage` 结构、`raw_status` 及 `session_id`/`message_id`/`turn_id` 类型。 |
| `IFACE-F08` | **STATIC FINDING** | `native-event-envelope.schema.json` vs `HANDOFF-M02-M03.md:11` | Handoff 要求 M03 通过 Envelope 交付进程树/下游停机观测与启动回执丢失信息，但 Envelope Schema 无对应字段。 |
| `IFACE-F09` | **STATIC FINDING** | `native-event-envelope.schema.json`, `native-adapter-fixture.schema.json` | 缺少 `input_sha` 固定输入锚定。 |
| `IFACE-F10` | **STATIC FINDING** | `experiments/wf5-bridge-b2/{src,test}/*.ts` | 无任何运行时代码校验 `native-adapter-fixture.schema.json` 或加载验证 `example-fixture.json`（`b2.test.ts:463-467` 仅查 `$id` 与版本）。 |
| `IFACE-F11` | **STATIC FINDING** | `native-adapter-fixture.schema.json:76-82` | `observations[].source` 枚举锁死为合成名（`RUNTIME_LEDGER`, `CORE_FIXTURE`, `CHECKPOINT_READER`），且缺少 `observed_at`。 |
| `AUDIT-F01` | **RUNTIME REPRODUCED** | `experiments/wf5-bridge-b2/src/bridge.ts:78,89,189` | `this.deny(denied)` 未传入 `t`，导致阻断记录 `dispatch_id: null` 而丢失在 `receipt(t.dispatch_id).evidence` 中（在 `F03_control_revoke_START` 与原 `B2-T13` 中复现）。 |
| `HIST-F01` | **UNVERIFIED** | `evidence/wf5-bridge/b2-001/evidence/{initial,debug2,interim-1,interim-2}.tap` | `T05`/`T11` 修复合规；但各中间阶段源代码未保留，无法还原中间代码修订历史。 |

---

## 6. Resource, Security & Stop Point

- **资源与安全合规**: 本次核验在单次 Antigravity Remote Agent 任务内完成，仅使用既有订阅权益；**零**新增付费资源、**零**外部模型 API 调用、**零**子 Agent 启动、**零**依赖或校验器安装、**零**密钥读取、**零**真实 DSH Runtime 执行、**零** GitHub Actions 触发、**零**远端写入（Commit/Push/PR/Issue/评论均为 0）。原工作区仓库及隔离候选目录全程未修改。
- **保留全部历史门禁**: `DSH-M02/M03 NOT AUTHORIZED`、`P1-DSH-APPROVAL OPEN`、`WF5-BR-R09 OPEN`、`DSH Engineering Write / E05-D BLOCKED`、`E04-C DEFERRED`、`G0-003-B NOT AUTHORIZED`、`WF5-G0-001-R3-DEVIATION-001 OPEN`、`CAP-C04 DEFERRED / NON-BLOCKING`、`Shared Contract 0.3.0-draft NOT FROZEN`。
- **Stop Point**: **`READY FOR STRATEGIC REVIEW`** — 已停止，不自行修复 B2，不合并分支，不启动 M02/M03 或真实 Runtime 接入。
