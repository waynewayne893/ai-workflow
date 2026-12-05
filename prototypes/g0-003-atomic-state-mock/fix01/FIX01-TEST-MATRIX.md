# FIX01 用例映射及实际观测

F01/F02 的预期依据 INV-006、INV-015、INV-016；F03/F04 的研究依据 INV-003、004、005、008、009、017。详细信任及并发假设见 [协议候选](WF5-G0-004-PROTOCOL-CANDIDATES.md)。

表内是最终测试轮的实测值，与三轮重复一致。`calls` 为真实进入 FakeStarter 方法的次数，包括被入口拒绝的调用。实例是合成执行记录的实际创建数。对账列是持久化 resolution；若 blocked=1，Core 的对账 API 仍可将外层结果报告为 CONFLICT。F03、F04 的 unittest 通过表示该 Mock 行为被复现，协议尚待裁定。

| 用例 | 预期及依据 | 实际观察 | 调用 / 实例 | 所有权 / blocked | 执行 / 对账 / 停止 | 方式 |
| --- | --- | --- | --- | --- | --- | --- |
| F01-T01 | 可信跨键异载荷阻断原 Intent。已关联的另一键不能换 ID、节点绕过。未关联键可认领。 | `cross-task-conflict` | 0 / 0 | `HELD` / 1 | `NOT_STARTED` / `UNSUBMITTED` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋合成 Fake |
| F01-T02 | 同内容只作重复；冲突后拒绝再次消费及已取许可的启动，拒绝换节点或接续。 | `original-and-successor-blocked` | 0 / 0 | `HELD` / 1 | `UNKNOWN` / `UNKNOWN` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋合成 Fake |
| F01-T03 | 未来版本不获认领。可信同一当前 Attempt 携带矛盾内容，原 Intent 阻断。 | `future-CAS-denied-current-content-conflict` | 0 / 0 | `HELD` / 1 | `NOT_STARTED` / `UNSUBMITTED` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋合成 Fake |
| F01-T04 | 无效授权、错绑授权、真正陈旧的版本及非下一 Attempt 不传播阻断。 | `stale-and-invalid-requests-rejected` | 1 / 1 | `HELD` / 0 | `RUNNING` / `MATCHED` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋合成 Fake |
| F01-T05 | 历史 ID 保留。其异载荷尝试不得影响新所有者，也不得复用旧授予。 | `historical-id-retained` | 0 / 0 | `HELD` / 0 | `NOT_STARTED` / `UNSUBMITTED` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋合成 Fake |
| F02-T01 | 同一实例低序号 FAILED 与已确认的 SUCCEEDED 冲突。保留原终态与证据，重送去重。 | `SUCCEEDED-preserved` | 1 / 1 | `HELD` / 1 | `SUCCEEDED` / `MATCHED` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋合成 Fake |
| F02-T02 | 同一实例低序号 SUCCEEDED 与已确认的 FAILED 冲突。保留原失败。 | `FAILED-preserved` | 1 / 1 | `HELD` / 1 | `FAILED` / `MATCHED` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋合成 Fake |
| F02-T03 | 相同序号和不同事件 ID 的不同终态仍冲突。再收到相同事件时识别重复。 | `same-sequence-terminal-conflict` | 1 / 1 | `HELD` / 1 | `SUCCEEDED` / `MATCHED` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋合成 Fake |
| F02-T04 | 有矛盾终态时，匹配的完整 Fake 停止及排空证据不能自动清除阻断或触发接管。 | `release-and-takeover-denied` | 1 / 1 | `RELEASE_PENDING` / 1 | `SUCCEEDED` / `MATCHED` / `STOP_CONFIRMED` | 真实本地 SQLite 事务＋合成 Fake |
| F02-T05 | 普通迟到 RUNNING 和旧实例终态仅留历史，原终态不后退，也不产生无关阻断。 | `history-only` | 1 / 1 | `HELD` / 0 | `SUCCEEDED` / `MATCHED` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋合成 Fake |
| F02-T06 | 即使第一条低序号终态只留历史，同绑定的第二条矛盾终态也触发阻断。 | `retained-terminal-contradiction` | 1 / 1 | `HELD` / 1 | `RUNNING` / `MATCHED` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋合成 Fake |
| F03-T01 | 完整且无冲突的不可逆 Fake 停止证明已保存，新 epoch 查验 UNKNOWN 后仍可受控释放。 | `unavailable-after-complete-proof` · CHARACTERIZATION TEST | 1 / 1 | `RELEASED` / 0 | `SUCCEEDED` / `MATCHED` / `STOP_CONFIRMED` | 真实本地 SQLite 事务＋合成 Fake |
| F03-T02 | 子活动未确认停止，旧 epoch 不可查时保留待释放占用，不能接管。 | `unavailable-with-incomplete-proof` · CHARACTERIZATION TEST | 1 / 1 | `RELEASE_PENDING` / 0 | `SUCCEEDED` / `MATCHED` / `STOP_UNKNOWN` | 真实本地 SQLite 事务＋合成 Fake |
| F03-T03 | 新且可信的同绑定矛盾观察触发阻断，旧证明不能单独授权释放。 | `contradicted-prior-proof` · CHARACTERIZATION TEST | 1 / 1 | `RELEASE_PENDING` / 1 | `SUCCEEDED` / `MATCHED` / `STOP_CONFIRMED` | 真实本地 SQLite 事务＋Fake 故障注入 |
| F04-T01 | 消费前冲突，未取得初投资格且没有入口调用。 | `consume-denied` · CHARACTERIZATION TEST | 0 / 0 | `HELD` / 1 | `NOT_STARTED` / `UNSUBMITTED` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋合成 Fake |
| F04-T02 | 消费及前置检查后、入口接受前冲突。入口被调用但未创建实例，许可不能恢复。 | `fake-intake-denied` · CHARACTERIZATION TEST | 1 / 0 | `HELD` / 1 | `UNKNOWN` / `UNKNOWN` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋线程并发＋确定性暂停 |
| F04-T03 | 入口先接受的在途请求不能由后续封禁召回。仍可交付一次，冲突禁止释放。 | `pre-conflict-intake-remains-deliverable` · CHARACTERIZATION TEST | 1 / 1 | `RELEASE_PENDING` / 1 | `RUNNING` / `MATCHED` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋Fake 故障注入 |
| F04-T04 | 在途未决且入口已封禁时，旧占用保持，不得释放和接管。 | `in-flight-unknown-retains-ownership` · CHARACTERIZATION TEST | 1 / 0 | `RELEASE_PENDING` / 0 | `UNKNOWN` / `UNKNOWN` / `NOT_REQUESTED` | 真实本地 SQLite 事务＋Fake 故障注入 |

原 A01–A12、S01–S18、N01–N02 的方法定义和断言保持原字节语义，逐项 Fake 调用、实例及分类与 REVIEW-001 独立输出匹配 32/32。原两条负向对照继续观测到两份重复认领及同一 Intent 两次启动的预期缺陷。

[最终 stdout](evidence/suite-final.stdout.txt) · [最终 stderr](evidence/suite-final.stderr.txt) · [逐项机器数据](evidence/case-results.json) · [重复测试比对](evidence/repeat-verification.txt)
