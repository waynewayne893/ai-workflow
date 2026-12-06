# D03 — Two-Round Independent Reproduction Summary (`WF5-BR-B2-INTEGRATION-AGY-001`)

> **Dimension Verdict: `PASS WITH NOTES`**
> 依据：[reproduce_two_rounds.sh](reproduce_two_rounds.sh) · [Round 1](round-1/) · [Round 2](round-2/)

---

## 1. Execution & Environment

两轮独立复现均在互不干扰的全新隔离目录执行（从固定 M03 父提交 `4b8b92226e727385abc288f994b86e51ee0e4cef` 解包 `git archive`，应用 `D12-source.patch` (`582b596b206f053206adba2c783a30bce50c3940f8f9467266c0d61124de9c82`)，独立设置 `TMPDIR` 运行 `node --test --test-concurrency=1 --test-reporter=tap test/b2.test.ts test/fix01.test.ts test/dsh.integration.test.ts`）。

| Item | Antigravity Review Env | Codex Candidate Env (`integration-001`) | Notes |
| --- | --- | --- | --- |
| OS Kernel | `Linux 6.18.65 x86_64` | `Linux 6.18.64 x86_64` | 独立云端 VM |
| Node.js | `v22.23.5` (built-in type stripping) | `v24.22.3` | 两版均在零安装下运行全量 `.ts` 测试 |
| TypeScript (`tsc`) | **`UNVERIFIED`** (not installed) | **`UNVERIFIED`** (not on PATH) | 未安装新组件，保留 `INT-R04` |
| Python / jsonschema | `Python 3.12.16` / `jsonschema 4.26.0` | `Python 3.12.14` / `jsonschema 4.26.0` | 预装于 `/opt/pipx/venvs/check-jsonschema/` |
| Git | `2.56.1` | `2.56.1` | 一致 |

---

## 2. Two-Round Test Results

| Metric | Round 1 | Round 2 |
| --- | --- | --- |
| Start / End UTC | `2026-12-06T14:40:56Z` – `14:41:09Z` | `2026-12-06T14:41:09Z` – `14:41:22Z` |
| Exit Code | `0` | `0` |
| TAP Total / Pass / Fail | `88 / 88 / 0` (42 B2 + 25 FIX01 + 21 INT-A–U) | `88 / 88 / 0` (42 B2 + 25 FIX01 + 21 INT-A–U) |
| Cancelled / Skipped / Todo | `0 / 0 / 0` | `0 / 0 / 0` |
| `suite.tap` Bytes & SHA-256 | `114,463` bytes (`6ebbeff3454337cdcd98dc7b81a6918a6b68ad1f918175b5f7e691543ae0aa71`) | `114,451` bytes (`2d8ce077aa3e53be57f42dc74b66a08f602100fb32324763eec209d91939ed13`) |
| `suite.stderr` Bytes | `0` (`e3b0c442...`) | `0` (`e3b0c442...`) |
| `source_files_unchanged` | `true` | `true` |
| `tmpdir_scenario_count` | `82` | `82` |

> **Notes**:
> 1. 两轮 `suite.tap` 字节数微小差异（12 bytes）来自 Node TAP 测试耗时字段（`duration_ms`），全部 88 项测试名、状态与结构化 `# B2_RESULT` / `# FIX01_RESULT` 载荷在两轮之间及与 Codex `integration-001` 之间均 **0 差异**。
> 2. 完整 TypeScript 编译期类型检查因环境无 `tsc` 保持 **`UNVERIFIED`**（`INT-R04`）。
> 3. **重要审查纪律说明**：基线套件 88/88 通过**不代表无核心缺陷**；独立边界反例（[D07](../D07-boundary-tests/D07-boundary-tests-report.md)）复现了跨来源矛盾终态绕过冲突检测并导致错误释放与非法接管等严重缺陷。
