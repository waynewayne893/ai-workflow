# D06 — Two-Round Isolated Reproduction Summary (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX04` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Script**: [reproduce.sh](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/D06-two-round-regression/reproduce.sh)
> **Summary JSON**: [test-results.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/D06-two-round-regression/test-results.json)

---

## 1. 隔离环境与复现方法

两轮完整回归均在全新独立工作目录中执行：
- 从固定提交 `5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842` 运行 `git archive` 导出，应用 [FIX04.patch](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/FIX04.patch)（`--whitespace=error`）；
- 核验 12 项原型 `SHA256SUMS` 与 4 份受保护权威文件零字节差异；
- 工具版本：`Python 3.12.16`、`SQLite 3.45.1`、`git version 2.56.1`。

---

## 2. 两轮执行结果对照

| 轮次 | 命令 | 退出码 | 用例统计 | 线程异常 / 超时 |
| --- | --- | --- | --- | --- |
| Round 1 | `python3 -B -m unittest discover -v` | `0` ([repro-1.exit](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/D06-two-round-regression/repro-1.exit)) | `88 PASS / 0 FAIL` (`50 + 18 + 8 + 12`) | `0` |
| Round 2 | `python3 -B -m unittest discover -v` | `0` ([repro-2.exit](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/D06-two-round-regression/repro-2.exit)) | `88 PASS / 0 FAIL` (`50 + 18 + 8 + 12`) | `0` |

Round 1 与 Round 2 的 50 项原测试行、`18` 项 FIX02 JSON、`8` 项 FIX03 JSON、`12` 项 FIX04 JSON 及两轮嵌套实例计数文件（[instance-counts-round-1.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/D06-two-round-regression/instance-counts-round-1.json)、[instance-counts-round-2.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/D06-two-round-regression/instance-counts-round-2.json)）**全部逐字段完全一致**。

---

## 3. 主 Fixture 与嵌套全量实例计数汇总（两轮完全一致）

由独立钩子脚本 [count_and_verify.py](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/scripts/count_and_verify.py) 直接拦截全局 `FakeStarter.submit`、`FakeStarter._start` 与 `FakeStarter.finish` 测得：

| 测试分组 | 测试数 | 主 Fixture 打印 (`calls / launches`) | 测试打印全量 (`total_calls / total_launches`) | 进程实测全量 (`submit / created`) | 单 Fake 实测峰值 `max_active_per_fake` |
| --- | --- | --- | --- | --- | --- |
| `original_50` (`test_atomic_state`) | `50` | `35 / 31` | — | `35 / 31` | `2`（见下方说明） |
| `fix02_18` (`test_fix02`) | `18` | `20 / 20` | — | `20 / 20` | `1` |
| `fix03_8` (`test_fix03`) | `8` | `9 / 9` | `25 / 25` | `25 / 25` | `1` |
| `fix04_12` (`test_fix04`) | `12` | `15 / 15` | `32 / 31` | `32 / 31` | `1` |
| **合计 (`discover` 全套)** | **`88`** | `79 / 75` | — | **`112 / 107`** | `1`（正常路径）/ `2`（N02 负向对照） |

**重要度量口径说明**：
1. 上表 `submit=112`、`created=107` 涉及 `fake_instances_touched=102`，均是**跨 88 个独立用例、跨各自独立 SQLite DB 与独立 FakeStarter 实例的累计总和**，**不代表并行活动数**。
2. 所有经由 `Core` 受控路径（包括全部 `fix02_18`、`fix03_8`、`fix04_12` 及 `original_50` 中的所有正向控制用例）测得的单 `FakeStarter` 活动实例峰值 `max_active_per_fake` 均为 `1`；唯一出现 `max_active_per_fake = 2` 的用例是原保护套件中的**既定负向对照用例** `test_atomic_state.AtomicMockTests.test_N02_split_check_and_unconditional_admission_double_starts`，该负向用例故意直接两次无防护调用 `fake.submit` 以证明未统一消费资格时才会双启动。
3. 在 `fix04_12` 中 `submit=32` 与 `created=31` 之差（`1` 次）源于 `test_T08` 对 `FakeStarter.configure(..., mode="in_flight")` + `drain(delivers=False)` 验证 `StartUnknown` 后清理在途表并安全释放。
