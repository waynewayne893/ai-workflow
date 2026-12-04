# Workflow V4.0 阶段归档与继承资产

归档候选：**PARTIAL / SUPERSEDED**。PARTIAL 表示存在范围明确的验收及未完成的工程与安全门禁。SUPERSEDED 表示后续总体架构由 V5.0 接续。历史验收、未验、失败和证据持续有效，候选归档待独立审查及 Human 验收。DB-00-R01 的冻结选型继续适用，原文见[正式基线 README](https://github.com/waynewayne893/ai-workflow/blob/e137c9d17b0e1b6c1bf545aaf96758f7bbc8579c/README.md)。

- 正式仓库 main 固定在 [e137c9d17b0e1b6c1bf545aaf96758f7bbc8579c](https://github.com/waynewayne893/ai-workflow/tree/e137c9d17b0e1b6c1bf545aaf96758f7bbc8579c)。
- Sandbox main 固定在 [bdd1dad076a6da610882965d87b9dd14e9e2cab2](https://github.com/waynewayne893/ai-workflow-sandbox/tree/bdd1dad076a6da610882965d87b9dd14e9e2cab2)。
- 正式基线中的[原始交接](https://github.com/waynewayne893/ai-workflow/blob/e137c9d17b0e1b6c1bf545aaf96758f7bbc8579c/HANDOFF.md)保留 DB-00 至 DB-08 的历史时间点和原证据链接。本次归档读回了主要任务裁决与远端仓库资产，历史运行与安全试验沿用原证据。

## 历史范围、裁决与证据

| 阶段 | 归档结论与边界 | 证据入口 |
| --- | --- | --- |
| DB-00 / DB-01 / DB-02 | R01 静态选型 PASS 并冻结。R02 是限定迁移预检，R03 是限定最小基线迁移，R04 是限定云端恢复与基础执行，R05 历史综合状态 PARTIAL。双脑权限和证据协议已用于受监督协作，未完成自动权限执行、原子幂等和跨平台接续验收。 | [原始交接](https://github.com/waynewayne893/ai-workflow/blob/e137c9d17b0e1b6c1bf545aaf96758f7bbc8579c/HANDOFF.md) |
| DB-03 / DB-04 | DB-03-03 首次正常运行获限定验收。DB-04 核心 PoC CLOSED，含 Antigravity 限定复核、正常、预期故障与人工接管恢复。原始平台日志、OCI 或二进制独立复现有记录中的限制，无人值守接管待验。 | [DB-03 验收](https://github.com/waynewayne893/ai-workflow-sandbox/issues/1#issuecomment-7320603658) · [DB-04 最终验收](https://github.com/waynewayne893/ai-workflow-sandbox/issues/1#issuecomment-7321428251) · [Actions 原始证据](https://github.com/waynewayne893/ai-workflow-sandbox/tree/8c4223fd21baeb1086ba77ba30d9bfa4d6b86e52/evidence/db-03-db-04-actions) |
| DB-05 · Grok Build 与预算研究 | 受监督只读事件和受控候选交付 E02/E03 限定验收，尝试已关闭。GB-R01 原始证据 PARTIAL，GB-R02 本地复现限定 PASS，完整工程及生产验收 BLOCKED。Cloudflare CONDITIONAL / NOT ADOPTED。额度和自主调度能力须另外核验。 | [E02](https://github.com/waynewayne893/ai-workflow-sandbox/issues/3#issuecomment-7379931238) · [E03](https://github.com/waynewayne893/ai-workflow-sandbox/issues/4#issuecomment-7380266512) · [固定独立报告](https://github.com/waynewayne893/ai-workflow/blob/350684e259a75569ce82c5b4eab05c8969508b05/CODEX_R04_B2_INDEPENDENT_REVIEW.md) |
| DB-05 · E04 | E04-A/B 获 Human 限定验收，历史模拟发现并发竞态和陈旧读风险，源程序及逐次原始输出未独立持久化。E04-C DEFERRED，保留为无人值守自动化前置条件。 | [限定验收和反例](https://github.com/waynewayne893/ai-workflow-sandbox/issues/6) |
| DB-05 · DSH R03 / E05-A | R03-C 组件探测 BLOCKED，Gateway Probe 与 Headless Mock 留有成功记录，Mock 经若干未成功尝试后才成功。E05-A/FIX01–03 获限定验收。真实 Windows、Provider API、历史凭据风险及完整技术隔离依各自证据和范围判断。 | [R03-C](https://github.com/waynewayne893/ai-workflow-sandbox/tree/cb657cd4ffb36b1c72e93ef9f57d5698a44a7f9b) · [Gateway Probe](https://github.com/waynewayne893/ai-workflow-sandbox/actions/runs/46852951560) · [Headless Mock](https://github.com/waynewayne893/ai-workflow-sandbox/actions/runs/47020423324) · [E05-A 交接](https://github.com/waynewayne893/ai-workflow-sandbox/issues/7) |
| DB-05 · E05-B | 单次真实 Windows DSH 只读接续限定验收，attempt 1 CLOSED。独立复核固定三份样本的哈希和 CSV 统计，保留 P2 停止条件偏差、资源统计和 Windows 原始日志限制。 | [限定验收](https://github.com/waynewayne893/ai-workflow-sandbox/issues/7#issuecomment-7383089704) |
| DB-05 · E05-C | E05-C 综合 PARTIAL / CLOSED。原 attempt 1 FAILED / CLOSED，RECOVERY01 限定 ACCEPTED / CLOSED。SUPPLEMENT01 FAILED / CLOSED，Human 未将其验收为成功测试。未证明人工拒绝路径及独立 Git 初始化，P1-DSH-APPROVAL OPEN。 | [原失败固定证据](https://github.com/waynewayne893/ai-workflow-sandbox/tree/ae2a3d6e539f4cfe8d00ce0534f481a53ae6cd51/evidence/db-05-e05-c) · [恢复裁决](https://github.com/waynewayne893/ai-workflow-sandbox/issues/8#issuecomment-7402761352) · [最终裁决](https://github.com/waynewayne893/ai-workflow-sandbox/issues/8#issuecomment-7402934409) |
| DB-05 · E05-D / E06-A | E05-D BLOCKED，DSH Engineering Write BLOCKED。原 E06-A 仅完成任务准备，本轮不执行。四节点工程协作仍待验。 | [E05-C 最终裁决](https://github.com/waynewayne893/ai-workflow-sandbox/issues/8#issuecomment-7402934409) · [E06-A 准备](https://github.com/waynewayne893/ai-workflow-sandbox/issues/9) |
| DB-06 / DB-07 / DB-08 | 接管仅继承人工 PoC 基础，跨模型故障恢复待验。已有部分耗时和尝试记录，完整资源及稳定性仍缺数据。本候选归档不补发历史通过结论。 | [原始交接](https://github.com/waynewayne893/ai-workflow/blob/e137c9d17b0e1b6c1bf545aaf96758f7bbc8579c/HANDOFF.md) |

## 可继承资产与使用条件

| 资产 | 使用方式 |
| --- | --- |
| [DB-01/02 协作协议](../../../AGENTS.md)和[工程任务模板](../../../.github/ISSUE_TEMPLATE/engineering-task.md) | 继承任务编号、独立阶段和尝试、分级授权、固定输入、证据与三维状态。原协议及模板保留。 |
| [V3 用户指南](../v3/PERSONAL-WORKFLOW-USER-GUIDE.md)及[首个 PoC 设计](../../poc/first-cloud-handoff.md) | 原始历史资产，以固定 Git 版本读取。保留受监督非生产、本地试验和原有范围约束。后续复用按来源、权限和证据重新核对。 |
| Sandbox 历史证据、正式工程候选和审查记录 | 用固定提交、原始 Actions ID 与验收引用留档。证据留在原仓库，不回填未取得的日志。 |
| 三云端节点与本地 Harness 的既有使用证据 | 作为 V5 候选能力的历史来源。当前账户、访问、停止语义、数据处理资格和费用仍须核查。 |

遗留风险与门禁见 [V5 Risk Register](../../v5/risks.md)。后续研发入口见[联合路线](../../v5/roadmap.md)。
