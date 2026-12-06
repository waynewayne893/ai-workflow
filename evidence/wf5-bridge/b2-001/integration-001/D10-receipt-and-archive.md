# DB-02 Receipt and Historical Archive Mapping

本次工程回执采用 Shared Contract 的 DB-02 引用结构，按执行、独立复核和人工验收记录 `succeeded / pending / pending`。由于回执在候选提交内，`candidate_commit_sha` 保持 null，固定父提交、源码补丁哈希与两轮本地记录均在回执中。远端候选身份来自读回后的 Git 树和 Issue 回执。两个本地隔离进程没有 GitHub Actions 原生 run ID。 [本次 DB-02](D10-db02.json) · [固定契约 §3](https://github.com/waynewayne893/ai-workflow/blob/ed637c00109c206803b13dba512c190bf22c820f/docs/v5/shared-contract.md) · [DB-02 字段](https://github.com/waynewayne893/ai-workflow/blob/ed637c00109c206803b13dba512c190bf22c820f/AGENTS.md#db-02--证据与验收)

| 来源 | 历史值及规范化 |
| --- | --- |
| M02 D10 | 原始文件含 BOM，`execution.status=delivered`。该词记录归档交付。归档按固定 commit、tree、原字节摘要和 Issue 回执核验；历史 Runtime 执行 UNVERIFIED。 |
| M03 D10 | 原始文件自述 `db02_formal=false`、`execution.status=archive_prepared`。准备值按历史原样登记，归档交付由独立提交证据确认。 |
| M02、M03 历史 SHA256SUMS | 两份清单均有 BOM。另存排序且无 BOM 的清单，条目仍为原始 D01–D10 字节的 SHA-256。可在相应历史归档目录用 `sha256sum -c` 复算新的清单。 |
| M02、M03 历史 D08 | 从已通过哈希核验的 D01–D07、D09 重组新的无 BOM 文档，避免嵌入段落的错码。重建版仍标 `reconstructed`，历史归档原件和历史状态保持可追溯。 |
| 历史资源 | DSH 调用次数和实际费用 UNKNOWN，平台外部活动 UNVERIFIED。历史自述保留来源。 |

[历史映射及字节摘要](D10-archive-normalization.json) · [规范化附录](D10-normalized/) · [M02 交付](https://github.com/waynewayne893/ai-workflow/issues/5#issuecomment-7457960677) · [M03 交付](https://github.com/waynewayne893/ai-workflow/issues/5#issuecomment-7458342138)
