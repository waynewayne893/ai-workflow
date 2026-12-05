# WF5-CORE-G0-003-A-FIX01-RECEIPT

| 字段 | 记录 |
| --- | --- |
| 授权 | `WF5-DEC-20261205-005` · `R2 SCOPED LOCAL IMPLEMENTATION` |
| 固定候选 | `08b06e14ec479602802759de6d358e0125d01dc6`，分支 `feat/wf5-g0-003-atomic-state-mock` |
| 正式 Main | `ed637c00109c206803b13dba512c190bf22c820f` |
| Sandbox Main | `bdd1dad076a6da610882965d87b9dd14e9e2cab2` |
| 共享契约 | `0.3.0-draft`，NOT FROZEN。固定 Git blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8`。 |
| DB-02 | `execution=succeeded`，`review=pending`，`acceptance=pending` |
| 本地候选 | 相对固定候选的补丁与原型目录，候选 Commit SHA 留空。 |

## 输入核验和隔离

REVIEW-001 ZIP 的 SHA-256 为 `e29e635efa1da7be812a32b5570701942af3be9155803817a38eb37bb1b36d26`。通过 ZIP CRC 和内部清单 6/6 核验。复核记录给出的候选及父提交均与真实 Git 提交匹配。已读取复核记录、独立 unittest 输出、反例脚本及原始反例输出，并先在固定版本运行包内原脚本，重现 F01、F02、F04 和 F03 行为。原附件字节及内部材料保留。固定 Git 候选的原清单 9/9 匹配。可见 Codex 历史中只有本聊天处于活动状态。 原始复核 ZIP 保留在隔离工作区，SHA-256 `e29e635efa1da7be812a32b5570701942af3be9155803817a38eb37bb1b36d26` · [独立复核原文](evidence/review-001/REVIEW-001.txt)

Codex Cloud 单宿主 Linux x86_64，Python 3.12.14、SQLite 3.53.1、Git 2.56.1。使用与原工程隔离的 checkout，固定提交为 detached HEAD，移除了远端配置。结束时独立只读核对，正式 Main、候选分支和 Sandbox Main 均与开始时匹配。 [执行环境](evidence/execution-environment.txt) · [远端最终读回](evidence/remote-refs-after.txt)

## 变更与结果

- F01 在认领写事务区分可信当前矛盾、非法或陈旧请求、重复与历史 ID。保留原 Dispatch ID 及内容，可信冲突阻断原 Intent。可信跨键冲突将关联的请求键也纳入对账，避免改 ID、Attempt 或节点绕过。未关联任务仍可认领。
- F02 在普通乱序忽略前识别当前绑定实例的矛盾终态。已确认的原状态不后退，冲突期不能释放或接管。Mock 没有自动清除 blocked 的路径。
- F03 采用刻画和协议建议，未改变停止证据储存或释放算法。已完成且无反证的不可逆 Fake 证明、尚不完整的停止证据、以及后来可信矛盾分别有用例。
- F04 在同进程 Fake 入口使用 SQLite 写事务的序列化约束，保护最终检查与本地内存接受。原探针的 Fake 调用仍为 1 次，合成实例由 1 个降至 0 个。先接受的在途请求仍可能交付一次。真实厂商的入口 fencing、在途可见性和原子发送未验证。
- 最小补丁只改 `atomic_state.py`、`mock.py`、`test_atomic_state.py` 和随三份 Python 文件更新的原型 SHA-256 清单。补丁 SHA-256 为 `a7b5824e0ac39ff663f7438356d76c77885826d359dcefeba31484da07d0f329`。 [补丁](FIX01.patch) · [前后比较](FIX01-BEFORE-AFTER.md) · [协议候选](WF5-G0-004-PROTOCOL-CANDIDATES.md)

## 测试与证据

最终套件 **50 项全部通过，0 失败**。包含 32 项原用例、11 项 F01/F02 增量回归及 7 项 F03/F04 行为刻画。最终轮之后复跑 **3 轮**，全数通过，逐用例调用、实例数和新增用例状态稳定。原 32 项方法、断言和计数口径保留；与独立复核记录逐项比较 32/32 一致。行为刻画的通过只确认观察行为，F03/F04 的正式协议结论留待 G0-004。

| 最终单轮范围 | 项数 | Fake 调用 | 合成实例 |
| --- | ---: | ---: | ---: |
| 原正向及故障用例 | 30 | 20 | 18 |
| 原负向对照 | 2 | 2 | 2 |
| 新增 F01/F02 回归 | 11 | 7 | 7 |
| 新增 F03/F04 行为刻画 | 7 | 6 | 4 |
| 合计 | 50 | 35 | 31 |

保留原反例和所有最终轮、复跑的独立 stdout / stderr。两项原负向对照继续复现预期缺陷。 [逐项用例及实际状态](FIX01-TEST-MATRIX.md) · [最终原始 stdout](evidence/suite-final.stdout.txt) · [最终原始 stderr](evidence/suite-final.stderr.txt) · [重复测试核对](evidence/repeat-verification.txt)

## 资源、边界及副作用

资源策略为 `SUBSCRIPTION_PREFERRED`，仅允许必要时用已有 Credits。此前同执行账户的自动充值关闭来自 Human 确认，当前执行环境无独立账单读回。FIX01 实际 Credits 和费用为 `UNKNOWN`。执行侧无新增购买、充值、额度重置、付费 API、安装或凭据变更。

实际工作为 GitHub 固定 ref 只读、独立本地 checkout、代码和文档编辑、临时 SQLite、Fake 内存实例、合成测试及本地打包。GitHub 远端写入、推送、PR、Issue、合并、真实 Runtime 或下游 Agent 启动、Bridge B2 实施、远端 CAS 实验、接口冻结和生产部署均未执行。上轮分支推送豁免未用于 FIX01。

CAP-C04 为 PARTIAL / DEFERRED / NON-BLOCKING。G0-003-B、Bridge B2 为 NOT AUTHORIZED。DB-00-R01 为 FROZEN，E04-C 为 DEFERRED。P1-DSH-APPROVAL、WF5-BR-R09、WF5-G0-001-R3-DEVIATION-001 为 OPEN。DSH Engineering Write / E05-D、Production Deployment 为 BLOCKED。原工程、独立复核与本次执行证据分别保存。 [SHA-256 清单](SHA256SUMS) · [DB-02 记录](evidence/db02.json) · [复现说明](README.md)
