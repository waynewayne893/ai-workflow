# D03–D04 — 两轮独立回归及原阻断复核

| 隔离轮 | 原始 | FIX02 | 迁移 FIX03 | FIX04 | 通过 | 失败／跳过／线程异常／超时 | 退出 |
| --- | ---: | ---: | ---: | ---: | ---: | --- | ---: |
| 1 | 50 | 18 | 8 | 12 | 88 | 0／0／0／0 | 0 |
| 2 | 50 | 18 | 8 | 12 | 88 | 0／0／0／0 | 0 |

两轮使用不同原型副本和 SQLite 临时目录。原始命令、stdout、stderr、退出码和版本随证据提交。两轮结构化结果逐项一致。原 68 项与固定 FIX02 历史机器可读结果逐项一致。详见 [比较结果](review-comparison.json)。

直接运行 REVIEW-003 固定版本的 `verify_same_core.py`。FIX03 的 `R03-T06-ACQUIRED` 中，可信 RUNNING 已返回，竞争 release 返回成功，旧 Grant 变为 `RELEASED`，随后证据处理被拒。FIX04 的同一脚本中，release 返回 `Denied`，证据返回 `CONFLICT`，Journal 含 `ACTIVE_AFTER_STOP_CONFLICT`，最终 `RELEASE_PENDING` 且 blocked=1。独立屏障对照确认后继认领也是 `Denied`，Fake 调用／实际实例保持 1/1。

真正 release-first 的独立对照成功提交释放。旧 reconcile/cancel 未发出外部调用，迟到旧事件未污染后继，后继可正常启动。两类顺序的原始轨迹在 [定向结果](lifecycle-final-1.json) 及 [历史比较](review-comparison.json)。
