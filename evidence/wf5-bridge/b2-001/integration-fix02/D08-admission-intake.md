# D08 · Admission / Intake Boundary

| 时点 | 可验证结果 |
| --- | --- |
| 预检或持久 Intent 后、资格尚未消费 | 撤销后拒绝接受。可以持有 Intent 供对账。已知未发送无 Runtime request、实例或副作用。 |
| REPLAY 对账中 | 重新检查权限、待关联证据和权属。撤销时 eligibility 拒绝、`replay_used` 保持 false。 |
| 资格消费后、Runtime 接受前 | Journal 事实已持久提交。后续撤销或丢失回执可能阻止 ledger 接受，仍不得恢复已消费资格。 |
| Runtime 接受后 | ledger 已持久记录接受。应答丢失时返回 UNKNOWN，由对账证明已经存在的实例。撤销后的取消和对账仍按各自控制流程判断。 |

I2-K 注入持久 Intent、RESUME 读取、Runtime 入口和写入提交点附近的撤销。I2-L 对照对账期撤销、资格消费后撤销和回执丢失，按各自落盘点核对 `replay_used` 与计数。I2-M 核对接受后撤销和丢失应答仍保存一个且仅一个实例。没有依赖新增轮询、补投次数或调度器。见 [用例](../../../../experiments/wf5-bridge-b2/test/dsh.integration-fix02.test.ts) 和 [机器结果](D10-results.json)。
