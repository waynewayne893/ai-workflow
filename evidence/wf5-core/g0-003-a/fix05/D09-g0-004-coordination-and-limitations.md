# D09 — `G0-004` Coordination Boundaries & Explicit Scope Restraints (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX05` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Shared Contract**: `docs/v5/shared-contract.md` (`0.3.0-draft / NOT FROZEN`, Blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8`)
> **Real Runtime / Production Deployment**: `BLOCKED`

---

## 1. FIX05 已关闭范围与保留前提

FIX05 严格在单进程、同一存活 `Core` 实例及本地 SQLite Mock 原型边界内关闭 **`REVIEW004-F01`**：
- 当已取得当前绑定证据并进入处置或持久化路径时，即使遭遇 `RuntimeError` / `ValueError` 等非存储异常引发 SQLite 回滚或进持久前中断，保护责任均在单个 `_evidence_lock` 临界区内无缝交接至 `_unconfirmed_evidence`，从而阻断错误 `RELEASED` 与不安全后继启动。
- **Core 仍保留全部所有权唯一 Claim / Release 权威**；并未实现任何独立去中心化决策器（`Standalone Authority` 未实施）。

---

## 2. 仍明确保留至 `G0-004` 或后续独立授权的限制清单 (§7)

以下十二项边界在本轮未实施，亦未修改正式共享契约或引入跨进程机制，仅作事实界定供后续规划输入：

1. **Multi-Core Coordination (`AGY2-P03`)**: `_active_evidence` 与 `_unconfirmed_evidence` 仍属单进程 `Core` 内存状态，多 `Core` 实例间不共享未持久记录。
2. **Cross-Process Recovery**: 不同操作系统进程上的恢复协调依赖外部持久协议，超出单进程 Mock 范围。
3. **Process Crash Before Durable Evidence (`AGY2-P04`)**: 若进程在取得外部观察后、写入 SQLite 前突然崩溃（`os._exit` / 断电），内存未决集将随进程消失。
4. **Post-Release Incident Handling (`AGY2-P05`)**: 若合法 `RELEASED` 提交完成并已启动后继，更晚到达的历史终态事件只记录 `STALE_EVENT` 而不反向终止活跃后继或触发分级事故处置。
5. **Distributed CAS / Fencing**: 无跨主机外部执行器原语的真实分布式 Compare-And-Swap 或 lease fencing。
6. **`D06-SPLIT-EDGE`**: `STOP_CONFIRMED (drained=0)` 紧接 `RUNNING (drained=1)` 的分裂边界继续留待 `G0-004` 语义对齐（已在 AGY-002 回放中保留记录）。
7. **Production Trust Root**: 未接入生产级 KMS/签名鉴权或不可篡改外部事件信任根。
8. **Real Runtime Adapter**: 未修改或实现连接真实 DeepSeek Runtime 的适配代码，零真实外部运行。
9. **Bridge Integration FIX03**: 未触及 `WF5-Bridge` 分支及跨轨联调工程（独立分支交由对应授权处理）。
10. **`G0-003-B`**: 独立研究阶段尚未启动。
11. **Shared Contract Freeze**: [shared-contract.md](file:///home/antigravity/waynewayne893/ai-workflow/docs/v5/shared-contract.md) 保持 `0.3.0-draft / NOT FROZEN`。
12. **Production Deployment**: `B3 Real Runtime / Production Deployment` 继续维持 **`BLOCKED`**。
