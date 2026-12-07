# WF5-CORE-BARRIER-INPUT-001 — 操作手册

脚本：`wf5-input-001-export.sh`  
sha256：`06704270086b0ebd6c3c8c392569844a34ef6647a13709a2f291679b0f768b88`

在**已认证**的 `waynewayne893/ai-workflow` 克隆里运行。脚本对源仓库和远端都是只读的：
不 push、不建 PR/Issue、不合并、不改源码、不改历史、不加凭据、不装依赖、不启 Agent。

## 前置条件

1. Human 已批准私有工程输入导出，并允许把限定工程数据交给 MiniMax。
2. 本地是完整克隆（**非浅克隆**，脚本会硬停）。
3. `origin` 指向 `waynewayne893/ai-workflow`（脚本会校验）。
4. 五个固定分支在本地可见；若缺失，可加 `FETCH=1`（只写本地 ref，对远端只读）。

## 运行

```bash
bash wf5-input-001-export.sh /path/to/ai-workflow /path/to/output-dir
# 分支不在本地时：
FETCH=1 bash wf5-input-001-export.sh /path/to/ai-workflow /path/to/output-dir
```

成功时输出目录里会有：

- `WF5-MINIMAX-INPUT-001.bundle` — 五个选定 ref 的完整可达历史
- `WF5-MINIMAX-INPUT-001-MANIFEST.txt` — 核验清单
- `raw/` — 原始机器证据（原始日志、bundle verify、fsck、秘密扫描命中、模式文件）

stdout 最后一行应为：

```
INPUT SNAPSHOT READY FOR HUMAN TRANSFER
```

**只有出现这一行，产物才可转交。** 出现 `SELFTEST COMPLETE` 说明跑的是自测模式，产物无效。

## 退出码与处理

| 退出码 | 含义 | 该怎么办 |
|---|---|---|
| 0 | 就绪 | 把 bundle + manifest 传给 MiniMax |
| 2 | 环境/用法错误（浅克隆、仓库身份不符、越权覆盖基线） | 修正环境后重跑；不要绕过 |
| 3 | **固定分支漂移** | 停止并报告。不得用新 HEAD 替代固定 SHA |
| 4 | FIX04 / Bridge FIX02 不可达 | 停止并报告。不得自行新增未批准 ref |
| 5 | **疑似秘密 / 数据资格问题** | 停止并报告。**不得修改历史对象**。命中值已脱敏，见 `raw/work/secret-hits.txt` |
| 6 | bundle 创建或 ref 范围异常 | 停止并报告 |
| 7 | 独立核验失败（bundle verify / fsck / 对象类型 / tree / blob / 父提交） | 停止并报告 |
| 8 | Required Reading 或 FIX05/DESIGN-001 证据缺失、不可读 | 停止并报告 |

任何非 0 退出都会写 `WF5-MINIMAX-INPUT-001-STOP-REPORT.txt`，且**不产出 bundle**。

## 门禁说明（重点）

- **分支漂移硬停**：逐个校验五个分支 HEAD 是否等于任务书固定 SHA，不等就停，不做替代。
- **可达性**：`87b94ef`（FIX04）与 `b8dbdf2`（Bridge FIX02）必须能从五个选定 ref 的历史到达；
  到不了就停，不允许为了凑齐而加 ref。
- **秘密扫描**：对选定 ref 的**每一个可达 blob** 做模式匹配（10 条模式，逐条用正样本自检）。
  grep 退出码 ≥2 视为硬错误直接停——绝不会把「扫描出错」当成「没有秘密」。
  超过 5 MiB 的 blob 不扫描，会在 manifest 里如实计数。
- **独立核验**：在全新的离线临时仓库里做 `git bundle verify` → 恢复全部 ref → `git fsck --full`
  → `git cat-file` 核类型 → tree/blob 绑定 → 父提交关系 → Required Reading 实际可读性。
  该仓库无 remote、`GIT_CONFIG_NOSYSTEM=1`、`GIT_ALLOW_PROTOCOL=file`。
- **Required Reading 判定**：同名文件在多个 ref 上路径与 blob 都相同 → `OK`（不算歧义）；
  同一 label 解析出多个不同路径 → `AMBIGUOUS_PATHS`；同一路径在不同 ref 上内容不同 →
  `CONTENT_DIVERGES`。后两者需要人工确认。
- **REVIEW-005**：只报告其存在与固定身份，**不导出**，不改变本次输入基线。

## 不要做的事

- 不要为了让它跑通而改脚本里的固定 SHA。
- 不要在发现疑似秘密后去改写历史或删提交。
- 不要把 `raw/` 里的脱敏命中当成完整秘密值去别处比对。
- 不要把产物 push 到任何远端。

## 传回给 MiniMax 时请附上

1. `WF5-MINIMAX-INPUT-001.bundle`
2. `WF5-MINIMAX-INPUT-001-MANIFEST.txt`
3. 建议连 `raw/` 一起（原始机器证据）

本输入快照**不授予** MiniMax 任何工程实施权限。
