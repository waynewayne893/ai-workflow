# D02 · FIX01 原反例复现

先核对 [固定输入](fixed-inputs.json) 和 AGY-002 的 [原清单](../integration-agy-002/D11-SHA256SUMS)。清单 SHA-256 为 `f608cde814cf6ebc231daab84788818f2f26bd91f511e9f78fa4eaa837a8f767`，55 项读取校验成功，保留[逐项输出](before/review-manifest.txt)。读取了 AGY-002 的 D01、D05、D06、D08、D09 和 D10，沿用 D08 原探针、结果 JSON 和边界报告。

在修订前，将 `e9bd2a408e50850526bd40f9fda924367ecb44b4` 的工程文件从 Git archive 解包到独立目录。以 AGY-002 原测试文件运行 Node TAP，指定 `CANDIDATE_B2_ROOT` 为快照工程、`BOUNDARY_EVIDENCE_OUT` 为本次输出、`TMPDIR` 为临时状态目录。随后在未修改快照执行 b2、fix01、dsh.integration、dsh.integration-fix01 四套历史测试。历史基线 102/102，独立探针 10/10，两个进程退出码为 0。原审查断言通过代表 FIX01 缺陷得到复现。

| 探针 | 未修候选结果 |
| --- | --- |
| R03 | 可信待关联终态仍可让 Core 释放并让无检查点后继启动。旧证据可误绑到补投实例。in-flight 冲突可失去待关联资格。 |
| R04 | BLOCKED 撤销一过期，旧授权重新取得执行资格。 |
| R08 | A1/B1 可信反证未阻断释放。A2 旧 Journal 写回丢失事件并容许后继。B2 实际停止范围变化后仍释放。 |
| R09 | 部分预检可检测撤销。REPLAY 曾过早消费。在 Runtime 入口才发生的撤销仍产生启动。 |
| R10 | 自建 Capability 或 Transport 登记器可被接纳，Descriptor 深层值可变。 |

源码与结果使用[原探针](../integration-agy-002/D08-boundary-tests/independent-fix01-review.test.ts)、[原边界报告](../integration-agy-002/D08-boundary-tests/D08-independent-boundary-report.md)、[复现 TAP](before/independent.tap)、[复现原始 JSON](before/independent-results.json)、[102 项基线 TAP](before/original.tap)。
