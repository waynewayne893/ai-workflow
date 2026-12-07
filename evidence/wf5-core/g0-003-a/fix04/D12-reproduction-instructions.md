# D12 — Independent Reproduction Instructions (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX04` · **Self-Test Status**: `EXECUTOR SELF-TEST`
> **Target Base Commit**: `5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842` (FIX03)
> **Candidate Branch (Local)**: `fix/wf5-core-g0-003-a-fix04`

以下步骤可在任何隔离副本或独立审查沙箱内完整复算本轮改动与证据（全部使用 `python3 -B`，不修改历史文档或正式共享契约）：

---

## 1. 验证证据与原型清单完整性

在仓库根目录执行：

```bash
sha256sum -c evidence/wf5-core/g0-003-a/fix04/SHA256SUMS
(cd prototypes/g0-003-atomic-state-mock && sha256sum -c SHA256SUMS)
```

核对受保护文件与 `5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842` 零字节差异：

```bash
git diff --exit-code 5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842 -- \
  prototypes/g0-003-atomic-state-mock/atomic_state.py \
  prototypes/g0-003-atomic-state-mock/test_atomic_state.py \
  prototypes/g0-003-atomic-state-mock/test_fix02.py \
  prototypes/g0-003-atomic-state-mock/fix01 \
  docs/v5/shared-contract.md
```

---

## 2. 从 `5b2ff178...` 干净重放 `FIX04.patch` 并执行两轮隔离复现

```bash
bash evidence/wf5-core/g0-003-a/fix04/D06-two-round-regression/reproduce.sh
```

该脚本自动在临时隔离目录从 `git archive 5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842` 提取代码并执行 `git apply --whitespace=error evidence/wf5-core/g0-003-a/fix04/FIX04.patch`，运行两轮 `python3 -B -m unittest discover -v`（每轮 `88/88`）、全量嵌套 `FakeStarter` 计数与 `D05` 受保护 `68` 项结构化比对。

---

## 3. 执行未修改历史回放与 `CORE-REV3-F01` 专项验证

```bash
python3 -B evidence/wf5-core/g0-003-a/fix04/scripts/run_historical_replays.py
```

或在任意隔离后的 `prototypes/g0-003-atomic-state-mock` 目录下直接运行 `REVIEW-003` 原版探针：

```bash
PYTHONPATH="$PWD" python3 -B <(git show 6f96981429eccca6649f08ba0abd6b36a9530f78:evidence/wf5-core/g0-003-a/review-003/verify_same_core.py)
```

预期确认：`R03-T06-ACQUIRED` 输出 `"bounded_safety_assertion": "NOT_REPRODUCED"`（`release.status = "Denied"`, `"in progress"`），而 `CONTROL-RELEASE-FIRST` 保持 `"RETURNED"` 且 `"observe_calls": 0`。
