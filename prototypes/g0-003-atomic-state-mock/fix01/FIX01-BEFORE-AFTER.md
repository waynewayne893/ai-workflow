# REVIEW-001 反例前后行为对比

使用 ZIP 内未修改的 `review_probe.py` 分别运行于固定候选和 FIX01。合成标识的随机值不作逐字节比较。判定依据为实际调用数、实际创建实例数、冲突、占用和对账结果。

| 原反例 | 固定候选 `08b06e14` | FIX01 | Fake 调用 / 实例前后 |
| --- | --- | --- | --- |
| F01 跨任务同 ID 异载荷 | 拒绝新 claim，原 Intent 未阻断，成功启动。 | 两个关联键进入待对账范围，旧 Intent 持有且阻断，原启动拒绝。 | 1 / 1 → 0 / 0 |
| F01 同任务未来版本 99 伴随同一当前 Attempt 异载荷 | 拒绝新 claim，原 Intent 未阻断，成功启动。 | 拒绝版本条件更新，识别当前绑定矛盾，原启动拒绝。 | 1 / 1 → 0 / 0 |
| F02 已 SUCCEEDED，之后低序号 FAILED | IGNORED，原终态可在停止证明后释放并允许新 Attempt。 | CONFLICT，原 SUCCEEDED 留存，停止证明后仍保持 RELEASE_PENDING，释放与后继认领均拒绝。 | 1 / 1 → 1 / 1 |
| F02 普通迟到 RUNNING | IGNORED，已确认终态保持，可按完整停止证据受控释放。 | 同一对照结果。 | 1 / 1 → 1 / 1 |
| F03 完整停止证据后旧 epoch 不再可查 | 新 epoch 查询 UNKNOWN，仍可显式释放。 | 同一行为。F03-T02、T03 另确认不完整证据和矛盾证据均阻断释放。 | 1 / 1 → 1 / 1 |
| F04 状态前置检查通过后且在入口接受前发生冲突 | Intent blocked，Fake 创建实例并发生 StartUnknown，原所有权 HELD。 | Fake 入口实际被调用，SQLite 写者序列化下重新校验拒绝，合成实例为 0，原所有权 HELD。 | 1 / 1 → 1 / 0 |

F03 与 F04 是局部 Mock 刻画。F04-T03 的相反顺序证实，已接受的在途请求还可能交付一次。F04-T04 保留在途未知的旧占用。计数口径沿用 Fake 方法实际进入和实例实际创建。 [固定候选探针原始输出](evidence/probe-before.stdout.txt) · [FIX01 探针原始输出](evidence/probe-after.stdout.txt) · [独立复核原始输出](evidence/review-001/review_probe.stdout.txt) · [测试映射](FIX01-TEST-MATRIX.md)
