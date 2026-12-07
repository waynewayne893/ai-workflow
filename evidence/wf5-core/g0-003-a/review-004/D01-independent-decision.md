# D01 — REVIEW-004 独立裁决

**REQUEST CHANGES。暂缓 G0-003-A 限定验收。** 本复核依据 WF5-DEC-20261206-014，评估固定 FIX04 `87b94eff015c24b626a8ef51102901607fc1d9a2` 相对 FIX03 的增量。历史实现部分曾由 Codex 参与，本轮独立性仅限 FIX04 增量。

原 CORE-REV3-F01 / FIX03-R03 / T06 的正常竞争路径已关闭。相同历史脚本在 FIX03 观测到竞争释放成功及反证被拒，在 FIX04 观测到竞争释放被拒、可信反证落盘、保留占用。独立对照进一步确认后继认领被拒。

**REVIEW004-F01（阻断）**。取得当前绑定的可信反证后，如果 SQLite 包装层在冲突提交前抛出普通处理异常，事务回滚，Core 清除在途令牌，未确认集合保持为空。随后 release 使用旧停止证明，提交 `RELEASED`，允许同一 Global Ownership Key 启动后继。这违反本轮 C04(5)/(7) 及安全释放要求。同一个存活 Core 内两轮均复现，覆盖 reconcile、cancel、event 三个入口。证据及最小复现见 [D05–D06](D05-D06-lifecycle.md)。

| 制品项 | 证据 |
| --- | --- |
| D02 | [固定输入、清单与补丁重建](D02-integrity.md) |
| D03、D04 | [两轮回归及历史反例](D03-D04-regression-and-original-blocker.md) |
| D05、D06 | [生命周期、入口、锁与故障](D05-D06-lifecycle.md) |
| D07 | [保护项及测试迁移](D07-migration.md) |
| D08、D09 | [历史回放、实测及研究边界](D08-D09-history-and-measurement.md) |
| D10、D11 | [治理](D10-governance.md) 和 [DB-02](D11-db02-review.json) |
| D12 | [复现](D12-reproduce.md) 和 [SHA-256](SHA256SUMS) |
