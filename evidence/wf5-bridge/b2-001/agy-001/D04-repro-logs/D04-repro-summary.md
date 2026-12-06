# D04 — 两轮独立复现执行摘要

- Node.js 版本: `v22.23.5` (原执行者为 `v24.22.3`；因隔离环境未预装 Node 24 且禁止安装/升级依赖，采用已有 `v22.23.5` 原生类型剥离运行)
- 原始候选静态审计: 仅导入 `node:*` 内置模块，无网络调用，写入全部位于隔离 `TMPDIR` 下独立随机子目录，子进程仅调用 `process.execPath` 执行 `test/restart-child.ts`。

| 轮次 | 命令 | 退出码 | PASS / FAIL | stdout SHA-256 | stderr 字节数 | 源码未篡改 |
| --- | --- | ---: | --- | --- | ---: | --- |
| Round 1 | `TMPDIR="/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4/scratch/wf5-br-b2-agy-001/repro-run-1/tmp" node --test --test-concurrency=1 --test-reporter=tap test/b2.test.ts` | 0 | 42 / 0 | `424a3ca2956378419a00b481c0b5929faa3d71c7ecbc14dd8d85e554afd520cb` | 0 | True |
| Round 2 | `TMPDIR="/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4/scratch/wf5-br-b2-agy-001/repro-run-2/tmp" node --test --test-concurrency=1 --test-reporter=tap test/b2.test.ts` | 0 | 42 / 0 | `42ed02a5e1e2e335ae633bec38a15f5cdadcfcd3d3144adf22bcc4aef2b739ec` | 0 | True |

## 与原执行者基线对比
- 两轮 `B2_RESULT` 机器输出完全一致: **True**
- 42 项逐测试 `counters`/`details`/`decisions` 与原 `test-results.json` 完全一致: **True**
- T15 子进程退出码: Round 1 `[71, 72, 72]`, Round 2 `[71, 72, 72]`
- Round 1 stderr: `(empty)`
- Round 2 stderr: `(empty)`
