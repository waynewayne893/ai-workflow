# Patch, Scope and Resource Compliance

工程使用一个 Codex Cloud 任务和现有工具链，固定源码读回通过既有 GitHub 连接器执行。云端 Git HTTPS 读操作返回代理 CONNECT 403，按已授权仓库和固定 SHA 从连接器恢复树。双轮测试从同一固定父提交分别解包并应用 D12 源码补丁。Git、Python、Node 与 Draft 2020-12 验证器均由环境提供。实际版本、隔离目录、命令和退出码见 D07。完整 TypeScript 静态检查因环境无编译器而记为 UNVERIFIED。 [固定输入](D12-fixed-inputs.json) · [原始记录](D07-runs/)

HAR-001 范围内完成源码编辑、静态检查和合成验证。实际真实 DSH Runtime 启动、外部模型 API 调用、子 Agent 启动、工具或依赖安装、凭据新增、主动自动调度和额外购买各为零。Codex Cloud 的计费遥测和历史 DSH 调用/费用为 UNKNOWN，第三方实际活动为 UNVERIFIED。归档历史资源报告据原文保留其来源及限制。 [历史映射](D10-archive-normalization.json)

补丁仅包含实验目录的新增源码与测试。D12 SHA256SUMS 以仓库根目录为路径基准，覆盖补丁和其余新增证据。清单文件自身的摘要在外部交付回执记录。建议从仓库根目录执行以下命令复算。

```sh
sha256sum -c evidence/wf5-bridge/b2-001/integration-001/SHA256SUMS
```

HAR-002 的唯一目标分支为 `experiment/wf5-bridge-b2-integration-001`。候选提交的父提交、整棵树、文件及字节摘要应以独立远端读回为准。GitHub 写入可能产生被动检查，实际可见记录由交付回执单列。 [源码补丁](D12-source.patch) · [Issue #5](https://github.com/waynewayne893/ai-workflow/issues/5)
