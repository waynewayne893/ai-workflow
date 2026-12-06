# WF5-BR-B2-001 · 工程执行回执

**READY FOR INDEPENDENT REVIEW**

| 字段 | 记录 |
| --- | --- |
| Task ID | `waynewayne893/ai-workflow#5` |
| 授权 | `WF5-BR-B2-001-HAR-002`，R2。HAR-001 前次启动门禁阻断，保留历史。 |
| 固定输入 | `ed637c00109c206803b13dba512c190bf22c820f` |
| 交付候选 | `candidate_commit_sha = null` |
| 候选补丁 SHA-256 | `91a010beca98de658f431d04a45392862d3b354eccbc3b8bc0c18cb1d95fec0e` |
| 变更 | `experiments/wf5-bridge-b2/` 内新增 20 个文件、2055 行。 |
| 共享契约 | `0.3.0-draft / NOT FROZEN` |
| 实际环境 | `ccarenv_b64_Y2NhcmVudl8wMjI4OGRlMmZhZjg4MTkxOGI3ODRhOGQ1Zjc4Mzc3MA`，`/workspace/ai-workflow`，`work`，Node.js `v24.22.3` |
| 执行 | preflight attempt 2 `succeeded`，P1 attempt 1 `succeeded`，P2 attempt 1 `succeeded` |
| 审查和验收 | `review=pending`，`acceptance=pending` |

HAR-001 的 preflight attempt 1 因连接环境与授权环境不一致而阻断。P1 与 P2 当时未开始，首个有效阶段尝试均为本次的 attempt 1。HAR-002 授权文件已作为正式离线工程输入归档于 `evidence/HAR-002-offline-input.txt`。启动时复核当前运行环境 ID、仓库 origin、无未提交文件、分支、HEAD、Node 及固定基线文档。使用本地文件编辑、Node 内置测试及纯本地补丁交付路径，无自动发布或远端写入依赖。既往自动初始化记录仍为 UNKNOWN。

两轮在独立目录解包并应用同一补丁。源文件逐字节一致，Node 语法检查通过。B2-T01–T19 共 42 个子场景，每轮 **42 PASS / 0 FAIL**。机器结果逐项一致。各轮 Ledger 汇总 35 次启动请求、27 个实际实例、27 次模拟创建副作用、15 个结束观察时仍活动的实例。各独立子场景活动计数相加。每 Global Ownership Key 的瞬时活动实例峰值为 1。每 Dispatch 最多创建 1 个实例。Journal 每轮记录 86 次阻断、8 次打开旧状态。T15 每轮实际触发 3 次子进程退出，其余部分恢复测试在同一进程重新打开文件。

初轮原始输出保留 40 PASS / 2 FAIL。T05 修正将在途请求计为已创建实例的错误期望。T11 保留矛盾终态时，修正将后续对账期望设成 MATCHED 的错误。最后一版还保留了 Synthetic Core 的释放决定供后继认领后查验。序列见 `evidence/initial.tap`、`debug2.tap`、`interim-*.tap` 与两份最终 `repro-*.tap`。机器可读故障、重启和完整逐场景结果在同目录。

测试与复现使用 `/tmp/wf5-br-b2-001.sm7Lgb`，包含各轮隔离源目录、合成 Ledger 与 Journal；包内仅交付源码、补丁及日志/结果。真实费用与账户使用量未取得独立计量。观测到的工程副作用限于本地实验目录和隔离测试文件，没有 Git Commit、Push、PR、Actions 触发、运行时接入、下游 Agent 调用、依赖安装、外部模型 API 或额外购买。实行 HAR-002 的订阅使用边界。

固定版本的三个接口、模块职责及重现命令见 `source/experiments/wf5-bridge-b2/`。历史门禁继续有效，包括 P1-DSH-APPROVAL、WF5-BR-R09、WF5-G0-001-R3-DEVIATION-001 为 OPEN，DSH Engineering Write、E05-D 为 BLOCKED，E04-C、CAP-C04 为 DEFERRED，G0-003-B、DSH-M02/M03 为 NOT AUTHORIZED。正式跨宿主原子性、厂商停止和幂等、生产准入及完整 TypeScript 静态检查均未验证。
