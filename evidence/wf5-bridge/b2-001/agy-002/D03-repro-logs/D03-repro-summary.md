# D03 — FIX01 两轮独立复现运行摘要 (67 项测试)

- Node.js 版本: `v22.23.5`（FIX01 报告为 `v24.22.3`；本环境无 Node 24 且禁止安装升级，使用预装 `v22.23.5` 原生类型剥离）
- 静态审计: `src/` 与 `test/` 仅导入 `node:*` 内置模块及本地 `.ts`/`.json`，无网络调用，写入全部位于隔离 `TMPDIR`。

| 轮次 | 命令 | 退出码 | PASS / FAIL | stdout SHA-256 | stderr 字节数 | 源码 23 文件零变化 |
| --- | --- | ---: | --- | --- | ---: | --- |
| Round 1 | `TMPDIR="/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4/scratch/wf5-br-b2-agy-002/repro-run-1/tmp" node --test --test-concurrency=1 --test-reporter=tap test/b2.test.ts test/fix01.test.ts` | 0 | 67 / 0 | `c1053c43e77214c0f134771c63a116621e229b4e314cc219989abd783e3b2cfe` | 0 | True |
| Round 2 | `TMPDIR="/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4/scratch/wf5-br-b2-agy-002/repro-run-2/tmp" node --test --test-concurrency=1 --test-reporter=tap test/b2.test.ts test/fix01.test.ts` | 0 | 67 / 0 | `fe10a69ef8ec8cca6e9e82ab0b43075a62b8a450001dfdd95cd243d96c24140c` | 0 | True |

## 独立计数与一致性对比
- 两轮 67 项机器可读结果完全一致: **True**
- 67 项逐用例 (`counters`/`details`/`decisions`) 与 FIX01 `test-results.json` 完全一致: **True**
- 总计 (67 项): `start_request_count=61`, `created_instance_count=53`, `side_effect_count=53`, `blocked_operation_count=113`, `journal_recovery_count=9`, `active_instance_count=19`, `max_per_global_key=1`
- 原 42 项计数 (35/27/27/86/8/15/峰1) 与原候选 `c5ba2401` 完全保持: **True**
- T15 子进程退出码: Round 1 `[71, 72, 72]`, Round 2 `[71, 72, 72]`
