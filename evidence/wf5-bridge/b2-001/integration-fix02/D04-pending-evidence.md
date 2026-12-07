# D04 · Pending Evidence and Replay

`Bridge.consume` 原样保存可信待关联终态及身份冲突，并同步撤回已有未启动投影，执行保持 UNKNOWN。Runtime 独立封口可以落盘，但在 Journal 存在当前待关联反证时，`reconcile` 不得把它升级为可释放或可补投的未启动结论。原 Dispatch、Attempt 和所有权版本仍用于追溯。

独立 Runtime 绑定证实原代次或补投代次。证据以完整绑定、Epoch、实例及已知代次重新评估。已确认的旧代次可留作历史。补投后没有独立代次证据且实例和 Epoch 仍可能一致时，旧证据不会绑定到新实例，未决事实继续阻止释放。已关联的可信身份冲突和终态反证持久留存。限定 Mock 没有为缺乏可验证的代次增加自动解除协议。

I2-A 在 drop-before-runtime 后分别于封口对账前后投递终态，验证 UNKNOWN、所有权持有、补投拒绝、零实例和 Journal 重开。I2-B 将 in-flight 身份冲突待决至独立绑定，并验证冲突持有。I2-C 将合法的 seal-only 释放和正常后继作为对照，并覆盖 response-lost、已证旧代次及代次未决。IFIX-D/N 继续覆盖无关实例、旧 Attempt、旧 Epoch 与未登记来源。见 [源码](../../../../experiments/wf5-bridge-b2/src/bridge.ts)、[用例](../../../../experiments/wf5-bridge-b2/test/dsh.integration-fix02.test.ts) 和 [结果](D10-results.json)。
