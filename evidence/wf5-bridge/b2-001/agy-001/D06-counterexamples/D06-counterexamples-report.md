# D06 — 针对性安全反例验证报告 (`BR-REV-F01`–`BR-REV-F04`)

- 隔离反例源码: [counterexamples.test.ts](./counterexamples.test.ts)（不修改原候选任何文件；运行前后校验 `repo-candidate/experiments/wf5-bridge-b2` 全部 20 个文件 SHA-256 完全不变）
- 运行证据: [counterexamples.tap](./counterexamples.tap) (10/10 断言通过, exit=0, stderr=0 字节)、[counterexamples-evidence.json](./counterexamples-evidence.json)、[f04-evidence.json](./f04-evidence.json)
- 复现命令（在隔离目录执行）:
  ```sh
  TMPDIR="$PWD/tmp" COUNTEREXAMPLE_EVIDENCE_PATH="./counterexamples-evidence.json" \
    node --test --test-concurrency=1 --test-reporter=tap counterexamples.test.ts
  ```

---

## 总览表

| 编号 | 主题 | 分类 | 触发前提 | 核心结果 | 违反契约/不变量 |
| --- | --- | --- | --- | --- | --- |
| `BR-REV-F01` | Checkpoint Trust Binding | **RUNTIME REPRODUCED** | 合法接管前序与授权 + 成对替换制品内容与检查点自带 `candidate_digest` | `verifyCheckpoint()` 返回 `VERIFIED`，持久化新 Intent 并创建新 Mock 实例 (`instance-2`)；即使固定 `candidate_commit_sha` 且篡改 `artifact_ref` 仍绕过 | `WF5-INV-010`、`docs/v5/shared-contract.md` § 检查点与工程回执 |
| `BR-REV-F02` | Trusted Identity Conflict | **RUNTIME REPRODUCED** + **STATIC FINDING** | 当前绑定且 `identity_correlation: 'CONFLICT'` 的 Adapter 事件 | `consume()` 因 `eventUsable()` 要求 `'MATCHED'` 将事件丢入 `HISTORY_UNCORRELATED`；虽保留原始事件字节，但 `conflict` 维持 `false`，未能阻断释放与接管；且接口缺少可信冲突来源认证字段 | `WF5-INV-015`、`docs/v5/shared-contract.md` § Execution Journal |
| `BR-REV-F03` | Authorization Revocation During Checkpoint | **RUNTIME REPRODUCED** | 在 `Bridge.resume()` 的 `reader()` 回调期间撤销 `RESUME` 或 `CHECKPOINT` 权限（保留 `START`） | 仅 `admit()` 重检 `START` 权限，未重检 `RESUME`/`CHECKPOINT`；成功持久化 `dispatch-2` Intent 并创建新 Mock 实例 (`instance-2`)，无任何 `BLOCKED` 证据 | `WF5-INV-011`、`docs/v5/shared-contract.md` § 启动对账、停止与接管 & § 检查点与工程回执 |
| `BR-REV-F04` | Authorization Evidence (`HAR-002`) | **STATIC FINDING**（证据链缺失；原 `HAR-002` 文本 **UNVERIFIED**） | 检查 GitHub 固定候选 `c5ba2401` 与 Issue #5 | 三份 DB-02 记录及 `ORIGINAL-PACKAGE-SHA256SUMS` 均引用 `evidence/HAR-002-offline-input.txt` (`3b994088...`)，但仓库固定候选树中不存在该文件或同哈希对象，且 Issue #5 正文仍为 `实施授权 PENDING` | `AGENTS.md` DB-01/DB-02 可回查批准证据要求 |

---

## 1. `BR-REV-F01` — Checkpoint Trust Binding (**RUNTIME REPRODUCED**)

- **目标源码与行号**:
  - `experiments/wf5-bridge-b2/src/checkpoint.ts:10-29` (`verifyCheckpoint`)
  - `experiments/wf5-bridge-b2/src/bridge.ts:76-86` (`Bridge.resume`)
- **预期安全语义** (`docs/v5/shared-contract.md` L97, `WF5-INV-010`):
  - Engineering Checkpoint 必须记录不可变制品引用与可核验的提交或内容哈希，由获准接收方读回后对照**独立可信的候选记录**核验一致性，防止篡改或替换工程制品。
- **实际实现缺陷**:
  - `verifyCheckpoint()` 只校验 `cp` 自身字段结构与 `old`/`target` 的键和 `input_sha`，随后对比 `digest(bytes) === cp.candidate_digest`（`src/checkpoint.ts:28`）。它**从未**将 `cp.candidate_digest` 或 `cp.artifact_ref` 与 `old`、Journal、Core 释放记录或 Authorization 上登记的独立可信候选哈希/引用比对（`candidate_commit_sha` 亦未被检查）。
- **复现结果 (`counterexamples-evidence.json`)**:
  - **对照 (`F01_control`)**: 仅篡改字节、保留原 `candidate_digest` → `resume()` 返回 `CHECKPOINT_HASH`，未持久化 Intent，实例数保持 1。
  - **反例 1 (`F01_paired_tamper`)**: 成对替换制品字节为 `TAMPERED_MALICIOUS_CANDIDATE_PATCH` 及 `cp.candidate_digest` 为 `0c089c12fb510560ba3417d621bfb02686d9a763a3a325bd929f876b9bee85fa`（原值为 `46277626...`），其余条件合法：
    - `resume()` 返回 **`{"status": "RUNNING", "instance_id": "instance-2"}`**
    - Journal 记录 `CHECKPOINT_VERIFICATION` `status: "VERIFIED"`
    - 持久化 `dispatch-2` Intent，`start_request_count: 1→2`，`created_instance_count: 1→2`，`side_effect_count: 1→2`，`blocked_operation_count: 0`。
  - **反例 2 (`F01_fixed_candidate_sha_and_swapped_ref`)**: 即使 `first` 与 `next` 均携带固定 `candidate_commit_sha = "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"` 且将 `cp.artifact_ref` 改为 `"fixture:untrusted-swapped-artifact"`，`resume()` 仍返回 `RUNNING` 并创建 `instance-2`。
- **本质区分**: 当前实现只证明了**“读回内容与检查点自身附带的 `candidate_digest` 一致”**（自洽性），**未证明“读回内容与预先登记的可信候选记录一致”**（信任绑定）。
- **最小修复建议**: 在 Core 释放记录（`predecessor`）或前序 Intent / Authorization 中持久化可信候选内容摘要及不可变 `artifact_ref`（或提交锚点），`verifyCheckpoint()` 与 `Bridge.resume()` 必须强制校验 `cp.candidate_digest`（及/或 `artifact_ref`）等于可信前序记录而非仅自检。

---

## 2. `BR-REV-F02` — Trusted Identity Conflict (**RUNTIME REPRODUCED** + **STATIC FINDING**)

- **目标源码与行号**:
  - `experiments/wf5-bridge-b2/src/events.ts:13-20` (`eventUsable`)
  - `experiments/wf5-bridge-b2/src/bridge.ts:254-291` (`Bridge.consume`)
  - `experiments/wf5-bridge-b2/interfaces/native-event-envelope.schema.json:133-139`
- **预期安全语义** (`docs/v5/shared-contract.md` L28, `WF5-INV-015`):
  - 来自当前有效绑定、报告身份冲突（`identity_correlation === 'CONFLICT'`）的事件，应保留冲突证据并阻断相关任务推进、释放与接管，同时不污染旧 Attempt 或无关任务。
- **实际实现缺陷**:
  1. **RUNTIME REPRODUCED**: `eventUsable(e)` 在 `src/events.ts:14` 硬性要求 `e.identity_correlation === 'MATCHED'`。因此任何 `identity_correlation === 'CONFLICT'` 事件都在 `Bridge.consume()` 第 260/287 行落入默认分支 `status = 'HISTORY_UNCORRELATED'`（`src/bridge.ts:255, 288`）。虽然原始事件被写入 `journal.events`，但**未**写入 `CONFLICT` Journal 条目，**未**置 `row.conflict = true`，从而**未能阻断** `release()` 与后续接管。
  2. **STATIC FINDING（接口表达缺口）**: `NativeEvent` 与 `native-event-envelope.schema.json` 仅包含自我声明的 `identity_correlation` 枚举，**缺少**可区分事件来源可信度的字段（如 `correlation_provenance` / `reporter_authority` / 校验来源签名或适配器边界声明）。因此无法仅靠 `identity_correlation` 字段本身证明冲突来源可信，且一旦错误放行任意外部构造的 `CONFLICT` 即会构成跨源拒绝服务面。
- **四场景对照实测结果 (`F02_identity_conflict`)**:
  - **普通 `UNKNOWN` 事件 (`case_A`)**: `consume()` 返回 `HISTORY_UNCORRELATED`，原始事件写入历史，`t1.conflict=false`，无关任务 `t2` 未受影响。
  - **旧 Attempt 事件 (`case_B`)**: `t1` 切至 Attempt 2 后重放 Attempt 1 的 `MATCHED` 事件返回 `HISTORY_STALE`，Attempt 1 的 `CONFLICT` 事件返回 `HISTORY_UNCORRELATED`，Attempt 2 保持 `RUNNING`，`t2` 未受影响。
  - **不可信/无关 `CONFLICT` 事件 (`case_C`)**: `binding: null`、不存在的 `dispatch_id`、错误 `runtime_epoch`/`execution_instance_id` 均返回 `HISTORY_UNCORRELATED`，`t1` 与 `t2` 均未受污染。
  - **当前有效绑定但 `identity_correlation: 'CONFLICT'` (`case_D`)**:
    - 保留原始事件与 `evidence_refs: ["adapter:trusted-identity-conflict-evidence"]`（`disposition: "HISTORY_UNCORRELATED"`）；
    - `journal.entries` 中 `CONFLICT` 条目数 = **`0`**；`receipt(t1).conflict` = **`false`**；
    - 之后 `t1` 收到正常终态与 `STOP_CONFIRMED` 后，`release(t1)` 返回 **`true`**，继任者 `t1Next` 成功 `claim()` 并通过 `resume()` 启动 **`instance-3`**；
    - 无关任务 `t2` 全程 `conflict === false` 且正常释放（未污染无关任务）。
- **静态 vs 运行判别**:
  - “当前绑定 `CONFLICT` 未设置冲突标记也未阻断释放/接管”与“普通 UNKNOWN/旧 Attempt/无关事件安全隔离”均已 **RUNTIME REPRODUCED**。
  - “在真实适配器中如何认证/核验 `identity_correlation === 'CONFLICT'` 确实出自可信控制边界而非不可信外部输入”因接口缺少溯源/鉴权字段，属于 **STATIC FINDING（接口表达缺口）**。
- **最小修复建议**:
  1. 在 `native-event-envelope.schema.json` 与 `NativeEvent` 增加可信相关度证明/来源边界字段（仅由受信任控制边界或经鉴权的 Adapter 通道签发/标注）；
  2. 在 `Bridge.consume()` 中将“未通过 `eventUsable()` 的事件”拆分为两类：在 `eventUsable()` 通过基本结构、当前有效 `binding`、`runtime_epoch`、`execution_instance_id` 且来自受信任来源时，若 `identity_correlation === 'CONFLICT'`，应写入 `CONFLICT` Journal 条目、设置 `row.conflict = true` 并阻断推进与释放；普通 `UNKNOWN`/旧 Attempt/不可信来源则继续仅留存历史。

---

## 3. `BR-REV-F03` — Authorization Revocation During Checkpoint (**RUNTIME REPRODUCED**)

- **目标源码与行号**:
  - `experiments/wf5-bridge-b2/src/bridge.ts:76-86` (`Bridge.resume`)
  - `experiments/wf5-bridge-b2/src/bridge.ts:87-128` (`Bridge.admit`)
  - 对比：`experiments/wf5-bridge-b2/src/bridge.ts:207` (`Bridge.replay`)
- **预期安全语义** (`docs/v5/shared-contract.md` L98, `WF5-INV-011`):
  - 在检查点读取与新 Attempt 写入 Intent、发起启动之间，若操作所需授权被撤销，必须立即停止后续持久化和启动并留下阻断证据。
- **实际实现缺陷**:
  - `Bridge.resume()` 第 77 行仅在调用 `reader()` **之前** 检查 `RESUME` 与 `CHECKPOINT` 权限；
  - 读取检查点（第 82 行）后直接调用 `this.admit(t, p, old.task.dispatch_id, {})`（第 85 行）；
  - `admit()` 第 88 行与第 125 行**只检查 `'START'` 权限**，从未像 `Bridge.replay()` 第 207 行（`guard(t, p, 'REPLAY') ?? guard(t, p, 'START')`）那样重新校验 `'RESUME'` 与 `'CHECKPOINT'`。
- **复现结果 (`counterexamples-evidence.json`)**:
  - **`F03_revoke_RESUME_only`**（`reader()` 内撤销 `RESUME`，保留 `START` 与 `CHECKPOINT`）→ `resume()` 返回 **`{"status": "RUNNING", "instance_id": "instance-2"}`**，`dispatch-2` Intent 被持久化，`start_request_count=2`，`created_instance_count=2`，`side_effect_count=2`，`BLOCKED` 记录数为 **`0`**。
  - **`F03_revoke_CHECKPOINT_only`**（`reader()` 内撤销 `CHECKPOINT`，保留 `START` 与 `RESUME`）→ 同上，直接 **`RUNNING`** 并创建 `instance-2`，`BLOCKED` 记录数为 **`0`**。
  - **`F03_revoke_RESUME_and_CHECKPOINT`**（`reader()` 内同时撤销 `RESUME` 与 `CHECKPOINT`，仅留 `START`）→ 同上，直接 **`RUNNING`** 并创建 `instance-2`，`BLOCKED` 记录数为 **`0`**。
  - **对照 (`F03_control_revoke_START` 与 `F03_control_revoked_true`)**：当 `reader()` 内撤销 `START` 或设置 `revoked: true` 时，`admit()` 第 88 行触发 `AUTHORIZATION_OR_DEPENDENCY`，0 新 Intent、0 启动请求、0 新实例、记录 1 条 `BLOCKED`（顺带观察到第 89 行 `this.deny(denied)` 漏传 `t`，导致该 `BLOCKED` 记录 `dispatch_id: null`）。
- **边界说明（不越界扩张）**: 本实验复现的是**单进程/单宿主同步状态检查窗口**内对 `RESUME`/`CHECKPOINT` 权限重校验的遗漏，并非真实分布式跨系统 fencing 或原子撤销证明。
- **最小修复建议**: 在 `Bridge.resume()` 调用 `verifyCheckpoint()` 返回 `VERIFIED` 后、调用 `admit()` 前，以及进入 `admit()` 持久化 Intent 后和提交 `submit()` 前，同步复核 `RESUME`、`CHECKPOINT` 与 `START` 权限（并在第 78、89 行调用 `this.deny(denied, t)` 保留 `dispatch_id` 审计绑定）。

---

## 4. `BR-REV-F04` — Authorization Evidence (`evidence/HAR-002-offline-input.txt`) (**STATIC FINDING**；原 `HAR-002` 内容 **UNVERIFIED**)

- **核查文件与仓库对象**:
  - `evidence/wf5-bridge/b2-001/DB-02-preflight-attempt-2.json`
  - `evidence/wf5-bridge/b2-001/DB-02-P1-attempt-1.json`
  - `evidence/wf5-bridge/b2-001/DB-02-P2-attempt-1.json`
  - `evidence/wf5-bridge/b2-001/ORIGINAL-PACKAGE-SHA256SUMS` & `SHA256SUMS`
  - `evidence/wf5-bridge/b2-001/README.md` & `WF5-BR-B2-001-RECEIPT.md`
  - GitHub Issue #5 (`https://github.com/waynewayne893/ai-workflow/issues/5`)
- **核查事实 (`f04-evidence.json`)**:
  1. 三份 DB-02 JSON 均填写 `"authorization": {"ref": "WF5-BR-B2-001-HAR-002", ...}` 与 `"criteria_ref": "evidence/HAR-002-offline-input.txt"`；`DB-02-preflight-attempt-2.json` 的 `artifacts[0]` 与 `ORIGINAL-PACKAGE-SHA256SUMS` 均登记该文件 SHA-256 为 `3b9940880a728886d119ea88654a0a66e48719f2936a6f9ed3a2e720c61d2d01`。
  2. 在 GitHub 固定候选提交 `c5ba2401d38fa6d07d80ed595b6de22bb701c595` 全部 Git 树对象中扫描文件名（含 `HAR-002`）和内容 SHA-256（匹配 `3b994088...`）：结果均为 **空 (`[]`)**。
  3. `evidence/wf5-bridge/b2-001/README.md:5` 自述“原始 HAR-002 离线授权文件和 ZIP 保留在隔离交付包”，但未放入 GitHub 候选或任何公开/可回查链接。
  4. GitHub Issue #5 正文仍写为 `实施授权 PENDING`；仅有一条交付回执评论（`#issuecomment-7453363183`）口头提及 `HAR-002 原始测试时 candidate_commit_sha=null`，**不包含**可核验的 HAR-002 批准人、时间、范围、有效期记录或替代引用。
  5. 附加路径偏移：`DB-02-P1-attempt-1.json` 中 `artifacts[1].url` 仍写为离线包内部相对路径 `source/experiments/wf5-bridge-b2/HANDOFF-M02-M03.md`，而非仓库路径 `experiments/wf5-bridge-b2/HANDOFF-M02-M03.md`。
- **结论**: **证据链缺口实证存在。** 从纯 GitHub 权威来源无法独立核验 `WF5-BR-B2-001-HAR-002` 的具体批准人、时间、授权动作边界与有效期（违反 `AGENTS.md` DB-01/DB-02 对可回查批准记录的要求，注：未越权读取其他私人会话或伪造授权文件）。
- **最小修复建议**: 由 Human 或授权存档流程将脱敏后的 `WF5-BR-B2-001-HAR-002` 批准记录（含批准人、时间、范围、有效期及 SHA-256 `3b994088...` 对应文本）或受控 Issue 评论链接补齐至正式工程记录，并修正 `DB-02-P1-attempt-1.json` 的相对路径引用。
