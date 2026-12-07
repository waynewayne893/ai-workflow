# D09 · Regression Preservation and Rebuild

两轮分别从固定父提交 Git archive 解包，使用各自工作目录和临时状态，从 D12 源码补丁执行 `git apply --check` 再复建源码。每轮 115/115，无失败或跳过。保留原 102 个用例名、21 项 Integration 和 14 项 IFIX。新加入的 I2-A–M 共有 13 项，提取 17 条修订观测并逐字段比较。AGY-001 原 12 项和 AGY-002 原 10 项反例原样保留，FIX02 安全断言独立运行。

三份 experimental.3 Schema 和历史证据通过树范围核验。每轮以 Draft 2020-12 校验 16 项原始 Fixture、34 个 Envelope 和代码导出的 Capability Descriptor。生成的标准化 Fixture 哈希等于 FIX01 基线，两轮 Descriptor 和它的 Schema 哈希一致。当前环境没有 tsc，类型检查保留 UNVERIFIED。Node 测试均真实执行。

67 项原语义结果逐字段比较。65 项完全相同。B2-T11 的旧 Attempt 历史用例增加 `POST_RELEASE_CONTRADICTION`。FIX01-B02 的旧 Attempt 历史用例也增加该审计项，同时保存已登记来源。针对这两个用例剥离明确列出的审计增量后，原决策、所有权、后继及 Runtime 计数逐字段相等。31 条 IFIX 机器记录完全相同。IFIX-E 调整到期后的唯一 eligibility 断言，IFIX-G/H 改用重新签发，IFIX-J 使用启动固定 Transport，IFIX-N 转发条件接受回调。全部旧覆盖保留。

从仓库根目录可以复跑并比较。输出须为新的目录。

```bash
proof=evidence/wf5-bridge/b2-001/integration-fix02
bash "$proof/reproduce.sh" "$PWD" /tmp/wf5-fix02-verify
python3 -B "$proof/collect-results.py" /tmp/wf5-fix02-verify
```

[第一轮 TAP](runs/round-1/suite.tap) · [第二轮 TAP](runs/round-2/suite.tap) · [逐项机器对比](D10-results.json)
