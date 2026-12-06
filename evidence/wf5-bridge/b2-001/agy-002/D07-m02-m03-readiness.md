# D07 — M02 / M03 接口准入建议 (`0.2.0-experimental.3`)

> 本建议基于 FIX01 固定候选 (`06eb9ce04e0aac9499aee8243e4235a40f9ec87d`) 的独立工程回归结果给出，仅评估**接口与合成契约准备度**；**不构成启动 M02、M03 或真实 Runtime 接入的批准**。

---

## 1. 分项准入结论总览

| 阶段 | 目标范围 | 独立准入建议 | 依据与边界说明 |
| --- | --- | --- | --- |
| **M02** | 只读静态能力盘点与可用性证据录入 (`native-capability-descriptor.schema.json` `0.2.0-experimental.3` + `normalize()`) | **`PASS WITH NOTES`**（接口已具备开展只读静态能力盘点的条件，需另获 Human 授权） | AGY-001 提出的 `IFACE-F01`/`F02`/`F03` 已在 `0.2.0-experimental.3` 全部闭环：增加 `host_os`（支撑 `WF5-BR-R09` 版本盘点）、`runtime_version`、`observed_at`、`field_sources.minItems: 1` 及非空白校验，Schema 与 `normalize()` 100% 一致且保持四维独立。**限制**：仅限只读静态/盘点素材收集，须遵守 `DSH-M02 NOT AUTHORIZED`、禁止擅自启动 DeepSeek 或调用未批准 SDK。 |
| **M03** | 宿主侧原生事件、故障注入 Fixture 与接续/停止适配准备 (`native-event-envelope.schema.json` + `native-adapter-fixture.schema.json` + `Bridge`) | **`PASS WITH NOTES`**（Mock/Fixture 实验接口层面已解除 AGY-001 的阻塞，可进入**下一阶段联审与带条件准备**；**真实宿主适配实施仍须另行授权**） | AGY-001 阻塞项 `BR-REV-F01`–`F03` 与 `IFACE-F04`–`F11` 已在 Mock 范围与 `0.2.0-experimental.3` 接口中修复并经独立边界回归验证：`stop_observation` 六维观测、启动丢回执字段、厂商事件 ID 兼容、Schema 运行时校验与分离决策观测均已对齐。**核心限制**：当前已验证边界仅限进程内合成 Mock（`CandidateRegistry`、`EventSources`、`admissionGuard` 为单进程同步控制模型），真实 DSH/宿主接入前仍须通过 `WF5-CORE` 联合审查及全部历史安全门禁。 |

---

## 2. 必须持续保留的全部历史门禁与前提

1. **契约与决策状态**：`Shared Contract 0.3.0-draft` 保持 **`NOT FROZEN`**；`Human Acceptance` 保持 **`PENDING`**。
2. **未授权与阻断门禁**：
   - `DSH-M02/M03 NOT AUTHORIZED`（仍待 Human 对具体任务单独书面授权）
   - `P1-DSH-APPROVAL OPEN`
   - `WF5-BR-R09 OPEN`（M02 阶段须通过 `host_os` 字段按实核验宿主安全支持版本）
   - `DSH Engineering Write / E05-D BLOCKED`
   - `E04-C DEFERRED`
   - `G0-003-B NOT AUTHORIZED`
3. **进入真实宿主研发前的联审要件（见 `D12-core-coordination.md`）**：
   - 生产级可信候选发布与不可变存储签名（替代进程内 `CandidateRegistry`）；
   - 跨进程/网络原生事件来源鉴权、防重放与撤销机制（替代进程内 `EventSources`）；
   - 最后权限门禁与外部 RPC 之间的分布式 TOCTOU、服务端 fencing 与下游停机排空核验；
   - 真实 TypeScript 编译器 (`tsc`) 完整静态类型检查。
