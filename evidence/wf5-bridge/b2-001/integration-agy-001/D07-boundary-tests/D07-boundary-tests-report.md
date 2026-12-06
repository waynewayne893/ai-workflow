# D07 — Independent Boundary Tests and Raw Results (`WF5-BR-B2-INTEGRATION-AGY-001`)

> **Dimension Verdict: `REQUEST CHANGES`**（独立反例实证复现 `DEFECT-1`、`DEFECT-2`、`DEFECT-3`、`DEFECT-4`；其中 `DEFECT-1` 与 `DEFECT-2` 直接违反核心不变量 `WF5-INV-009` 与 `WF5-INV-015`）
> 依据：[boundary-integration.test.ts](boundary-integration.test.ts) · [run_boundary_tests.sh](run_boundary_tests.sh) · [boundary.tap](boundary.tap) · [boundary-results.json](boundary-results.json) · [boundary.meta.json](boundary.meta.json)

---

## 1. 重要审查结论声明（测试框架 `PASS` 不代表无缺陷）

本次独立编写的 12 项边界测试（`B01`–`B12`）未简单复制 `INT-A–U`，而是针对控制边界、到达顺序、无回执启动、定时撤销及无 Session 绑定等薄弱点构造了独立合成反例。运行结果：`node --test` 返回退出码 `0`（12/12 断言通过，`stderr = 0 bytes`），**但这表示 4 类真实工程缺陷已按预期断言稳定复现——所有已复现缺陷均处于 `OPEN` 状态，直接阻断集成验收。不得用基线套件 `88/88` 通过率抵消核心不变量缺陷。**

---

## 2. 复现缺陷清单（4 项：`2` 项核心不变量缺陷 + `2` 项新集成源码缺陷）

| Defect ID | Severity / Violated Invariant | Root Cause (`file:line`) | Reproduced in | Impact Summary |
| --- | --- | --- | --- | --- |
| **`DEFECT-1`** | **P0 · `WF5-INV-009`, `WF5-INV-015`** | `src/bridge.ts:180, 267-280` + `src/core.ts:54-65` | **B03, B04, B05** | 当 `reconcile()` 在 `RUNNING` 阶段先置 `row.reconciled = true` 后（无论先 `reconcile` 再收到 Event 终态 `T1` (`DEFECT-1A`)、还是先收 Event 终态 `T1` 再于 Ledger 仍 `RUNNING` 时 `reconcile` (`DEFECT-1B`)、或含低序号重排 (`DEFECT-1C`)），只要 Ledger 随后进入相反终态 `T2` 并确认 6 域停止，`Bridge.releaseEvidence()` 只检查 `row.reconciled` 与 `!row.conflict` 即提交释放证据，而 `SyntheticCore.decideRelease()` 只检查 `terminal(independent.instance.execution)` 而不比对 `independent.instance.execution === row.execution`。在全部 6 组终态有序对下均错误返回 `release(t) = true`（`RELEASED`），并在 B05 中使非法后继 `claim(successor)` + `resume` 启动 `instance-2`（`start_request_count = 2`）。 |
| **`DEFECT-2`** | **P0 · `WF5-INV-009`, `WF5-INV-015`** | `src/bridge.ts:295-305` | **B03, B04, B05** | 当 `launch: 'response-lost'` 使 `row.instance === null` 且 `reconcile()` 尚未执行时，即使到达了携带**可信源句柄 `x.source`、`MATCHED` 绑定、且指向实际已启动实例 `instance-1`** 的终态事件（如 `FAILED@3`），`Bridge.consume()` 因 `!row.instance` 将其归类为 `HISTORY_STALE` 并写入 `journal.events`，**未**加入 `row.terminals`。随后 Ledger 报告相反终态 `SUCCEEDED` + `STOP_CONFIRMED`，`reconcile()` 只检查 `row.terminals` 而完全忽略 `journal.events` 中已留存的 `MATCHED` 矛盾终态，返回 `MATCHED`、`conflict = false`，导致 `release(t) = true`（`RELEASED`）并允许 B05 非法启动后继 `instance-2`（`start_request_count = 2`）。 |
| **`DEFECT-3`** | **P1 · `WF5-INV-012` / J05** | `src/dsh/capabilities.ts:46-50` + `src/capabilities.ts:40-50` | **B10** | (3A) `row.valid_from <= row.observed_at` 静默丢弃预签发/定时生效的 `BLOCKED` 撤销记录（`observed_at=95 < valid_from=100 <= now=105 < valid_until=200`），使旧 `ALLOWED` 保持放行；(3B) 不检查 `evidence_ref` 与 `decision_ref` 独立性（两者同为静态 `dshDescriptor.source_ref` 仍返回 `AVAILABLE/ALLOWED`）；(3C) `UNAVAILABLE` 观测不跨维阻断 `ALLOWED` 决策，且 `Bridge.guard()` 未接入能力规范化结果。 |
| **`DEFECT-4`** | **P1 · J02 / 身份绑定边界** | `src/dsh/events.ts:240-241` | **B02** | `!facts.session \|\| association.expected_session_id === facts.session` 允许无 `sessionId` 的 Wire 消息（如 `session/prompt` RESPONSE、`initialize` RESPONSE、`shutdown` RESPONSE）在调用方明确传入非空 `expected_session_id` 时仍绑定 `envelope.binding`（`session_id: null`）。携带 `correlation: 'CONFLICT'` 的无 Session 响应调用 `Bridge.consume()` 直接触发 `TRUSTED_IDENTITY_CONFLICT` 并永久阻断合法任务。 |

---

## 3. B01–B12 逐项边界结果矩阵

| ID | Scope & Test Objective | Observed States, Blocking, Launch Counts & Ownership | Defect Flag |
| --- | --- | --- | --- |
| **B01** | `initialize` 与 `session/prompt`/`session/query`/`session.query.completed` 回执不能推进 `SUBMISSION_UNKNOWN` 或 `RUNNING` Dispatch | Unknown: 7/7 `HISTORY_STALE`, `execution=UNKNOWN`, `resolution=SUBMISSION_UNKNOWN`, `ownership=HELD`, `release=false`, `starts=1`, `created=0`; Running: 7/7 `IGNORED_ORDER_OR_REGRESSION`, `execution=RUNNING`, `sequence=-1`, `release=false`, `starts=1`, `created=1` | No |
| **B02** | 原生消息/会话身份与控制绑定边界 | Forged wire fields -> `binding=null`, `HISTORY_UNCORRELATED`; mismatch -> `UNKNOWN`; subagent parent -> `UNKNOWN`, child -> `MATCHED`; `dispatch_ref` mismatch throws; **Sessionless `session/prompt` RESPONSE + non-null `expectedSession` + `CONFLICT` -> `binding!=null`, `TRUSTED_IDENTITY_CONFLICT`, `conflict=true`** | **`DEFECT-4`** |
| **B03** | 跨来源矛盾终态（全 6 对有序组合 + 多到达顺序） | Order 1 (Ev->Led->rec) 6/6 `RECONCILIATION_CONFLICT` (`release=false`, `starts=1`); Order 2 (Led->rec->Ev) 6/6 `TERMINAL_OR_EVENT_CONFLICT` (`release=false`, `starts=1`); **`DEFECT-1A` 6/6 `release=true / RELEASED / conflict=false`**; **`DEFECT-1B` `release=true / RELEASED`**; **`DEFECT-2` `HISTORY_STALE` -> `MATCHED` -> `release=true / RELEASED`** | **`DEFECT-1`, `DEFECT-2`** |
| **B04** | 低序号已归档矛盾终态对账 | `RUNNING@8` + `T1@0` -> `IGNORED_ORDER_OR_REGRESSION` (`execution=RUNNING`) -> `reopen()` -> `reconcile` 6/6 `RECONCILIATION_CONFLICT` (`release=false`); **`DEFECT-1C` (`reconcile` while `RUNNING`) -> `release=true / RELEASED`**; **`DEFECT-2` low-seq `HISTORY_STALE` -> `release=true / RELEASED`** | **`DEFECT-1`, `DEFECT-2`** |
| **B05** | 矛盾终态后释放与后继启动阻断验证 | Caught path: `release=false`, `ownership=HELD`, `successor_claimed=false`, `starts=1`; **`DEFECT-1` & `DEFECT-2` bypass paths**: `released=true`, `ownership=RELEASED`, `successor_claimed=true`, `successor_resume=RUNNING`, `instance-2`, `starts=2`, `created=2` | **`DEFECT-1`, `DEFECT-2`** |
| **B06** | 旧 Attempt/实例/epoch/任务、未验源与重复事件不误阻断合法当前任务 | Unverified -> `HISTORY_UNVERIFIED_SOURCE`; 4 类 stale/unrelated -> `HISTORY_STALE`; canonical duplicate `RUNNING` & `SUCCEEDED` -> `DUPLICATE_EVENT`; Attempt 2 正常释放 (`released=true`, `conflict=false`) | No |
| **B07** | 停止范围缺失、失效或反证下的释放行为及 J03 边界 | 6 域逐一翻转为 `UNKNOWN` 与 `ACTIVE`（共 12 次）均由 `Core.decideRelease()` 阻断（`release=false`, `ownership=HELD`）；epoch 失配 -> `STOP_UNKNOWN`、`release=false`。另实证：在 `verify_stop()` 未重调前，`Bridge.releaseEvidence()` 仍返回过时 `STOP_CONFIRMED` 非空证据 | No (J03 note) |
| **B08** | `shutdown`、单进程退出、六域停止观察与 Core 释放分层 | `shutdown`/`STDIN_EOF`/`PLATFORM_TERMINATION` `stop_observation=null`; Windows+`SIGTERM` 拒绝; `PROCESS_EXIT_OBSERVED` 仅 `instance=STOPPED`; wire `STOP_SCOPE_OBSERVATION` 被忽略; 5/6 -> `STOP_UNKNOWN`; 6/6 -> `STOP_CONFIRMED` 但 Core 仍 `HELD`; `decideRelease()` 后变为 `RELEASED` | No |
| **B09** | 原生 `session/resume` 不得绕过工程 Checkpoint 完整性与授权 | `session/resume` -> `semantics=UNKNOWN`; direct start -> `CHECKPOINT_REQUIRED`; no trust -> `CHECKPOINT_TRUST_MISSING` (reader calls=0); bad hash -> `CHECKPOINT_HASH`; revoked/expired/missing RESUME action -> `AUTHORIZATION_OR_DEPENDENCY`; valid -> `RUNNING` (`starts=2`) | No |
| **B10** | Capability J05 独立观测与准入有效窗口及反例 | Valid pair -> `AVAILABLE/ALLOWED`; noise/expired filtered cleanly; same-window contradiction -> `BLOCKED`; **`DEFECT-3A` 预签发 `BLOCKED` 撤销被丢弃仍保持 `ALLOWED`**; **`DEFECT-3B` 自引相同 ref 被接受**; **`DEFECT-3C` `UNAVAILABLE` 仍允许 `ALLOWED`** | **`DEFECT-3`** |
| **B11** | 缺省、失效或超限费用/配额证据对 `START`/`RESUME`/`REPLAY` 的阻断 | `initialize` 仅含模型路由不提供额度；7 种异常 cost 均阻断 `START`（`RESOURCE_UNKNOWN`/`RESOURCE_LIMIT`, `0` 新启动）；缺省资源阻断 `REPLAY` 与 `RESUME` (`RESOURCE_UNKNOWN`) | No |
| **B12** | 正向合成生命周期、对账与合法检查点接续 | Valid J05 (`AVAILABLE/ALLOWED`) + Attempt 1 (`RELEASED`) + Attempt 2 trusted checkpoint resume -> `RELEASED`, `conflict=false`, `starts=2`, `created=2`, `max_concurrent_instances=1` | No |
