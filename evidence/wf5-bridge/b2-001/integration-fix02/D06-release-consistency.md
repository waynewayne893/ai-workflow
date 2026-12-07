# D06 · Journal and Release Consistency

在回调前绑定 Journal、Runtime ledger、Core 和当前权限 revision。Bridge 通过条件 Journal 更新合并事件及观察，返回绑定此次版本的释放见证。Core 独立对账、比较终态并核验相同实例与 Epoch 的停止范围。在 Core store 条件提交处再次验证见证和授权。六范围为 instance、process tree、background jobs、child agents、remote runs 和 other writers。

I2-D 对 A1/A2 注入可信矛盾，在 Journal 重开后检查原始事件全在、冲突留存、Core 仍持有、后继被拒绝。I2-E 对 B1 注入 Core 对账期间的反证。I2-F 对 B2 在停止验证后改变范围，包含变回原值的情况。I2-G/H 检查最终授权、条件提交重入、重复释放及其他任务对照。所有测试证据从两轮 TAP 独立提取且一致。

明确区分提交前与提交后的可信反证。已完成的释放发生后，绑定到原实例和 Epoch 的可信矛盾记录 `POST_RELEASE_CONTRADICTION`，保留审计和后继隔离。已发生的行为不被追溯撤回。该规则仅向 B2-T11 和 FIX01-B02 增加审计字段。

见 [Bridge](../../../../experiments/wf5-bridge-b2/src/bridge.ts)、[Core](../../../../experiments/wf5-bridge-b2/src/core.ts)、[条件提交](../../../../experiments/wf5-bridge-b2/src/store.ts) 和 [结果](D10-results.json)。
