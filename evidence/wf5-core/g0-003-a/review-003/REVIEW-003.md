# WF5-CORE-G0-003-A-REVIEW-003

**REQUEST CHANGES · READY FOR STRATEGIC REVIEW**

授权 `WF5-DEC-20261206-009`。Codex 独立复核 Antigravity 的 FIX03 增量。候选 `5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842`，直接父提交 `a51aa63165a86c26e1b4c079e9cc9647b130c199`，Tree `1abf3b81182f644a57965553119f015c9b433638`。上一轮独立审查 `2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e`。正式 main `ed637c00109c206803b13dba512c190bf22c820f`。

FIX03 修复了 AGY-002 识别的同一 Core 写入失败与释放竞争。保护区仍从观察取得之后才开始。存在同一个 Core 已取得可绑定的明确活动反证，随后继续依据旧的停止证明提交释放的情况。两轮独立定向观察一致，故不能建议当前限定验收。

## 核验范围

使用现有 Cloud 环境，Python 3.12.14、SQLite 3.53.1、Git 2.56.1。从固定 Git 对象归档，独立 SQLite 临时目录和单独本地候选。候选分支在起止读回一致，未见相应运行中的 Actions 或开放 PR；平台外不可见执行仍为 UNKNOWN。两轮完整测试及定向测试均在隔离目录内执行，原候选和正式契约未编辑。

FIX03 远端证据清单 44/44、原型清单 11/11、AGY-001 26/26、AGY-002 45/45。FIX03.patch SHA-256 为 `d4d63a3d9bc09af54853b17da3bab166e5928fe62c48c4759302a30996e63da9`。补丁应用到固定 FIX02 后原型逐字节匹配。atomic_state.py、test_atomic_state.py、test_fix02.py 与 FIX02 各自逐字节一致。正式共享契约 blob 不变 `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8`。

## 同一 Core 的保证和缺口

| 路径 | 实际观察 | 裁决 |
| --- | --- | --- |
| AGY2-P01 / evidence 写入先开始 | SQLite 写失败回滚后，同一 mutex 内登记未确认状态。竞争释放结束于 Denied。精确重试成功持久化冲突，内存项清除，数据库仍阻断。 | PASS |
| AGY2-P02 / release 检查和事务 | mutex 覆盖未确认证据检查到 SQLite 完成。已进入受保护区的证据写入及其确认不会在两者中间穿过。释放确实先进入保护区时，后续旧事件为 STALE。 | PASS |
| FIX03-R03/T06 / 已取得的观察尚未受保护 | 定向探针在 `FakeStarter.observe` 返回后、`_persist_evidence` 原方法进入前通过屏障暂停。活动反证属于同一 epoch、实例、发送资格。释放检查读到空的未确认记录并完成 SQLite，状态成为 RELEASED。恢复后证据收到 Denied，Journal 没有记录该反证。 | REQUEST CHANGES |
| 真实 release-first 对照 | 释放完成后才开始对账，当前 grant 检查拒绝，对 Fake 来源的读取次数为 0。证据先完成的对照保持 RELEASE_PENDING、blocked=1。 | PASS |
| 线程及异常 | 定向场景全部完成。非存储 ValueError 原样传播，mutex 释放且无未确认登记；之后常规释放成功。候选两次固定套件无线程异常或超时。 | PASS WITH NOTES |

上述缺口发生在同一进程、同一个 Core；它不依赖重启、多 Core 或真实 Runtime。与合法 Order B 的差别在于来源已返回可信 RUNNING 反证，而旧的停止证明仍能先被用来释放。影响是占用已清除和反证丢失。本探针未启动后继实例。该用例的退出码 0 代表定向证据采集完成，结构化安全断言为 FAIL。

现有实现依据 mutex 获取顺序串行化**处理**和释放事务。它没有承诺观察取得顺序等于处理顺序。SQLite 只能读取已持久的证据，无法在提交时补见这一内存窗口。本复核建议将已有同绑定反证的登记或接纳纳入释放可见的排序规则，并保留真正 release-first 的完成路径。复核未实施更改。

独立的 `WF5-DEC-20261206-007` 原文未在本次固定候选、AGY-002 包或已提供附件中找到，原文级映射记为 UNVERIFIED。以上 R03/T06 裁决以 `WF5-DEC-20261206-009` 明示的观察接纳边界及实测顺序为依据；原 P01/P02 的更窄结论独立成立。

## 结果、计数及历史

两轮完整测试各 **76 PASS / 0 FAIL**，覆盖 50 原测试、18 FIX02、8 FIX03。原 68 项逐用例观测与 FIX02 已发布结果一致。AGY-001 原 28 组重新回放，归一化摘要 28/28 一致。D05-02/03/04 均保持原 Dispatch、RELEASE_PENDING、blocked=1，各 1 次 Fake 调用、1 个实例；D06-C2 两种证据状态均未放行。

每轮打印的主 fixtures 合计 63 次调用、59 个实例。额外全量计数测量调用真实的 `FakeStarter.submit` 和 `_start`，包括嵌套 fixtures，得 79 次调用、75 个实例。其中 FIX03 八项打印 8/8，实际累计 24/24。原 50 项和 FIX02 18 项的打印与测量一致。这些为跨独立用例累加值，不能用于声明活动峰值。FIX03 的 `max_active_observed` 初始设 1 且未采样，其断言只验证常量，不足以证明峰值。

保留原始 stdout/stderr、退出码及测试命令。原 AGY-002 双向等待钩子与新 mutex 机制不兼容。本轮使用可单向推进的独立屏障、实际 SQLite 触发器和完成顺序检查，未修改历史证据。两个 mutation 均只改隔离副本：FIX02 基线在 F03_01–05 失败，其中 F03_05 的工作线程非受控 AssertionError 破坏握手，不能被当作完成的语义反例。只移出 release 的 mutation 两次均在 F03_03、F03_04、F03_06 失败。后者的额外线程竞赛结果与执行者报告不同，压力用例允许两种线性化顺序，因此不同调度可能产生额外失败。

## 八项 FIX03 测试逐项阅读

| 用例 | 可用证据及边界 |
| --- | --- |
| F03_01 | 实际 Runtime 冲突 Journal 写入失败、阻断、精确重试。除了锁探针，还验证 RELEASE_PENDING 和零后继认领。 |
| F03_02 | 与 F03_01 对应的 Event 写入失败，能验证持久化后保持阻断。 |
| F03_03 | A 实测锁覆盖释放事务，但在释放期间返回 RUNNING，仍预期释放成功。未固定“观察返回早于释放提交”。B 验证证据先进入的重试路径。 |
| F03_04 | A 记录 release 先完成、Event 后写并 STALE；B 验证精确 Event 重试后的持久冲突。 |
| F03_05 | 同时覆盖已提交冲突的回执丢失与干净证明的回执丢失。精确重试解除内存不确定，前者仍阻断，后者可释放。mutation 路径的线程断言会中断信号，不能只看失败计数。 |
| F03_06 | 十个 nested 场景实际检查所有权和回执，能验证若干处理顺序。对 RUNNING 场景未记录观察取得时点，无法排除已经取得反证后放行。 |
| F03_07 | 验证 Fake 读取在锁外及四个线程完成。注释列了 cancel，但 ops 实际只包含 reconcile、event、fence、release；没有并发 cancel 的证据。 |
| F03_08 | 相关边界按预期。独立 Core 不共用内存证据，已提交冲突可重开，释放后旧事件不污染后继。它未实测崩溃前未提交观察的恢复。 |

多 Core、跨进程未持久观察、真正释放后的安全事件处置、D06-SPLIT-EDGE、分布式协调及真实 Runtime 仍为后续协议或已登记范围。Shared Contract 仍为 0.3.0-draft / NOT FROZEN。Real Runtime / Production Deployment 保持 BLOCKED。

远端写入 0，未创建 PR、改 Issue 或调用其他 Agent。使用现有订阅路径，实际资源消耗 UNKNOWN。独立复核完成，人工验收 pending，远端交付未开始，等待适用授权与推送核验。
