# DEFECT-1 / DEFECT-2 Terminal Consistency

历史 `reconciled` 仍记录已完成对账，Bridge 提交释放证据前另从当前 Ledger 确认 Dispatch、Task、实例、epoch、终态与可信历史。运行终态必须与投影及所有有效终态证据一致。当前矛盾保留来源引用、事件 ID、原投影和 Ledger 结果，并持久记录冲突。SyntheticCore 独立读回同一实例、终态和停止事实，发现新的终态矛盾时为该所有权版本写入持久阻断。 [Bridge](../../../../experiments/wf5-bridge-b2/src/bridge.ts) · [SyntheticCore](../../../../experiments/wf5-bridge-b2/src/core.ts)

启动响应丢失时，只有来源经既有入口验证、当前完整 Task/Attempt/owner-version/Dispatch 绑定正确的终态可进入待关联。收到独立 Ledger 实例绑定后重新核验证据来源记录、绑定、实例和 epoch。来自旧版本的 HISTORY_STALE 资料仅在原来源已核验且当前完整身份与独立实例精确一致时重新关联。无来源证明、旧 Attempt、不匹配 epoch 和无关实例均无当前投影权威。等待中的证据本身不改变执行投影。 [测试 IFIX-C、D、M、N](../../../../experiments/wf5-bridge-b2/test/dsh.integration-fix01.test.ts)

| 修订前 | 修订后实测 |
| --- | --- |
| B03/B04 的 RUNNING 先对账、事件先到及低序号组合会在六组有序终态矛盾下释放。 | IFIX-A 共 18 组均记录矛盾、保留 HELD、重复释放和后继启动失败，1 次启动、1 个实例。 |
| B05 中 Ledger 最终为相反终态时可误放行后继。 | IFIX-B 验证 Ledger 先到和 SyntheticCore 独立二次核验。跨读间隙的可信相反终态写入 Core 阻断。 |
| 响应丢失期间可信终态被历史分类丢失，恢复实例后可误释放。 | IFIX-C 共 12 组覆盖六组有序对、Ledger 在重关联前后到终态及真实重开 Journal，当前所有权持有，补投及后继拒绝。匹配正常对照可释放。 |

[修订前证据](before/boundary-results.json) · [两轮结构化 Journal 与状态抽样](D09-results.json)
