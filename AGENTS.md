# 工程协作规则

## 工作边界

先读 README 和 HANDOFF，确认任务、授权、仓库状态与相关证据。用户是最高决策及授权主体；在已授权范围内自主完成可逆工程工作。重大或不可逆变更、外部写入、发布和权限变更依具体授权执行。发现风险、冲突或不确定性时及时披露。

## 分工与原则

遵循 README 的双脑与 Agent 分工。独立认知与审查不代替实际验证或用户验收。坚持 Cloud-first、GitHub-first、Local-on-demand、Reuse First、Native Integration First、Minimal Custom Development、Evidence-first、Human-in-the-loop、Model Independence 和 Token Efficiency。优先评估现有成熟方案，检查来源、许可、权限与安全，再决定引入；不要为填补空白虚构能力。

## 证据与交接

区分实际执行、静态检查、历史证据和未验证事项；记录版本、范围、结果、失败及限制。执行完成、独立复核通过和人工验收是不同状态。对外部 Agent 的结论独立核验，不改变历史证据以获得通过。交付时同步 HANDOFF，提供可复核入口和未完成事项。

## 安全与资产

最小权限；禁止提交凭据、运行状态、私人数据或未经审查的压缩包和第三方源码。不要覆盖历史证据；历史文件只作有标识的参考。计划引入组件时先查清许可、依赖、行为和维护状态；测试应在隔离环境进行。GitHub 的已核验提交与状态是工程权威来源，Google Drive 作为备份，不因备份存在推定已完成恢复演练。
