# D05 — Protected Tests & Targeted Migration Review (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX05` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Protected Check JSON**: [D05-protected-68-check.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D05-protected-68-check.json)

---

## 1. 严格保护文件及既有用例零退化核验

| 受保护对象 | 基线对照 | 文件字节差异 (`git diff 87b94eff...`) | 两轮复现核验结果 |
| --- | --- | --- | --- |
| `atomic_state.py` | FIX02 / FIX03 / FIX04 | **0 diff** | 与权威原型完全一致 |
| `test_atomic_state.py` (50 项) | FIX02 (`a51aa631...`) | **0 diff** | `50/50 PASS`，`FAKE_STARTER` 结构化输出逐项完全一致 |
| `test_fix02.py` (18 项) | FIX02 (`a51aa631...`) | **0 diff** | `18/18 PASS`，`FIX02_CASE` JSON 行逐项完全一致 |
| `test_fix03.py` (8 项) | FIX04 (`87b94eff...`) | **0 diff** | `8/8 PASS`，全量计数一致 |
| `prototypes/g0-003-atomic-state-mock/fix01/` | 历史制品 | **0 diff** | 原字节完整保留 |
| `docs/v5/shared-contract.md` | Blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` | **0 diff** | `0.3.0-draft / NOT FROZEN` |
| `test_fix04.py` 中的 `T01`–`T09`, `T11`, `T12` (11 项) | FIX04 (`87b94eff...`) | **0 diff** | 全部未修改且均在 FIX05 上 `PASS` |

---

## 2. 唯一测试迁移审查 (`test_fix04.py::test_T10_non_storage_exception_cleanup_and_recovery` 第 3 子项)

按阶段 C2（"如果必须修改其不再适用的白盒假设，须提供原断言及新断言、必要性说明、原覆盖目标保持证据、与 `REVIEW004-F01` 的直接关系"）逐项记录：

| 审查项 | 说明 |
| --- | --- |
| **变更位置** | [test_fix04.py](file:///home/antigravity/waynewayne893/ai-workflow/prototypes/g0-003-atomic-state-mock/test_fix04.py#L858-L870) 第 3 子项（其余 1、2、4 子项与末尾正常恢复断言未修改）。 |
| **原断言 (FIX04)** | 在 `stop_and_drain` 后注入 `patch.object(self.store, "_observe", side_effect=RuntimeError(...))`（该注入发生在 `FakeStarter.observe(self.grant)` **已经取得并向 Core 返回有效 `Observation`** 之后），原断言要求 `self.assertEqual(set(), self.core._unconfirmed_evidence)` 并直接 `core.release`。 |
| **新断言 (FIX05)** | 仍验证 `RuntimeError` 原样传播、`_active_evidence == {}`、`_evidence_lock` 正常释放及第 1/2/4 子项保持不变；针对第 3 子项（已取得有效观察后发生持久化处理异常），改为断言 `len(self.core._unconfirmed_evidence) == 1`、阻塞并发/后续 `release` (`Denied: "needs reconciliation"`)、精确重调 `reconcile_external(self.grant)` 返回 `"MATCHED"` 后清除 `_unconfirmed_evidence`（恢复第 4 子项与最终 `RELEASED`）。 |
| **修改必要性** | `REVIEW004-F01` 的本质正是 `FakeStarter.observe` 已取得观察返回 `Core` 后、在 SQLite 写路径内部发生普通异常时 `FIX04` 遗漏了未决保护责任。若不修改该假设，旧断言实质上要求复现 `REVIEW004-F01` 缺陷行为（将已取得观察的普通持久化异常当作未取得观察直接丢弃）。 |
| **原覆盖目标保持证据** | `test_T10` 第 1 子项（`FakeStarter.observe` 取证前抛 `ValueError`）、第 2 子项（`FakeStarter.cancel` 抛 `RuntimeError`）、第 4 子项（非法 `Event` 抛 `ValueError`）以及新增的 `test_F05_04_before_acquisition_control` 继续覆盖所有取得前非存储异常的锁清理、`token` 清理、无 `_unconfirmed_evidence` 污染与正常释放恢复；第 3 子项现额外证明“即便未冲突的已取得观察在写异常后也需精确重试方能安全放行”。 |
| **与 `REVIEW004-F01` 的直接关系** | 正面直接受 `REVIEW004-F01` 的核心不变量（`A02`/`A03 E4`：已取得证据不得因普通异常退出失去保护）驱动，仅修改唯一冲突的那一个后验白盒断言。 |
