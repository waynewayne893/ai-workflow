# Original 67-Test Preservation

两轮均通过原 B2 的 42 项和 FIX01 新增的 25 项。原测试文件及其共同素材逐字节匹配固定 FIX01。对每轮的 67 项结果解析 TAP 中的结构化记录，逐项与 FIX01 两轮和 AGY-002 的两轮对照。名称、计数、详情、决策以及适用的 Journal 条目和事件均为零差异。B2 修订前的原 42 项名称、计数和详情也完全匹配。FIX01 已有的审计增强沿用既有独立验收语义。 [机器校验](D06-preservation.json) · [结果提取](D08-collect-results.py) · [FIX01 历史结果](../fix01/test-results.json)

保留的汇总为 61 次启动请求、53 个实例与副作用、113 次阻断、9 次日志恢复、单任务实例并发峰值 1。AGY-001 旧反例用来说明历史缺陷，修复证据来自 FIX01、AGY-002 以及本次直接走 FIX01 入口的新断言。AGY-002 运行 Node `v22.23.5`，本次为 `v24.22.3`。历史 HAR 原文和中间版本证据的限制沿用 AGY-002 报告。 [AGY-002 独立审查](../agy-002/D01-independent-regression-report.md) · [两轮环境](D07-runs/)
