# D12 — Independent Reproduction Instructions (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX05` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Direct Parent (FIX04)**: `87b94eff015c24b626a8ef51102901607fc1d9a2` (Tree `6435c948ba0d40c9fe71ba23cc26cb3e9f6132a9`)
> **Target Delivery Branch**: `fix/wf5-core-g0-003-a-fix05`

独立复核者（如 Codex）可在隔离副本内执行以下只读命令完整复算 `FIX05` 交付制品（全部使用 `python3 -B`，不写缓存文件，不触碰正式共享契约）：

---

## 1. 清单完整度与受保护文件零差异验证

在仓库根目录执行：

```bash
sha256sum -c evidence/wf5-core/g0-003-a/fix05/SHA256SUMS
(cd prototypes/g0-003-atomic-state-mock && sha256sum -c SHA256SUMS)
git diff --exit-code 87b94eff015c24b626a8ef51102901607fc1d9a2 HEAD -- \
  prototypes/g0-003-atomic-state-mock/atomic_state.py \
  prototypes/g0-003-atomic-state-mock/test_atomic_state.py \
  prototypes/g0-003-atomic-state-mock/test_fix02.py \
  prototypes/g0-003-atomic-state-mock/test_fix03.py \
  prototypes/g0-003-atomic-state-mock/fix01 \
  docs/v5/shared-contract.md
```

---

## 2. 从 `87b94eff...` 干净重放 `FIX05.patch` 并运行两轮隔离回归 (`102` 项) + C6 度量

```bash
bash evidence/wf5-core/g0-003-a/fix05/D06-two-round-regression/reproduce.sh
```

脚本将自 `git archive 87b94eff015c24b626a8ef51102901607fc1d9a2` 导出至两个独立临时目录，应用 `--whitespace=error` 检查后的 `FIX05.patch`，复算 13 项原型清单，每轮运行 `python3 -B -m unittest discover -v`（预期 `102/102 OK`、`50+18+8+12+14`）及完整 C6 `FakeStarter` 创建/结束采样计数，并校验原 68 项测试与 `FIX02` 基线完全一致。

---

## 3. 执行全部独立历史脚本兼容回放 (`REVIEW-004`、`REVIEW-003`、`AGY-001`、`AGY-002`)

```bash
python3 -B evidence/wf5-core/g0-003-a/fix05/scripts/run_historical_replays.py
```

或在已打好补丁的隔离 `prototypes/g0-003-atomic-state-mock` 目录直接运行 `REVIEW-004` 原版探针：

```bash
PYTHONPATH="$PWD" python3 -B <(git show 5d8500a846a11ff5f0f14341078f20de12b35a59:evidence/wf5-core/g0-003-a/review-004/verify-lifecycle.py)
```

预期确认：`C04-after-admission-reconcile`、`C04-after-admission-cancel`、`C04-after-admission-event` 均输出 `bounded_safety: "HELD"`、`release.status: "Denied"` (`"needs reconciliation"`)、`successor: null`、`fake_final: [1, 1]`，且 `C04-before-acquisition-control` 保留 `"RELEASED"`。
