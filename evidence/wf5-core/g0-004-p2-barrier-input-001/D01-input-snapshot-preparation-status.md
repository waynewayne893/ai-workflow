# D01 — WF5-CORE-BARRIER-INPUT-001 输入快照准备状态

Task            : WF5-CORE-BARRIER-INPUT-001
Purpose         : MiniMax Engineering Input Transfer（离线工程输入准备）
Target task     : WF5-G0-004-P2-CORE-BARRIER-POC-001
Logical task id : WF5-CORE-BARRIER-INPUT-001
Canonical task id : PENDING REGISTRATION（沿用任务书状态，未变更）
Branch          : experiment/wf5-core-barrier-input-001
Direct parent   : eea671532ba64adf5fe6dd51ccebdc83ed416d4d
Parent branch   : research/wf5-g0-004-p2-design-001
Repository      : waynewayne893/ai-workflow
Generated (UTC) : 2026-12-07
Executor        : MiniMax Code
Status          : INPUT TOOLING PREPARED / SNAPSHOT NOT YET PRODUCED

---

## 1. 本分支包含什么

本分支交付 **输入快照的制备工具**，不包含输入快照本身。

| 文件 | 字节 | SHA-256 |
|---|---|---|
| wf5-input-001-export.sh | 32043 | `06704270086b0ebd6c3c8c392569844a34ef6647a13709a2f291679b0f768b88` |
| RUNBOOK.md | 4186 | `ab8d20bd3c6a383295048c9b2e0eb504b186caf79535b9909d3c035f192f249a` |
| run-selftest.sh | 8346 | `3079ac3471c3800ab5445190f14eca6fa34dd53f2adbe42e6e23342629df188b` |
| selftest-run.log | 488 | `3d95e2f0b8d989adcf39c44543d6a7229b599a778ca6311023f341de41c8c9f7` |

## 2. 本分支不包含什么

- **不含** `WF5-MINIMAX-INPUT-001.bundle`
- **不含** `WF5-MINIMAX-INPUT-001-MANIFEST.txt`

这两个文件必须在**已认证的 GitHub 克隆**里运行 `wf5-input-001-export.sh` 才能产生。
本分支的产物是生成它们所需的工具，不是生成结果本身。

另：本分支**不含**自测夹具中的合成仓库副本与合成 bundle（`selftest/out-*`）。
它们是合成数据，放入证据目录会被误认为真实快照，故刻意排除。

## 3. 工具能力摘要

脚本对源仓库与远端只读。不 push、不建 PR/Issue、不合并、不改源码、不改历史、
不新增凭据、不装依赖、不启动 Agent。

七道门禁：

1. 浅克隆拒绝
2. 仓库身份校验（origin 必须为 waynewayne893/ai-workflow）
3. 五个固定分支 HEAD 逐个比对固定 SHA，漂移即停（不得用新 HEAD 替代）
4. FIX04 `87b94ef` 与 Bridge FIX02 `b8dbdf2` 必须从选定 ref 的历史可达，到不了即停
5. 对选定 ref 的每个可达 blob 做模式匹配秘密扫描（10 条模式，逐条正样本自检）
   grep 退出码 ≥2 一律硬停，绝不把扫描出错当作没有秘密
6. 全新离线仓库内 `git bundle verify` → 恢复全部 ref → `git fsck --full` →
   `git cat-file` 对象类型 → tree/blob 绑定 → 父提交关系 → Required Reading 实际可读性
7. FIX05 源码目录与 DESIGN-001 证据目录完整性

Required Reading 判定语义：同一文件在多个 ref 上路径与 blob 相同 → `OK`（非歧义）；
同一 label 解析出多个不同路径 → `AMBIGUOUS_PATHS`；同一路径在不同 ref 上内容不同 →
`CONTENT_DIVERGES`。后两者需人工确认。

REVIEW-005 只报告其存在与固定身份，不导出，不改变输入基线。

## 4. 脚本自测结果

在合成仓库上跑通七项门禁（含五条失败路径必须硬停）：

| 用例 | 期望 | 实测 |
|---|---|---|
| T1 正常路径 | exit 0 | exit 0 |
| T2 分支漂移 | exit 3 | exit 3 |
| T3 FIX04 不可达 | exit 4 | exit 4 |
| T4 疑似秘密 | exit 5 | exit 5 |
| T5 越权覆盖基线 | exit 2 | exit 2 |
| T6 浅克隆 | exit 2 | exit 2 |
| T7 仓库身份不符 | exit 2 | exit 2 |

结果：`ALL_PASS`。原始输出见 `selftest-run.log`。

开发过程中在自审中修正的 4 个真实缺陷：

1. `grep -E` 不支持 `(?i)` 内联标志，原写法会让 grep 以退出码 2 失败，
   而非零退出被当作「未发现秘密」——属于静默漏检。已拆为大小写两份模式，
   逐条用正样本自检，并规定 grep 退出码 ≥2 一律硬停。
2. 全局 `IFS` 不含空格，导致空格分隔的字段读取失效。
3. 正则含 `|` 时 `${item##*|}` 截到最后一个管道，Required Reading 匹配规则被吃错。
4. 基线覆盖可能在日志路径初始化之前触发 die，`set -u` 使越权覆盖未按预期拦截。

## 5. 偏差记录（Deviation Record）

本分支的推送是一次**经 Human 明确授权的例外**：

- `WF5-CORE-BARRIER-INPUT-001` §5 与 `WF5-G0-004-P2-CORE-BARRIER-POC-001` §11 均明文禁止
  Git Push（后者记为 `Remote Delivery: NOT AUTHORIZED`）。
- 2026-12-07 Human 指示「产物推送分支」，据此执行推送。
- 推送范围：仅新建 `experiment/wf5-core-barrier-input-001` 分支。
- **未**修改 main，**未**修改任何既有候选/审查分支，**未**合并，**未**创建 PR 或 Issue，
  **未**修改任何历史工程源码或历史审查证据。
- 基线为 `research/wf5-g0-004-p2-design-001`（eea6715），未自动合并 FIX05 或任何其他分支。
- 后续远端交付仍需单独授权。

## 6. 剩余限制

1. 输入快照本体尚未产生，需在已认证环境执行导出脚本。
2. 秘密扫描为模式匹配，非穷尽；超过 5 MiB 的 blob 未扫描，实际计数记入 manifest。
3. `main` 的完整可达历史按设计整体进入 bundle，其中含与 WF5 无关的历史文件。
4. D03/D05/D07/D09/D10 与 FIX05 D02 的路径由模式解析得出，非任务书给定的权威路径清单。
5. REVIEW-005 仍未核验，本次输入基线不覆盖它。

## 7. 停止点

`INPUT SNAPSHOT READY FOR HUMAN TRANSFER`（由导出脚本在已认证环境输出后成立）。

本分支**不授予** MiniMax 任何工程实施权限。
Shared Contract 0.3.0-draft / NOT FROZEN。Core 保持全局 Claim / Release 权威。
B3 Real Runtime / Production Deployment / BLOCKED。
