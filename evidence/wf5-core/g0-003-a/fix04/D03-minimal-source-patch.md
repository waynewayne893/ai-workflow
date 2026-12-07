# D03 — Minimal Source Patch & Prototype Manifest (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX04` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Target Source**: [mock.py](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/mock.py)
> **Source Diff Patch**: [FIX04.patch](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/FIX04.patch) (`sha256: da5900187186ea44c067bae64bc98499b509950124871ece91fa0d1e1662fe3e`)

---

## 1. 源码最小改动摘要 (`mock.py`)

FIX04 在严格保持单进程、同 `Core` 实例及本地 SQLite Mock 范围的前提下，仅修订 `Core`（`atomic_state.py` 保持零改动）：

| 符号 / 方法 | 变更内容 | 工程目的 |
| --- | --- | --- |
| `Core.__init__` | 新增 `self._active_evidence = {}` | 在不改变 `_unconfirmed_evidence` 与 `_evidence_lock` 语义的前提下，追踪所有正在进行的同一 `Core` 证据操作 (`token -> grant`)。 |
| `Core._begin_evidence(grant, *, require_current=True)` | 在 `self._evidence_lock` 内检查当前所有权（需要时执行 `state._require_current(grant)`）并登记 `self._active_evidence[token] = grant` | 把在途证据登记前置到 `FakeStarter.observe` / `cancel` / `submit` 及事件持久写入之前；并保证真 release-first 完成后立即拒绝新 `reconcile_external`/`cancel`（零外部调用）。 |
| `Core._end_evidence(token)` | 在 `self._evidence_lock` 内执行 `self._active_evidence.pop(token, None)` | 于 `try ... finally` 中清除本操作的唯一 `token`，确保即使发生 `StoreUnavailable`（已先于同一锁内加入 `_unconfirmed_evidence`）或非存储异常也不会泄漏或互删他人 `token`。 |
| `Core._observe_and_persist(grant)` | 抽取公共逻辑：检查 `runtime_epoch`、调用 `_starter.observe(grant)`、经 `_persist_evidence` 提交 `state._observe` 并处理 `"CONFLICT"` 返回 | 统一 `reconcile_external` 与 `cancel` 的观测与持久化路径。 |
| `Core.start` | 在 `checks.require`、`state._require_send`、`before_submit()` 之后以 `_begin_evidence(grant, require_current=False)` 包裹 `_fake_intake_guard` + `_starter.submit` + `_persist_evidence` | 保留 `before_submit()` 在发送前暂停可被合法 fence/release 的既有测试路径 (`S05`/`S06`)，同时保护 `submit` 与结果持久化交接窗口。 |
| `Core.reconcile_external` | 以 `_begin_evidence(grant, require_current=True)` 包裹 `_observe_and_persist(grant)`，在 `finally` 调用 `_end_evidence(token)` | 直接关闭 `CORE-REV3-F01`：从允许当前 `grant` 发起观察起至 SQLite 提交/未确认登记结束全周期对 `Core.release()` 可见。 |
| `Core.cancel` | 以 `_begin_evidence(grant, require_current=True)` 包裹 `_starter.cancel(grant)` + `_observe_and_persist(grant)` | 避免 `cancel` 与内部观察期间被并发 `release` 抢先提交 `RELEASED`。 |
| `Core.record_event` | 先做基本字段校验，再以 `_begin_evidence(event.grant, require_current=False)` 包裹 `_persist_evidence(event.grant, event, ...)` | 保持历史/已释放 `STALE_EVENT` 记录能力，同时保护活跃在途事件写入阶段。 |
| `Core.release` | 在持有 `self._evidence_lock` 内先后检查 `_unconfirmed_evidence`、`_active_evidence` 与 `self.state._release(...)` | 任一同 `grant` 存在未确认或正在进行的证据操作即 fail-closed 抛出 `Denied`，不跨越外部 I/O 等待。 |

`Core._persist_evidence(grant, evidence, write)` 保持 3 参数兼容签名与既有的 `StoreUnavailable`/`CommitUnknown` 精确重连/清除契约不变。

---

## 2. 原型目录变动统计与 SHA-256 清单

相对 FIX03 (`5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842`)，仅修改或新增 5 项原型文件：

| 文件 | 变更类型 | SHA-256 | 保护检查 |
| --- | --- | --- | --- |
| `atomic_state.py` | **未修改** | `5959719773d2c63a1cce41c76e2342710615253b82343b0855c9cba6fa57fc46` | 与 FIX02/FIX03 零字节差异 |
| `test_atomic_state.py` | **未修改** | `c1131ef67b0cfe517dc5648cf91318f60eb1b6ae9767e93c7a97d208571c6b11` | 与 FIX02/FIX03 零字节差异 |
| `test_fix02.py` | **未修改** | `d9d374d7c6ec79b37b0e69f98f7ee7e9ce3e7b45bace27e37313979b90e95c44` | 与 FIX02/FIX03 零字节差异 |
| `mock.py` | 修改 (`+50 / -14` 行统计 `+64 diff hunks`) | `e3dfe9db56e73e526e4a6104758b1bb696d694497cb78c64b4989efbd80892d5` | FIX04 唯一源代码修改 |
| `test_fix03.py` | 修订 | `c298377ee4c147c625fabd180f397488bde660c9aa7773080fd269ff5b774d96` | 迁移除锁外假定及修复握手与嵌套计数 |
| `test_fix04.py` | **新增** | `0b65874a9da1291251dcb63663b349d0f39c4b6f473d4e14254ad2004389daa1` | 12 项 FIX04 `EXECUTOR SELF-TEST` |
| `README.md` | 追加说明 | `c01281e87b49ae1c033948d02be3605933cf22459917ee78b6156ed44d8c0bc9` | 仅追加 FIX04 小节 |
| `SHA256SUMS` | 重新生成 (`12` 项) | `cb299ac9262cffba596f6062d245385ae9abb93f545f56b39659c694c1c78136` | `sha256sum -c SHA256SUMS` `12/12 OK` |

---

## 3. 补丁字节复算与洁净应用验证

- 从干净 `git archive 5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842` 导出至独立临时目录并执行：
  `git apply --check --whitespace=error FIX04.patch && git apply FIX04.patch`
- **结果**: 零空白警告、零冲突、应用后全部 12 项原型文件及 `SHA256SUMS` SHA-256 逐字节完全一致，`sha256sum -c SHA256SUMS` 返回 `0`。
