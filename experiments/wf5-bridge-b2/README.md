# WF5-BR-B2-001 · Mock Bridge

固定输入为 `ed637c00109c206803b13dba512c190bf22c820f`。HAR-002 批准离线实现。共享契约为 `0.3.0-draft / NOT FROZEN`。接口版本为 `0.2.0-experimental.3`，限内部实验。

使用 Node.js v24.22.3 原生 TypeScript 类型剥离及内置模块。从本目录运行：

```sh
run_root="$(mktemp -d)"
TMPDIR="$run_root" node --test --test-concurrency=1 --test-reporter=tap test/b2.test.ts test/fix01.test.ts
```

每个子场景创建自己的临时目录。Journal、Core、Runtime Ledger 和可信候选登记分别保存。T15 的实际子进程退出码为 71（Intent 已写入）和 72（已调用 Mock Runtime）。父测试进程随后重新打开 Journal。普通 `JOURNAL_REOPEN` 计数同时包括同进程重新打开，具体重启类型见 T15 证据。

| 职责 | 实现 |
| --- | --- |
| Task Contract Validator、Policy Guard | `src/model.ts` 与 `Bridge.guard` 分别校验数据形状、Issue 关联、显式授权、数据与资源和准入 |
| Synthetic Core、Local Ownership Projection | `src/core.ts`，合成 Core 经显式决定写入授予和释放，Bridge 只核对投影 |
| Journal 与持久化 | `src/bridge.ts`、`src/store.ts`，同目录临时文件、文件 fsync、rename、目录 fsync |
| Independent Ledger、Runtime Adapter、Stop Verification | `src/runtime.ts`，独立记录请求与实际实例，核验停止范围 |
| Reconciliation、Controlled Replay | `src/bridge.ts`，原 Dispatch 对账、显式补投资格、同一绑定及两种独立证据路径 |
| Checkpoint、Native Event、Receipt | `src/checkpoint.ts`、`src/events.ts`、`src/receipt.ts` 与 Bridge 的绑定回执 |
| Capability Normalizer | `src/capabilities.ts`，绑定版本和环境后分别归一四维 |
| Test Harness | `test/b2.test.ts`、`test/fixtures.ts` 与 `test/restart-child.ts` |

### 设计边界

- 用结构化元组编码全局键、阶段键和 Attempt 键。授权、投影、Intent 和 Ledger 保持可比对的绑定。Issue 别名只增加关联。Core 的合成授予保留版本及阶段 Attempt 计数。
- 先持久化 Intent，再重新检查门禁。初次启动响应未知时，普通重复调用只读回已有记录。明确未启动证明由 Ledger 的合成入口封闭证据产生。独立登记的模拟幂等需匹配入口、版本、载荷、资源作用域及窗口。任何补投还需当前授权和准入。补投先保存一次资格消耗，回执丢失继续对账。
- `STOP_UNKNOWN` 和执行终态可并存。合成 Core 接收 Bridge 证据后，独立复核 Ledger 当前记录和停止范围，再作显式释放决定。已启动后的接续由获准接收身份实际读取检查点，内容摘要须同时与声明和独立登记一致。RESUME、CHECKPOINT 和 START 在读前、写 Intent 前及 Runtime 提交前分别校验。
- 同一已绑定实例的低序号矛盾终态先做冲突检查。冲突后维持原执行事实和 Core 占用。可信来源通过进程内注册句柄验证。无可验证的来源或当期绑定仅存历史。未实现自动解封。
- 正式 `INV-017` 属于 Core G0-003。此候选采用串行进程的合成信任模型，快照写法仅验证本地可恢复性。F01–F04 和 AT-01–AT-06 均为联合协调候选。见 [限制与交接](HANDOFF-M02-M03.md)。

回执及原始测试证据随候选补丁打包。仓库中此 README 只描述实验范围，正式治理文档保持固定输入中的版本。

接口版本兼容与旧输入拒绝规则见 [INTERFACE-COMPATIBILITY.md](INTERFACE-COMPATIBILITY.md)。
