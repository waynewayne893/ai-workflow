# 基线复现与 AGY 原始探针

修改源码前从固定父提交归档原型，运行 `python3 -B -m unittest discover -v`。退出码 0，50/50 通过，35 次 Fake intake、31 个实际实例。

按固定 AGY 提交读取并校验独立脚本及原始输出。原脚本从 suite 归档导入，在运行时仅重定位目标目录、输出目录和临时目录；测试调用与断言原样保留。命令见 `replay-agy.py` 和本目录复现说明。修复前后各 28/28 组，退出码均 0。退出码 0 只表示脚本完成，缺陷或安全含义见 `agy-comparison.json`。

基线 D05-02/03/04 各自保留一条低序号矛盾 Event，却仍匹配 Runtime 终态，释放并启动后继，均为 2 请求 / 2 实例。D06-C2 Sub-case 1 的明确 RUNNING 及 Sub-case 2 的相同终态伴随 STOP_UNKNOWN 在原候选中均允许释放。参阅 `baseline.*`、`agy-before.*` 和 `baseline-exit.json`。
