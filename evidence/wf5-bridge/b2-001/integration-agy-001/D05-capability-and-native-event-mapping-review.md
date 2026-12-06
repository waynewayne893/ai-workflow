# D05 — Capability and Native Event Mapping Review (`WF5-BR-B2-INTEGRATION-AGY-001`)

> **Dimension Verdict: `REQUEST CHANGES`**（发现两项新集成实现缺陷 `DEFECT-3` 与 `DEFECT-4`）
> 依据：[verify_upstream_protocol.py](scripts/verify_upstream_protocol.py) · [D05-upstream-protocol-verification.json](D05-upstream-protocol-verification.json) · [D07 B01/B02/B08/B10](D07-boundary-tests/boundary-results.json)

---

## 1. Eleven-Operation Capability Mapping & J05 Review

对 [capability-mapping.json](../../../../experiments/wf5-bridge-b2/src/dsh/capability-mapping.json) 与 [capabilities.ts](../../../../experiments/wf5-bridge-b2/src/dsh/capabilities.ts) 的逐项核对结果：

| Operation | Native Entries | Native Support | Bridge Support | Evidence Status | Static Availability | Static Admission |
| --- | --- | --- | --- | --- | --- | --- |
| `capabilities` | `initialize` | `NATIVE` | `CUSTOM` | `STATIC_VERIFIED` | `UNKNOWN` | `PENDING` |
| `health` | `initialize`, `HarnessClient close/exit` | `UNSUPPORTED` | `CUSTOM` | `STATIC_VERIFIED` | `UNKNOWN` | `PENDING` |
| `quota` | — (no verified RPC; `maxTokens` is cap) | `UNSUPPORTED` | `CUSTOM` | `STATIC_VERIFIED` | `UNKNOWN` | `PENDING` |
| `start` | `session/prompt`, `session/query` | `NATIVE` | `CUSTOM` | `STATIC_VERIFIED` | `UNKNOWN` | `PENDING` |
| `status` | `session.status`, `session.event`, `session.query.completed`, `session/wait` | `NATIVE` | `CUSTOM` | `STATIC_VERIFIED` | `UNKNOWN` | `PENDING` |
| `cancel` | `shutdown`, `HarnessClient.close` (no per-session cancel) | `UNSUPPORTED` | `CUSTOM` | `STATIC_VERIFIED` | `UNKNOWN` | `PENDING` |
| `checkpoint` | persisted Session history (no engineering RPC) | `UNSUPPORTED` | `CUSTOM` | `STATIC_VERIFIED` | `UNKNOWN` | `PENDING` |
| `resume` | `session/resume` | `NATIVE` | `CUSTOM` | `STATIC_VERIFIED` | `UNKNOWN` | `PENDING` |
| `receipt` | `session/prompt`, `session/query`, `session.query.completed` | `NATIVE` | `CUSTOM` | `STATIC_VERIFIED` | `UNKNOWN` | `PENDING` |
| `reconcile` | — | `UNSUPPORTED` | `CUSTOM` | `STATIC_VERIFIED` | `UNKNOWN` | `PENDING` |
| `verify_stop` | `shutdown`, `HarnessClient.close`, `session/wait` | `UNSUPPORTED` | `CUSTOM` | `STATIC_VERIFIED` | `UNKNOWN` | `PENDING` |

### 1.1 正向基线与静态隔离检查
- 全部 11 项操作的静态研究基线均保留 `observed_availability: UNKNOWN` 与 `admission_hint: PENDING`；`normalizeDshCapabilities(now)` 在空输入时输出 `availability: UNKNOWN`、`admission: PENDING`。
- 在有效且独立的输入下（匹配 `adapter_id`、`adapter_version`、`environment`、`runtime_version` 且 `valid_from <= observed_at <= now < valid_until`），[B10](D07-boundary-tests/boundary-results.json) 确认正向输入正常输出 `availability: AVAILABLE`、`admission: ALLOWED`，且过期或版本不匹配的噪声记录不会误阻断合法当前记录。
- 注记：在 `docs/v5/shared-contract.md` 中，“独立 Session Cancel”已标注 `UNAVAILABLE / BLOCKED`，而 `capability-mapping.json` 保留 `UNKNOWN / PENDING`（待具体环境/策略决策输入后再收敛为 `UNAVAILABLE / BLOCKED`）。

### 1.2 J05 候选约束审查与 **`DEFECT-3`**（已在 B10 实证复现）

`normalizeDshCapabilities()`（`src/dsh/capabilities.ts:40-51`）与 `normalize()`（`src/capabilities.ts:25-52`）存在以下三项设计/实现缺陷：

1. **`DEFECT-3A`（定时撤销/预签发窗口失效，`src/dsh/capabilities.ts:49`）**：
   过滤条件 `row.valid_from <= row.observed_at && row.observed_at <= now && now < row.valid_until` 强制要求 `valid_from <= observed_at`。如果一条授权撤销或限制决策在 `observed_at = 95` 签发、设定于未来窗口 `valid_from = 100` 生效（`valid_until = 200`），在 `now = 105` 评估时该 `BLOCKED` 撤销记录被**静默过滤**，导致此前有效的 `ALLOWED` 记录（`observed_at = 90, valid_from = 90, valid_until = 200`）继续放行 `admission: 'ALLOWED'`。
2. **`DEFECT-3B`（Observation 与 Decision 缺少独立来源强制，`src/capabilities.ts:40-50`）**：
   代码仅检查 `evidence_ref` 与 `decision_ref` 为非空字符串，不校验两者互相独立、也不禁止自引或复用静态 Descriptor 的 `source_ref`。实测将 `evidence_ref === decision_ref === dshDescriptor.source_ref` (`'src/dsh/capability-mapping.json'`) 传入时，函数返回 `availability: 'AVAILABLE', admission: 'ALLOWED'`。
3. **`DEFECT-3C`（`UNAVAILABLE` 观察未联动限制 `ALLOWED`，且未接入 `Bridge.guard()`，`src/capabilities.ts:47-48` & `src/bridge.ts:62-69`）**：
   当当前观测明确报告 `availability: 'UNAVAILABLE'` 时，若存在独立 `ALLOWED` 决策，函数仍返回 `admission: 'ALLOWED'`；同时 `Bridge.guard()` 并未消费 `normalizeDshCapabilities()`，且 `dshDescriptor` 对象本身未 `Object.freeze()`。

---

## 2. Upstream DSH Protocol & Native Event Mapper Review

已直接通过 `gh api` 读取固定上游 `deepseek-ai/deepseek-harness`（Commit `9c2670d3bce5275e0d1610272958121af87787bb`，Tree `6ec0fcdcaf38bdf8ffa6675e30b036dc104a1ece`），12 项引用文件（包括 `packages/sdk/protocol/src/types.ts`、`packages/sdk/client/src/client.ts`、`packages/sdk/server/src/server.ts`、`packages/sdk/client/src/dispose.ts`、`packages/core/session/src/types.ts` 等）的 Git Blob SHA、字节数与 SHA-256 与候选 `D03-protocol-sources.json` **12/12 完全一致**。

### 2.1 原生协议表面核对结果
- **8 项 SDK 请求 (`HarnessSdkRequestMap`)**：`initialize`、`session/prompt`、`session/query`、`session/resume`、`session/wait`、`session/working-directory/get`、`session/working-directory/set`、`shutdown`。`server.ts` 的 `handleRequest()` `switch` 分支完全对应此 8 项；固定类型表中**不存在**任何 `session/cancel` RPC（`convertDshObservation` 对虚构 `session/cancel` 抛出 `INVALID_DSH_OBSERVATION`）。
  - *注记*：`types.ts` 定义 `shutdown` 的 `params` 为 `undefined`（无参数），而 `src/dsh/events.ts:75` 约定空对象 `{}` 作为结构化观察片段表示。
- **6 项原生通知 (`HarnessSdkNotificationMap`)**：`session.event`、`session.status`、`session.query.completed`、`subagent.started`、`subagent.finished`、`user-question.cancelled`。
- **2 项宿主请求 (`HarnessSdkHostRequestMap` + `HarnessSdkClientRequestMap`)**：`user-question/ask`、`approval/request`。
- **8 项协议边界不变量核验**：
  1. `initialize` 仅映射 `RUNTIME_READY / RUNTIME`，`semantics: 'UNKNOWN'`。
  2. `session/prompt` / `session/query` 的 `messageId` 仅映射 `INPUT_ENQUEUED / SESSION`，`semantics: 'UNKNOWN'`。
  3. `session.status` (`running`/`idle`) 仅映射 `SESSION` 范围或无生命周期推进，`semantics: 'UNKNOWN'`，不投影为 Dispatch 终态。
  4. `session/query` 命令响应与 `session.query.completed` 仅映射 `COMMAND` 范围结果，`semantics: 'UNKNOWN'`，不等于工程任务完成。
  5. `session/resume` 仅映射 `SESSION_RESTORED`，无生命周期推进与检查点授信。
  6. Wire 层伪造控制字段（`dispatch_id`、`execution_instance_id`、`semantics`、`binding`）被忽略；控制绑定只能来自独立的 `context.association`。
  7. `session/cancel` 严格抛出 `INVALID_DSH_OBSERVATION`。
  8. 未知原生字段与自由文本不经模型或自然语言推断补齐（保留在 `raw_status`）。

### 2.2 **`DEFECT-4`（无 Session Wire 消息绕过 `expected_session_id` 检查，`src/dsh/events.ts:240-241`）**

在 `src/dsh/events.ts:240-241`：
```ts
const matched = association && (!facts.session || association.expected_session_id === facts.session)
  ? association : undefined;
```
当来流消息**不携带** `sessionId`（`facts.session === undefined`，如 `initialize` REQUEST/RESPONSE、`session/prompt` RESPONSE、`session/query` RESPONSE、`shutdown` REQUEST/RESPONSE、`approval/request` HOST_RESPONSE、`PROCESS_EXIT_OBSERVED` 等），条件 `!facts.session` 为真，导致**即使调用方明确要求验证 `association.expected_session_id = 'expected-nonempty-session'`**，函数依然接受关联并写入 `envelope.binding`（此时 `envelope.session_id === null`）。

[B02](D07-boundary-tests/boundary-results.json) 已实证：向 `convertDshObservation(sdk('session/prompt', 'RESPONSE', { messageId: 'msg-sessionless' }), ...)` 传入 `expectedSession: 'expected-nonempty-session'` 与 `conflict: true`，输出 `envelope.binding !== null` 且 `envelope.session_id === null`，随后经 `Bridge.consume(envelope, x.source)` 直接返回 **`TRUSTED_IDENTITY_CONFLICT`** 并永久阻断当前合法任务释放。
