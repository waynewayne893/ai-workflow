# D03 — 两轮独立 50 项测试复现与历史探针重放报告

- **Machine Evidence**: [D03-machine-results.json](./D03-machine-results.json)
- **Round 1 Raw Logs**: [repro-1.stdout.txt](./repro-1.stdout.txt) · [repro-1.stderr.txt](./repro-1.stderr.txt) · [repro-1.meta.json](./repro-1.meta.json)
- **Round 2 Raw Logs**: [repro-2.stdout.txt](./repro-2.stdout.txt) · [repro-2.stderr.txt](./repro-2.stderr.txt) · [repro-2.meta.json](./repro-2.meta.json)
- **Historical Probe Replay**: [historical-probe-orig.stdout.txt](./historical-probe-orig.stdout.txt) · [historical-probe-fix01.stdout.txt](./historical-probe-fix01.stdout.txt)

---

## 1. 隔离运行环境与运行一致性

| 运行轮次 | 执行命令 | 运行环境 | 退出码 | 源码前后哈希一致 / `__pycache__` | 用时 (s) | `stdout` SHA-256 |
| --- | --- | --- | ---: | --- | ---: | --- |
| **Round 1** (`repro-round-1`) | `/opt/pyenv/versions/3.12.16/bin/python3 -B -m unittest discover -v` | Python `3.12.16` / SQLite `3.45.1` | `0` | `True` / `[]` | `5.2707` | `93fe2a00653c6ef207384709703d8ef72b0a1dc61560a8f3a8d313aee156a46f` |
| **Round 2** (`repro-round-2`) | `/opt/pyenv/versions/3.12.16/bin/python3 -B -m unittest discover -v` | Python `3.12.16` / SQLite `3.45.1` | `0` | `True` / `[]` | `5.1418` | `93fe2a00653c6ef207384709703d8ef72b0a1dc61560a8f3a8d313aee156a46f` |

- 两轮独立运行的全部 50 项用例状态、`FAKE_STARTER` 逐项 `calls`/`launches` 及 `FIX01_CASE` 结构化字段 **100% 一致**。
- 与 FIX01 仓库留存的 `fix01/evidence/suite-final.stdout.txt`、`case-results.json` 以及 `review-001/unittest.stdout.txt` 的原 32 项计数比较均为 **0 差异**。

---

## 2. 独立解析分组汇总与对照核验

直接解析两轮原始 `stdout` 与 `stderr`（不直接采信提交者文档汇总值）：

| 分组 | 独立实测用例数 | 实测 Passed | 实测 `Fake calls` | 实测 `Synthetic instances` | Codex 对照值 | 偏差 |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| 原正向及故障测试 (`A01–A12`, `S01–S18`) | 30 | 30 | 20 | 18 | 30 项, `20 / 18` | **0** |
| 原负向对照 (`N01–N02`) | 2 | 2 (预期缺陷复现) | 2 | 2 | 2 项, `2 / 2` | **0** |
| 新增 F01/F02 回归 (`F01-T01..T05`, `F02-T01..T06`) | 11 | 11 | 7 | 7 | 11 项, `7 / 7` | **0** |
| 新增 F03/F04 行为刻画 (`F03-T01..T03`, `F04-T01..T04`) | 7 | 7 | 6 | 4 | 7 项, `6 / 4` | **0** |
| **合计** | **50** | **50** | **35** | **31** | **50 项, `35 / 31`** | **0** |

> **关键说明**：`50/50 ok` 且无差异仅证明作者自带测试在本地环境稳定可复现；如 [D04-D07-f01-f04-matrix.md](../D04-D07-f01-f04-matrix.md) 所示，自带套件未覆盖 `Event` 与 `Runtime Observation` 之间的跨来源终态矛盾，因此高通过率不能抵消 D05 发现的核心不变量缺陷。

---

## 3. 历史 `review_probe.py` 孤立重放记录

- 在 `08b06e14` 上重放 `review_probe.py`（`historical-probe-orig.stdout.txt`，SHA-256 `4e2c2fda...`）：重现旧候选下 F01 不阻断原绑定、F02 低序号 `FAILED` 被忽略后仍可释放接管、F04 前置检查后竞争仍多启动 1 个实例（`fake counts (1, 1)`）。
- 在 `523cd95a` 上重放 `review_probe.py`（`historical-probe-fix01.stdout.txt`，SHA-256 `231b78d2...`）：与 `fix01/evidence/probe-after.stdout.txt`（`23373bcd...`）的差异仅来自随机生成的临时目录名与 `uuid4()` runtime epoch；原探针仅测 Event-vs-Event 且自身声明无断言，**仅作历史对比参考，不作为 FIX01 已完全修复之证明**。
