# D05 · Capability Revocation and Effective Eligibility

Support、Evidence、Availability、Admission 仍逐维输出。Effective Execution Eligibility 用当前通过的独立观察、决策和资源证据计算。记录校验作用域、登记角色、对象和内容绑定、签发或观察时间和有效区间。可接受预先签发或在一个已经开始的有效区间内签发的记录。可信当前时钟用于决定是否已签发及当前生效区间。边界按 `[valid_from, valid_until)`。

当前输入无法区分明确撤销与临时限制。固定权威首次观测到可信 BLOCKED 在其窗口生效时，将撤销写入独立 Mock 历史，以 operation、environment、adapter、adapter version、runtime version 隔离。撤销窗口结束不会恢复旧 ALLOWED 的有效执行资格。较新独立签发且当前有效的 ALLOWED 可为同一范围恢复资格。合成控制器保留重开所需撤销历史。没有在有效窗口观测到的 BLOCKED 不会由事后读到的单条过期记录伪造为当时已见的撤销历史。

I2-I 与 IFIX-E/F 验证前一刻、生效、有效期内、到期和重开，以及作用域隔离、新授权和独立角色。IFIX-G/H 与 I2-K/L 验证实际 START、RESUME 和 REPLAY。测试中改变原 IFIX-E/G/H 的恢复输入，为现有 Mock 保守政策，正式 J05 尚未冻结。见 [资格源码](../../../../experiments/wf5-bridge-b2/src/dsh/capabilities.ts) 和 [机器结果](D10-results.json)。
