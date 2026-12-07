# D01 — Fixed Inputs, Authorization, and Pre-Edit Integrity (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX04` · **Human Decision**: `WF5-DEC-20261206-012` (`R2`)
> **Role**: `Engineering Implementation` · **Executor**: `Antigravity`
> **Self-Test Status**: `EXECUTOR SELF-TEST` (independent regression review and Human acceptance remain `pending`)

---

## 1. 授权边界与资源政策

- **决策依据**: Human 批准 `WF5-DEC-20261206-012`（`R2`，`SUBSCRIPTION_PREFERRED / HUMAN_MONITORED`），接受 `REVIEW-003` (`6f96981429eccca6649f08ba0abd6b36a9530f78`) 的 `REQUEST CHANGES` 裁决，不接受 `FIX03` 验收，授权就 `CORE-REV3-F01`（原 `FIX03-R03 / T06`）实施 FIX04 限定设计及最小修订。
- **范围约束**: 仅允许修改 `prototypes/g0-003-atomic-state-mock/` 与 `evidence/wf5-core/g0-003-a/fix04/`。严格保护原 50 项（`test_atomic_state.py`）、FIX02 18 项（`test_fix02.py`）、`atomic_state.py`、`fix01/` 历史材料及 `docs/v5/shared-contract.md`（零字节差异）。
- **交付与停点**: 仅在本地候选分支 `fix/wf5-core-g0-003-a-fix04` 提交一个本地候选 commit，**不执行 `git push`、不创建 PR、不评论/修改 GitHub Issue、不启动真实 DeepSeek Runtime、不调用外部付费 API、不派发 subagent**；停止点为 `READY FOR FOCUSED INDEPENDENT REGRESSION REVIEW`。

---

## 2. 固定 Git 输入与上游基线核验

以下对象均在改动前通过只读 Git 对象校验并写入 [D01-integrity-results.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/D01-integrity-results.json)：

| 项目 | 固定引用 / SHA / Tree / Blob | 核验结果 |
| --- | --- | --- |
| Formal `main` | `ed637c00109c206803b13dba512c190bf22c820f` (Tree `05d4c893e23224325d911fb97516c15486ed9576`) | MATCH |
| `FIX02` Accepted Baseline | `a51aa63165a86c26e1b4c079e9cc9647b130c199` (Tree `4b492056b76ee33660fc8acd7deb54f5c4b83fd6`) | MATCH |
| `FIX03` Development Baseline (Direct Parent) | `5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842` (Tree `1abf3b81182f644a57965553119f015c9b433638`) | MATCH |
| `REVIEW-003` Independent Review | `6f96981429eccca6649f08ba0abd6b36a9530f78` (Tree `9906b97b4cef31c0cc4861fae9b96a3993271b36`) | MATCH |
| `AGY-001` Independent Review | `04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a` | MATCH |
| `AGY-002` Independent Review | `2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e` | MATCH |
| Shared Contract (`docs/v5/shared-contract.md`) | Blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` (SHA-256 `d5bb20fc9dfc142183707582ac223fbdebfee5685862ef48eaacc03a4fa45d8e`) | `0.3.0-draft / NOT FROZEN` · UNCHANGED |

---

## 3. 修改前清单校验与基线复现 (`5b2ff178...`)

1. **固定清单校验**:
   - `prototypes/g0-003-atomic-state-mock/SHA256SUMS`（FIX03 版）：`11/11` 全部匹配（见 `D01-integrity-results.json`）。
   - `evidence/wf5-core/g0-003-a/review-003/SHA256SUMS`：`49/49` 全部匹配。
2. **远端引用只读预检** ([remote-preflight.txt](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix04/remote-preflight.txt)):
   - `git ls-remote origin` 成功只读读取 `26` 条引用；确认 `refs/heads/fix/wf5-core-g0-003-a-fix04` 远端不存在。
3. **未修改 FIX03 隔离基线运行** (`baseline/`):
   - 隔离套件 `baseline/before-fix03-suite.{stdout,stderr,exit}`：`76 tests OK`（`exit=0`）。
   - 未修改 `REVIEW-003/verify_same_core.py` (`baseline/before-verify-same-core.{json,stderr,exit}`，`exit=0`) 稳定复现 `R03-T06-ACQUIRED`：
     - `release.status = "RETURNED"`
     - `evidence.status = "Denied"` (`"stale, missing or inactive grant"`)
     - `final.owner = "RELEASED"`、`final.blocked = 0`
     - `bounded_safety_assertion = "FAIL"`。
