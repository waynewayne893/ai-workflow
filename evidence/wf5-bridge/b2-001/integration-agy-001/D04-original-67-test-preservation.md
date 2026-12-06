# D04 — Original 67-Test Preservation (`WF5-BR-B2-INTEGRATION-AGY-001`)

> **Dimension Verdict: `PASS`**
> 依据：[verify_67_preservation.py](scripts/verify_67_preservation.py) · [D04-original-67-preservation.json](D04-original-67-preservation.json)

---

## 1. Test & Bridge Source Byte Preservation vs FIX01 (`06eb9ce0...`)

以下全部 14 项核心源码与原有测试文件（共 4 项测试文件 + 10 项核心源码）从 `06eb9ce04e0aac9499aee8243e4235a40f9ec87d` 继承到候选提交 `7dee54ff4b84439b08dc3c89699f862cef24a15c`，经逐字节比对 **100% 未修改、未删减、未弱化**：

| File | Size (Bytes) | SHA-256 (Candidate == FIX01) |
| --- | ---: | --- |
| `experiments/wf5-bridge-b2/test/b2.test.ts` | 25,775 | `311d81198928ce120bfcc18fc3eba447713e0e979b7d9bae0f103009323d3ef1` |
| `experiments/wf5-bridge-b2/test/fix01.test.ts` | 16,183 | `c616060e81befe41b0117cd9f7bc3bad59df43039862b24b977a204cf50fe035` |
| `experiments/wf5-bridge-b2/test/fixtures.ts` | 7,722 | `67d82f715b5db4a82078ded15db723e93347849f4b332ed1123d2e00953ba7e3` |
| `experiments/wf5-bridge-b2/test/restart-child.ts` | 414 | `5c659923f67259c31a7a293cdfd995c623442e40c8740e4d290c2ff975f89c86` |
| `experiments/wf5-bridge-b2/src/{bridge,capabilities,checkpoint,core,events,interfaces,model,receipt,runtime,store}.ts` (10 files) | — | 全部 10 项逐字节一致（完整哈希见 `D04-original-67-preservation.json`） |

（精确字节数与哈希见 [D04-original-67-preservation.json](D04-original-67-preservation.json)）。

---

## 2. Semantic & Structured Result Comparison (67 / 67 Cases)

脚本 [verify_67_preservation.py](scripts/verify_67_preservation.py) 从本轮两轮独立 TAP 输出解析全部 67 条 `# B2_RESULT` / `# FIX01_RESULT` 结构化 JSON 记录，逐项核对 `name`、`counters`、`details`、`decisions`、`entries` 和 `events`：

| Comparison Target | Compared Count | Mismatches | Result |
| --- | ---: | ---: | --- |
| 本次 Round 1 vs Round 2（67 项全字段） | 67 | **0** | **IDENTICAL** |
| 本次 Round 1/2 vs `fix01/test-results.json`（Codex FIX01 两轮） | 67 | **0** | **IDENTICAL** |
| 本次 Round 1/2 vs `agy-002/D04-independent-test-results.json`（AGY-002 两轮） | 67 | **0** | **IDENTICAL** |
| 本次 Round 1/2 原 B2 42 项 vs `fix01/original-42.tap`（`name`, `counters`, `details`） | 42 | **0** | **IDENTICAL** |
| 本次 Round 1/2 全量 88 项指令与结构化载荷 vs `integration-001/D07-runs/round-{1,2}/suite.tap` | 88 | **0** | **IDENTICAL** |

保留的每轮 67 项汇总计数（完全匹配历史基线）：
- `start_request_count`: **61**
- `created_instance_count`: **53**
- `side_effect_count`: **53**
- `blocked_operation_count`: **113**
- `journal_recovery_count`: **9**
- `max_concurrent_instances`: **1**
- 分组数量：`B2-*` **42 项** + `FIX01-*` **25 项** + `INT-A–U` **21 项** = **88 项 / 轮**。
