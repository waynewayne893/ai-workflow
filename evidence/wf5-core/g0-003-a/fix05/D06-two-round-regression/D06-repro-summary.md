# D06 — Two-Round Full Regression & C6 Measurements (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX05` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Script**: [reproduce.sh](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D06-two-round-regression/reproduce.sh)
> **Summary JSON**: [test-results.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D06-two-round-regression/test-results.json)

---

## 1. 两轮完全隔离执行摘要

两轮复现均从固定 `FIX04` (`87b94eff015c24b626a8ef51102901607fc1d9a2`) `git archive` 导出至独立目录，应用 `FIX05.patch`，校验证明 `SHA256SUMS` 与全部 5 项受保护基准文件零字节差异，并使用各自独立的 `TMPDIR` 运行（环境：`Python 3.12.16`、`SQLite 3.45.1`、`git version 2.56.1`）：

| 轮次 | 执行命令 | 退出码 | 结果 (`50+18+8+12+14`) | 线程异常 / 超时 / 失败 / 跳过 |
| --- | --- | --- | --- | --- |
| Round 1 | `python3 -B -m unittest discover -v` | `0` ([repro-1.exit](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D06-two-round-regression/repro-1.exit)) | **`102 PASS`** | `0 / 0 / 0 / 0` |
| Round 2 | `python3 -B -m unittest discover -v` | `0` ([repro-2.exit](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D06-two-round-regression/repro-2.exit)) | **`102 PASS`** | `0 / 0 / 0 / 0` |

两轮原始 `repro-{1,2}.stdout` 的全部结构化行及两轮独立 C6 测量输出 ([instance-measurement-round-1.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D06-two-round-regression/instance-measurement-round-1.json)、[instance-measurement-round-2.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D06-two-round-regression/instance-measurement-round-2.json)) **100% 逐字段一致**。

---

## 2. 按套件分解与 C6 实际实例度量明细（两轮完全一致）

由 [measure_and_verify.py](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/scripts/measure_and_verify.py) 挂钩 `FakeStarter.__init__`、`submit`、`_start` 与 `finish`（含嵌套隔离 Fixture）测得：

| 测试分组 | 用例数 | `Fake submit` | 创建合成实例 (`_start`) | 构造 `Fake` 对象 | 参与调用/创建 `Fake` 对象 | 创建 / 结束采样 | 受控单 Fake 峰值 / 单 Fake 同任务峰值 |
| --- | ---: | ---: | ---: | ---: | ---: | :---: | :---: |
| `test_atomic_state` (`original_50`) | `50` | `35` | `31` | `53` | `32` | `31 / 8` | `2 / 2`（仅因负向对照 `N02`） |
| `test_fix02` (`fix02_18`) | `18` | `20` | `20` | `20` | `18` | `20 / 19` | `1 / 1` |
| `test_fix03` (`fix03_8`) | `8` | `25` | `25` | `23` | `23` | `25 / 24` | `1 / 1` |
| `test_fix04` (`fix04_12`) | `12` | `32` | `31` | `30` | `29` | `31 / 28` | `1 / 1` |
| `test_fix05` (`fix05_14`) | `14` | `38` | `36` | `34` | `34` | `36 / 32` | `1 / 1` |
| **全套合计 (`102` 项)** | **`102`** | **`150`** | **`143`** | **`160`** | **`136`** | **`143 / 111`** | 受控全部 **`1 / 1`** · `N02` **`2 / 2`** |

注：`fix03`、`fix04`、`fix05` 测试日志打印的 `total_calls / total_launches`（`25/25`、`32/31`、`38/36`）与进程实测 `submit / created` **完全相等**。全部 `150` 次提交与 `143` 个创建实例均按用例跨独立 SQLite 库与独立 Fake 实例累计汇总；按照阶段 C6 要求明确声明：**累计实例总数与单 Fake 活动峰值均不代表已验证跨 Fake、跨宿主或真实全局分布式并发上限**。
