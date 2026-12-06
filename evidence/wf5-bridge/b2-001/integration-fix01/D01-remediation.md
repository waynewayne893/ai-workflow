# WF5-BR-B2-INTEGRATION-FIX01

HAR-001 授权的静态与合成 Mock 修订。直接父提交为独立审查 `9d0535e02da38b436109c93222adc375872ecf20`，Tree `fdaade8063eef778738b09f7e8f1eb31aac46000`。原集成候选 `7dee54ff4b84439b08dc3c89699f862cef24a15c` 的修订前 88 项及独立审查探针 12 项均通过。探针的断言预期是复现四类缺陷。40 项审查清单按原字节复算成功，原清单摘要为 `c96614581dfdc55ca5e1e99419f2a6506a6a11f06461ec1ff95a4206adc9f28f`。 [固定审查](../integration-agy-001/) · [D02 修订前报告](before/boundary-results.json) · [原始探针 TAP](before/boundary.tap) · [清单校验](before/review-hashes.txt)

| 工作包 | 本次结果 | 证据 |
| --- | --- | --- |
| FIX-R01 / DEFECT-1 | RESOLVED_IN_MOCK | 所有六组有序矛盾终态均保留当前所有权，阻断后继。覆盖 Ledger 先行、事件先行、RUNNING 时提前完成对账及低序号。 [D03](D03-terminal-consistency.md) |
| FIX-R02 / DEFECT-2 | RESOLVED_IN_MOCK | 启动响应丢失时可信事件先进入待关联历史，重启后可随同独立匹配核验。全六组矛盾终态阻断。 [D03](D03-terminal-consistency.md) |
| FIX-R03 / DEFECT-3 | RESOLVED_IN_MOCK | 有效窗口、来源登记与执行资格独立校验，实际 DSH Mock Intake 的 START、RESUME 和 REPLAY 受限。 [D04](D04-D06-capability-identity-stop.md) |
| FIX-R04 / DEFECT-4 | RESOLVED_IN_MOCK | 无 Session 的响应须由独立 Transport 关联才能绑定。Runtime 范围响应保留作用范围。 [D05](D04-D06-capability-identity-stop.md) |
| FIX-R05 | RESOLVED_IN_MOCK | 修复 FX06 两处观测，并在 Bridge 与 SyntheticCore 独立查验当前完整停止范围和 epoch。 [D06](D04-D06-capability-identity-stop.md) |

两轮各 102/102 项。原 67 项结构化语义逐项一致，原 88 项名称及执行覆盖完整，只有 INT-L 和 INT-Q 因修正前提调整断言。两轮的 16 项原始 Fixture 和 34 个衍生 Envelope 独立通过 Draft 2020-12 校验。Node `v24.22.3`，Python `3.12.14`，jsonschema `4.26.0`。完整 TypeScript 静态检查因环境无 `tsc` 为 UNVERIFIED。 [D07 断言影响](D07-assertion-impact.md) · [D08 日志](runs/) · [D09 机器结果](D09-results.json)

工程状态 `succeeded`，`review=pending`，`acceptance=pending`。停点 **READY FOR INDEPENDENT FIX01 REVIEW**。 [D10 历史编号及协调](D10-remediation-and-coordination.md) · [D11 DB-02](D11-db02.json) · [D12 补丁](D12-source.patch) · [SHA256SUMS](SHA256SUMS)

复现命令为 `bash evidence/wf5-bridge/b2-001/integration-fix01/reproduce.sh . /tmp/wf5-bridge-fix01-new-output`。该命令重跑固定审查探针和两轮完整套件，分别对解包的固定父提交应用补丁。哈希清单条目路径以仓库根目录为基准。 [复现脚本](reproduce.sh) · [结果比较脚本](collect-results.py)
