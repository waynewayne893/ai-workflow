# Capability, Session Identity and Current Stop Evidence

## D04 · J05 候选资格

候选规则独立检查签发或观测时间、生效区间和当前可信时间。签发与区间开始无固定先后限制，有效撤销在生效区间内优先阻断，过期、未来签发、非法窗口和互相矛盾的记录保守处理。本地角色登记依赖独立 Mock 主体和不可伪造的进程内对象引用，并把有效记录绑定到角色、来源引用、操作、环境、适配器和 Runtime 版本。静态 Descriptor 自引、仅凭不同引用和复制的记录均不能通过。 [IFIX-E、F](../../../../experiments/wf5-bridge-b2/test/dsh.integration-fix01.test.ts)

Support、Evidence、Availability、Admission 分开记录。Effectiveness 检查同时需要可用、准入、必要资源和既有门禁。仅对 deepseek-harness Mock 路径生效。START 使用 start 资格，RESUME 同时使用 resume 和 start，REPLAY 使用 start 并保留既有对账、幂等和重投约束。缺配额、费用或审批在 Mock Intake 前阻断。人工/模型权威和正式时钟策略由联合协议裁定。 [IFIX-G、H](../../../../experiments/wf5-bridge-b2/test/dsh.integration-fix01.test.ts)

## D05 · J02 缺失 Session

明确给出且正确匹配的 Session 可以关联当前绑定。缺少 Session 的真实 Wire 响应需要独立 Mock Transport 发布的配对记录。配对绑定原请求的 Session、具体响应对象及其内容、方法、当前绑定及相关性判定。复制、修改、方法或 Session 不匹配以及自报关联均拒绝。initialize 和 shutdown 为 Runtime 范围，缺少可信绑定的响应保持 UNKNOWN 并清空 binding，且无当前 Dispatch 引用。匹配后仍沿用 FIX01 对进程内来源和当前投影的验证。 [IFIX-I、J](../../../../experiments/wf5-bridge-b2/test/dsh.integration-fix01.test.ts)

## D06 · 停止与 FX06

FX06 的 obs-2 各自表示后台任务或其他写入方的 UNKNOWN，第二条观测不继承第一条的进程树 STOPPED 或远端运行 ACTIVE。保留六域、原始 SOURCE、evidence_ref、时间、unknowns 及测试来源。Bridge 释放前重取当前绑定及范围，UNKNOWN、ACTIVE 或 epoch 不匹配都会阻断本次证据提交。SyntheticCore 再独立核验。历史停止事实继续可审计，J03 的不可逆历史停止证明及回收政策待正式裁决。 [衍生 Fixture](D06-normalized-fixtures.json) · [IFIX-K、L](../../../../experiments/wf5-bridge-b2/test/dsh.integration-fix01.test.ts)
