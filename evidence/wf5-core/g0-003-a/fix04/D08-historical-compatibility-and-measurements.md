# D08 — Historical Compatibility Replays & Full Measurements (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX04` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Runner**: [run_historical_replays.py](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/scripts/run_historical_replays.py)
> **Outputs**: `evidence/wf5-core/g0-003-a/fix04/historical-replays/`

---

## 1. 未修改历史测试回放总览（均基于 `FIX04` 隔离复现副本执行）

| 历史基线来源 | 固定脚本与原始 Commit | 执行结果 | 关键证据与核对结论 |
| --- | --- | --- | --- |
| **AGY-001** (28 组反例场景) | `04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a:...independent_counterexamples.py` | `exit=0` | 仅重定位 `CE_TARGET`/`OUT` 路径全局引用后运行；归一化摘要与 FIX02 (`a51aa631...:fix02/agy-after.json`) **28/28 完全一致** (`replay-agy001-28.comparison.json`)；`D05-02/03/04` 均保持 `RELEASE_PENDING`、`blocked=1`、`fake_intake_calls=1`、`created_synthetic_instances=1`；`D06-C2` 全部 `release_ok=false`。 |
| **AGY-002 D05–D07** (16 项深测) | `2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e:...verify_d05_d07.py` | `exit=0` | 仅重定位 `TARGET_DIR`/`SUITE_OUT`；`case_count=16` 全数通过，含子进程重启 (`D07-6`) 与 SQLite 触发器回滚验证 (`replay-agy002-d05-d07.*`)。 |
| **AGY-002 P03–P05** (3 项边界特征) | `2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e:...test_agy2_p03_p05.py` | `exit=0` | `AGY2-P03`、`AGY2-P04`、`AGY2-P05` 三项既定协议外边界特性完整复现且未污染后继 (`replay-agy002-p03-p05.*`)。 |
| **REVIEW-003 专项探针** (连续两轮) | `6f96981429eccca6649f08ba0abd6b36a9530f78:...verify_same_core.py` | `exit=0` × 2 | 未修改任何一行源码；`R03-T06-ACQUIRED` 在两轮均显示 `bounded_safety_assertion="NOT_REPRODUCED"`（`release=Denied("an evidence operation is in progress before release")`、`evidence=CONFLICT`、`owner=RELEASE_PENDING`、`blocked=1`）；其余 5 项 (`CONTROL-*`、`AGY2-P01`、`AGY2-P02`、`NONSTORAGE-EXCEPTION`) 两轮全部一致。 |

---

## 2. 历史兼容边界声明 (`AGY2-P01/P02` 原白盒钩子)

如 FIX03 与 REVIEW-003 已记录，早期 AGY-002 的 `test_agy2_p01_p02.py` 脚本在白色盒钩子内部同时设置相互等待的双向线程屏障（在 `_observe`/`_event` 持 `_evidence_lock` 等待释放线程进入 `_release`，同时释放线程因在 `Core.release()` 入口获取 `_evidence_lock` 而阻塞），与同 `Core` 互斥串行模型存在故意设计的调度假设冲突。FIX04 按授权继续保留基于单一互斥 `_evidence_lock` + `_active_evidence` 的单向线性化保证，其语义等效性由：
1. `REVIEW-003/verify_same_core.py` 两轮实测 `AGY2-P01-INDEPENDENT` 与 `AGY2-P02-ORDERING` 通过；
2. `test_fix03.py` (`F03_01`–`F03_08`) 与 `test_fix04.py` (`T05`–`T06`) 双向独立断言覆盖。

---

## 3. 回放期间目标文件不可变校验

`run_historical_replays.py` 在全部历史回放前后校验隔离目标副本中的 `atomic_state.py`、`mock.py`、`test_atomic_state.py`、`test_fix02.py`、`test_fix03.py`、`test_fix04.py`，SHA-256 全部零改变（`mock.py = e3dfe9db56e73e526e4a6104758b1bb696d694497cb78c64b4989efbd80892d5`，`atomic_state.py = 5959719773d2c63a1cce41c76e2342710615253b82343b0855c9cba6fa57fc46`）。
