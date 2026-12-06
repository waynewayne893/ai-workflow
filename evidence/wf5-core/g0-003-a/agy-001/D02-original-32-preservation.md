# D02 — 原 32 项测试语义保持与负向对照复核

- **Machine Evidence**: [D02-original-32-preservation.json](./D02-original-32-preservation.json)
- **Original `test_atomic_state.py` (`08b06e14`)**: `8628f734959e199e33888ade9db7fed4bcab72665c70e89e0a9c5e59425666b9`（653 换行分割行 / 654 尾行）
- **FIX01 `test_atomic_state.py` (`523cd95a`)**: `c1131ef67b0cfe517dc5648cf91318f60eb1b6ae9767e93c7a97d208571c6b11`（940 行）

---

## 1. 行级 Diff 与 Python AST 逐成员比对结果

通过 `difflib.unified_diff` 与 Python `ast.parse` 对 `08b06e14` 与 `523cd95a` 两个固定提交的 `test_atomic_state.py` 进行全量比对：

1. **零删除 / 零改写**：原 653 行内容中共有 **0** 行被删除或修改；所有变动仅在顶部新增标准库导入（`json`、`unittest.mock.patch`）以及在 `AtomicMockTests` 类末尾追加 4 个辅助函数和 18 个新增测试方法。
2. **全部公共 Fixture、辅助函数与测试方法 100% AST & 源码等价**：
   - 顶层辅助：`lose_ack`、`race`（以及 `CHILD` 崩溃注入脚本常量）**完全未改**。
   - `AtomicMockTests` 原全部 **43** 个类成员（含 `setUp`、`tearDown`、9 个断言/场景辅助方法 `claim`/`start`/`restart`/`successor`/`snapshot`/`assert_held`/`prove_no_start_and_release` 等、以及 **32** 个原测试方法 `test_A01`–`A12`、`test_S01`–`S18`、`test_N01`–`N02`）：**43 / 43 AST 转储 100% 一致，源码行逐字符 100% 一致**。
   - 故障注入与计数口径：`tearDown()` 保留原 `FAKE_STARTER test=... calls=... launches=... class=...` 计数断言语义（按真实进入 `FakeStarter.submit` 计数 `calls`、按实际创建 `_Run` 实例计数 `launches`），未放宽任何断言或异常检查。

---

## 2. 原两项负向对照实测继续产生预期缺陷

在 D03 两轮独立隔离复现中，`N01` 与 `N02` 继续在未修改断言下执行（且各自在运行中复现预期的绕过/重复缺陷）：

| 负向对照 | 原始设计与测试方法 | D03 Round 1 / Round 2 实测结果 | 语义结论 |
| --- | --- | --- | --- |
| **`N01`** (`test_N01_negative_control_bypassing_core_allows_duplicate_claim`) | 绕过 `Core` 条件更新直接向 SQLite `ownership` 写入新 `dispatch-bad`，随后合法 `Core.claim` 发生重复认领 | `CASE N01` `status=ok`, `calls=0, launches=0`, `NEGATIVE_CONTROL duplicate_claims=2 surviving_owner_rows=1` | **语义未弱化；预期缺陷稳定复现** |
| **`N02`** (`test_N02_negative_control_raw_starter_allows_duplicate_launch`) | 绕过 `Core` 许可消费直接调用 `FakeStarter.submit()` 与经 `Core` 启动各一次 | `CASE N02` `status=ok`, `calls=2, launches=2`, `NEGATIVE_CONTROL duplicate_admissions=2 duplicate_starts=2` | **语义未弱化；预期缺陷稳定复现** |

---

## 3. FIX01 新增成员清单（纯增量，共 22 个方法）

- 新增测试辅助（4 个）：`_fix_evidence`、`_collide`、`_prove_stopped`、`_terminal_pair`
- 新增 F01/F02 回归（11 个）：`test_F01_T01`–`F01_T05`（5 个）、`test_F02_T01`–`F02_T06`（6 个）
- 新增 F03/F04 行为刻画（7 个）：`test_F03_T01`–`F03_T03`（3 个）、`test_F04_T01`–`F04_T04`（4 个）

**D02 独立裁决**：**`PASS`**（原 32 项测试的方法、断言、Fixture、故障注入、计数逻辑及双负向对照 100% 保持原语义）。
