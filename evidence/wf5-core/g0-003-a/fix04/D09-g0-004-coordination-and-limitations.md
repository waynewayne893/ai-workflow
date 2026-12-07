# D09 — Coordination Boundaries (`G0-004`) & Explicit Limitations (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX04` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Shared Contract**: `docs/v5/shared-contract.md` (`0.3.0-draft / NOT FROZEN`, Blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8`)
> **Real Runtime / Production Deployment**: `BLOCKED`

---

## 1. FIX04 已解决的范围

FIX04 仅严格限定并关闭同一进程、同一 `Core` 实例及本地 SQLite Mock 原型内的 `CORE-REV3-F01`（原 `FIX03-R03 / T06`）：
- 当且仅当同一 `Core` 上存在尚未提交完成（含正在调用 `FakeStarter`、刚返回观察值或失败转入未确认表）的当前 `grant` 证据操作时，同 `Core` 并发释放被 fail-closed 拒绝，杜绝“已取得可信反证但被同 `Core` 旧证明释放绕过”的内存交接窗口。

---

## 2. 明确不纳入 FIX04 且留待 `G0-004` / 后续阶段的边界

以下边界在本次本地 Mock 范围内依然保持**明确限制 / `BLOCKED` / 留待联合协议 (`G0-004`)**，已在 `AGY-002 P03–P05` 及 `test_fix03 F03_08` / `test_fix04 T11` 中分别特征化：

| 边界编号 / 主题 | 现状与限制说明 | 归属去向 |
| --- | --- | --- |
| **`AGY2-P03` (多 `Core` / 跨进程协调)** | `_active_evidence`、`_unconfirmed_evidence` 与 `_evidence_lock` 均为单进程 `Core` 内存状态，独立 `Core` 实例之间不共享未落盘在途状态。 | `G0-004` 跨节点 lease / fenced CAS / 共享协调状态设计 |
| **`AGY2-P04` (落盘前进程崩溃)** | 若 `FakeStarter.observe` 已取得内存观察但在写 SQLite 前调用进程崩溃（`os._exit` / 断电），内存 `_active_evidence` 与未落盘 `_unconfirmed_evidence` 丢失，重启后的新 `Core` 仅依据已持久 SQLite 状态裁决。 | `G0-004` 持久化预写意向 / 外部对账刷新策略 |
| **`AGY2-P05` (合法 `RELEASED` 之后的迟到反证)** | 一旦真实 release-first 提交 `RELEASED`，迟到的历史终端或事件记录为 `STALE_EVENT` / `Denied`，不会反向中止已启动的后继 `attempt=2` 或触发升级事故处置。 | `G0-004` 迟到副作用与事故升级政策 |
| **`D06-SPLIT-EDGE`** | `STOP_CONFIRMED (drained=0)` 与后继 `RUNNING (drained=1)` 的极窄分裂停止边边界已在 `verify_d05_d07.py` 中持续追踪特征化。 | `G0-004` 共同契约冻结前边界澄清 |
| **共享契约与真实 Runtime** | `docs/v5/shared-contract.md` 仍处于 `0.3.0-draft / NOT FROZEN`；本任务严禁且未启动真实 DeepSeek Runtime、未修改 Bridge/Contract、未配置生产凭据或资源账本。 | 另行正式授权及 Bridge / Core 联调 |
