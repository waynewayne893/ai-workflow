# D03 — Minimal Source Patch & Prototype Manifest (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX05` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Source Modified**: [mock.py](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/mock.py#L230-L355)
> **Source Patch**: [FIX05.patch](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/FIX05.patch) (`sha256: 94f6f09abe3cbf05e0d69977af78ca0d7ad20a1a776aa8e0986890d7f03e4641`)

---

## 1. 源码最小改动说明 (`mock.py` · 零更改 `atomic_state.py`)

遵循 [D02 Phase A 完整处置设计](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D02-complete-evidence-lifecycle-exit-and-disposition-design.md)，仅调整 [`Core`](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/mock.py#L218-L370) 中的证据生命周期交接与异常保留路径：

1. **[`Core._end_evidence`](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/mock.py#L238-L243)**:
   新增可选参数 `unresolved=None`，在同一个 `with self._evidence_lock:` 内先写入 `self._unconfirmed_evidence.add(unresolved)` 再弹出 `self._active_evidence.pop(token, None)`，保证“未完成持久化/未处置的已取得证据”向未决集合转移时零空窗。
2. **[`Core._acquire_observation`](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/mock.py#L245-L248)** 与 **[`Core._observe_and_persist`](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/mock.py#L250-L264)**:
   严格区分“外部取得前”(`acquired=None`) 与“外部已返回”(`acquired=(grant, observation)`)；仅当 `_persist_evidence` 正常返回时置 `disposed=True`；否则无论在进入 `_persist_evidence` 前还是 SQLite 处理中抛出异常，`finally` 均将 `acquired` 原子转交 `_unconfirmed_evidence`。
3. **[`Core._persist_evidence`](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/mock.py#L316-L327)**:
   将捕获范围从 `(StoreUnavailable, CommitUnknown)` 扩展为 `except BaseException:`：任何事务/处理异常、回滚或提交后确认前故障均先保留精确 `key = (grant, evidence)` 于 `_unconfirmed_evidence` 再原样抛出；只有 `write()` 正常返回才执行 `discard(key)`。
4. **[`Core.reconcile_external`](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/mock.py#L312-L314)**、**[`Core.cancel`](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/mock.py#L329-L336)**、**[`Core.record_event`](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/mock.py#L338-L349)** 与 **[`Core.start`](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/mock.py#L285-L310)**:
   全部纳入统一 `acquired` / `disposed` / `_end_evidence` 模型；`cancel` 在 `_starter.cancel(grant)` 尚未取得观察即失败时直接清理 `token` 不留脏项；`start` 在 `before_submit`、`submit` 抛出 `StartUnknown` 或写入冲突后 (`persisted=False -> disposed=True -> StartUnknown`) 不污染 `_unconfirmed_evidence`，而在 `submit` 返回观察后至持久化完成前的异常分支保留 `(grant, observation)` 直到后续精确对账完成。

---

## 2. 原型目录 13 项文件清单与校验

[prototypes/g0-003-atomic-state-mock/SHA256SUMS](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/SHA256SUMS) (`sha256: 8d6d4c16daa02aad08e9637e6f88e0b967752290a4fa545eb6d7f492867c3761`) 共 13 项，均通过 `sha256sum -c`：

| 文件 | 变更类型 (vs `FIX04 87b94eff...`) | SHA-256 |
| --- | --- | --- |
| `atomic_state.py` | **未修改 (0-byte diff)** | `5959719773d2c63a1cce41c76e2342710615253b82343b0855c9cba6fa57fc46` |
| `test_atomic_state.py` | **未修改 (0-byte diff)** | `c1131ef67b0cfe517dc5648cf91318f60eb1b6ae9767e93c7a97d208571c6b11` |
| `test_fix02.py` | **未修改 (0-byte diff)** | `d9d374d7c6ec79b37b0e69f98f7ee7e9ce3e7b45bace27e37313979b90e95c44` |
| `test_fix03.py` | **未修改 (0-byte diff)** | `c298377ee4c147c625fabd180f397488bde660c9aa7773080fd269ff5b774d96` |
| `test_fix04.py` | 仅修订 `test_T10` 第 3 子项 | `3fcdfdefc686110f2814c1ad467d45ebfe580ea04fc2395c1ec11bb8273ad14a` |
| `mock.py` | 修订 (`Core` 异常安全处置) | `b666ea5ac6b4d8fd2ad611e6cd4f69011f7f0a5b05a391e2dc639b911ebec538` |
| `test_fix05.py` | **新增** (`14` 项 FIX05 专项自测) | `0a39937fc3f7f853b17e4f04f0c6bfe05e99231e3d825a1d35de188a5b4d7f46` |
| `README.md` | 追加 FIX05 小节 | `5d047167520108690ef989b001eeb788d98d86f6589dc0037afcd63addd98935` |
| 其余 5 份历史文档与日志 | **未修改** | `WF5-CORE-G0-003-A-RECEIPT.md` 等保持 FIX04 哈希 |

从 `git archive 87b94eff015c24b626a8ef51102901607fc1d9a2` 应用 `FIX05.patch`（`--check --whitespace=error` 零警告），重建后 13 项文件及 `SHA256SUMS` 与工作区逐字节相同。
