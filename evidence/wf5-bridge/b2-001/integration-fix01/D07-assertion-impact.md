# Original 88-Test Preservation and Impact

原 B2 的 42 项及 Bridge FIX01 的 25 项测试源码均保留，原 67 项 TAP 结构化记录在两轮完整执行中逐项相同。原集成 21 项测试均保留，以下两项仅修订错误前提。

| 用例 | 原断言 | 新断言及原因 | 工程行为 |
| --- | --- | --- | --- |
| INT-L | FX06 远端用例的两个观测都报告 remote_runs ACTIVE。 | obs-1 报告 ACTIVE；obs-2 根据 M03 原始来源表达其他写入方 UNKNOWN，且不重报 ACTIVE。后台任务用例的 obs-2 同样不延用先前的 process_tree STOPPED。六域和 UNKNOWN 阻断断言保留。 | 纠正了合成例件描述，保持停止门禁。 |
| INT-Q | 无来源句柄也可获得 AVAILABLE/ALLOWED，且 `observed_at < valid_from` 即错。 | 对登记来源签发的观察和决定分别验身份及时间窗；可在生效点前签发，未来签发、尚未生效、过期和不匹配版本仍保守拒绝。 | 修订了历史候选的取证与准入语义。 |

新增 14 项 IFIX-A–N 使用固定原负向样例导出的安全预期。两个隔离目录中每轮的源码补丁均从固定父提交重建并验证，原 88 项名称及逐项结果均保留。 [逐项影响矩阵](D07-original-88-impact.json) · [双轮结果](D09-results.json)
