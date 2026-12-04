# V5.0 决策登记

D01–D07 和 DEC-002 已获 Human 确认，表中仅登记确认范围；待验证栏列出依赖和准入条件。战略来源见 [WF5-Core 对话](https://chatgpt.com/c/6b128907-7490-83ea-94e4-1ea05d4e90d7)与[本轮 R2 工程任务](https://github.com/waynewayne893/ai-workflow/issues/3)。

| 决策 | 确认范围 | 待决策或待验证 |
| --- | --- | --- |
| D01 | V4.0 整体按 PARTIAL / SUPERSEDED 方向归档。保留限定验收、失败、未验和遗留风险。 | 本 PR 的归档内容待 ChatGPT 独立复核、Human 验收。 |
| D02 | 复用正式仓库与 Sandbox。正式治理与证据索引入正式仓库，Sandbox 保留隔离实验和历史运行证据。 | 今后的 Sandbox 写入与实跑按任务授权。 |
| D03 | 双脑决策层、确定性控制层与 Many-to-Many。共享执行资源，隔离项目上下文，同一执行任务只允许一个活动所有者。 | 调度存储、Adapter 和跨节点运行实现待选型与验收。 |
| D04 | 共享协议版本化，并进入 Core / Bridge 联合审查。 | `0.3.0-draft` 待双方审查与 Human 批准，接口未冻结。 |
| D05 | 优先研究 GitHub 原生原子状态管理。 | 最终状态存储与原子原语待核查。GitHub Issues、评论或 concurrency 单独使用的原子性未经证实。 |
| D06 | 可视化工作台只读优先。 | 写入控制、准入和权限治理需后续单独设计和批准。 |
| D07 | 采用 G0–G4 双轨联合研发与验收。 | 路线中的工程任务、阶段证据和实施权限按门禁逐步确认。 |
| DEC-002 | V5.0 自身研发沿用 V4.0 双脑、分级授权、固定输入、独立审查和证据管理。 | 新一代控制层在获得验收前，由现有经批准的治理流程承担安全门禁。 |

## 授权沿用

R1 覆盖任务范围内的只读研究与本地确定性核查。R2 按具体任务授权可逆工程操作。R3 规定主分支、合并、发布、权限扩张、持续调度和额外付费须 Human 单独批准。动作、对象、范围、期限和费用以对应记录为准。FIX01 R2 单次整改限原分支和 Draft PR 的 Markdown 增量与静态检查。 [FIX01 授权](https://github.com/waynewayne893/ai-workflow/pull/4#issuecomment-7416392759) FIX02 另经 Human 授权，限同一原分支的单次 Markdown 增量、静态核查及推送。 [FIX02 授权](https://github.com/waynewayne893/ai-workflow/pull/4#issuecomment-7417298661)

DB-00-R01 继续冻结，原文见[正式基线 README](https://github.com/waynewayne893/ai-workflow/blob/e137c9d17b0e1b6c1bf545aaf96758f7bbc8579c/README.md)。本登记描述 V5 研发方向，历史选型变更仍须走原决策变更流程。

## 联合设计记录

- `WF5-B1-SYNC-001`：Bridge 提交固定审查版本的静态研究约束和接口请求。
- `WF5-JOINT-G0-002`：Core 接受纳入设计修订，限定接受 DSH 首版单 Runtime 单任务，提出 `0.2.0-draft`。该裁决未冻结共享接口，也未验收宿主或批准插件运行。
- `WF5-JOINT-G0-003` / `WF5-JOINT-G0-004`：Bridge 静态反审查由 Core 接收为设计修订输入，和独立审查 `WF5-CORE-G0-001-REVIEW-001` 的整改合并为 `0.3.0-draft` 候选。登记时独立复审和 Human 验收待完成。 [归档裁决](https://github.com/waynewayne893/ai-workflow/pull/4#issuecomment-7416392759)
- `WF5-JOINT-G0-005` / `WF5-JOINT-G0-006`：双方确认 Core 负责全局所有权，Bridge 负责校验和投影。本地执行事实由 Bridge 保存，全局认领和释放由 Core 裁定。
- `WF5-JOINT-G0-008` 完整版 / `WF5-JOINT-G0-009`：保留 FIX01 八项限定文档整改的通过结论。跨 Stage 排他冲突阻塞 FIX01 的 G0-001 最终文档验收。FIX02 统一任务级排他规则、候选不变量和 Mock 用例，待独立复审及 Human 验收。 [联合修订裁决](https://github.com/waynewayne893/ai-workflow/pull/4#issuecomment-7417298661)
- 请以[共享契约](shared-contract.md)追踪候选语义，以[双轨协作](tracks.md)记录审查与变更路径。
