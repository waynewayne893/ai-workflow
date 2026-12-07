# D01 — Fixed Inputs, Authorization, and Pre-Edit Integrity (`EXECUTOR SELF-TEST`)

> **Task ID**: `WF5-CORE-G0-003-A-FIX05` · **Human Decision**: `WF5-DEC-20261206-015`
> **Authorization**: `R2 Engineering + Restricted Remote Delivery` · **Executor**: `Antigravity`
> **Self-Test Status**: `EXECUTOR SELF-TEST` (independent regression review and Human acceptance remain `pending`)

---

## 1. 授权边界与豁免范围 (`WF5-DEC-20261206-015`)

- **承接前序**: 接受 `REVIEW-004` (`5d8500a846a11ff5f0f14341078f20de12b35a59`) 的 `REQUEST CHANGES` 裁决，暂缓 `FIX04` 验收，授权 Antigravity 在局部 Mock 范围关闭 `REVIEW004-F01` 并保留既有全部修复。
- **变更路径白名单**: 仅允许编辑 `prototypes/g0-003-atomic-state-mock/` 与 `evidence/wf5-core/g0-003-a/fix05/`；严格保护 `test_atomic_state.py`（50 项）、`test_fix02.py`（18 项）、`atomic_state.py`、`test_fix03.py`（8 项）、`prototypes/g0-003-atomic-state-mock/fix01/` 及 `docs/v5/shared-contract.md`（零字节差异）。
- **限定远端交付与风险豁免 (§9.1)**: 授权从 `FIX04` 固定提交 `87b94eff015c24b626a8ef51102901607fc1d9a2` 分叉创建分支 `fix/wf5-core-g0-003-a-fix05`，并在全部预检通过后执行**一次正常非强制推送**。Human 明确豁免本次指定推送涉及的分支规则/Webhook API HTTP 403 限制、Cursor/Claude 已知被动监听及由此产生的不可观测订阅资源消耗风险；**严格禁止** Force Push、二次推送、创建 PR、合并、修改 Issue 或启动外部 Runtime/Subagent。

---

## 2. 固定 Git 输入核验 (`D01-integrity-results.json`)

| 固定输入 | 验证值 (Commit / Tree / Blob) | Direct Parent | 状态 |
| --- | --- | --- | --- |
| Formal `main` | `ed637c00109c206803b13dba512c190bf22c820f` (`Tree 05d4c893e23224325d911fb97516c15486ed9576`) | — | VERIFIED |
| `FIX02` | `a51aa63165a86c26e1b4c079e9cc9647b130c199` (`Tree 4b492056b76ee33660fc8acd7deb54f5c4b83fd6`) | `523cd95a...` | VERIFIED |
| `FIX03` | `5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842` (`Tree 1abf3b81182f644a57965553119f015c9b433638`) | `a51aa631...` | VERIFIED |
| `REVIEW-003` | `6f96981429eccca6649f08ba0abd6b36a9530f78` (`Tree 9906b97b4cef31c0cc4861fae9b96a3993271b36`) | `5b2ff178...` | VERIFIED |
| `FIX04` (Direct Parent) | `87b94eff015c24b626a8ef51102901607fc1d9a2` (`Tree 6435c948ba0d40c9fe71ba23cc26cb3e9f6132a9`) | `5b2ff178...` | VERIFIED |
| `REVIEW-004` | `5d8500a846a11ff5f0f14341078f20de12b35a59` (`Tree c80b0cd09924f7fa1c57fd6961078167f6ea0172`) | `87b94eff...` | VERIFIED |
| Shared Contract (`docs/v5/shared-contract.md`) | Blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` (`sha256: d5bb20fc...4fa45d8e`) | — | `0.3.0-draft / NOT FROZEN` |
| `FIX04.patch` | `sha256: da5900187186ea44c067bae64bc98499b509950124871ece91fa0d1e1662fe3e` | — | VERIFIED |

---

## 3. 修改前清单校验与基线复现 (`verify_baseline.py`)

1. **历史固定清单**:
   - `FIX04` 原型清单 (`prototypes/g0-003-atomic-state-mock/SHA256SUMS`): `12/12 OK`。
   - `FIX04` 证据清单 (`evidence/wf5-core/g0-003-a/fix04/SHA256SUMS`): `59/59 OK`。
   - `REVIEW-004` 证据清单 (`evidence/wf5-core/g0-003-a/review-004/SHA256SUMS`): `76/76 OK`。
   - 五份历史验证脚本 SHA-256（`agy001`, `agy002_d05_d07`, `agy002_p03_p05`, `review003_same_core`, `review004_lifecycle`）均已核验并写入 [D01-integrity-results.json](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/D01-integrity-results.json)。
2. **只读远端预检** ([remote-preflight.txt](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/remote-preflight.txt)、[github-preflight-readonly.txt](file:///home/antigravity/waynewayne893/ai-workflow/evidence/wf5-core/g0-003-a/fix05/github-preflight-readonly.txt)):
   - `refs/heads/fix/wf5-core-g0-003-a-fix05` 在远端不存在；现有保护引用全部固定记录。
   - `gh api` 查询显示 `workflows=0`、`open_prs=[]`、`permissions.push=true`；分支规则、`hooks`、`check-suites` 与 `check-runs` 对当前 OAuth 集成均返回 `HTTP 403`（规则/Webhook 403 已在 `WF5-DEC-20261206-015 §9.1` 明确豁免；`check-suites`/`check-runs` 集成权限受限同样仅作只读事实保留）。
3. **未修改 `FIX04` 基线复现 (`baseline/`)**:
   - `baseline/before-fix04-suite.{stdout,stderr,exit}`: `88 tests OK` (`exit=0`)。
   - `baseline/before-verify-lifecycle.{json,stderr,exit}` (`exit=0`): 完整复现 **`REVIEW004-F01`**：`C04-after-admission-reconcile`、`C04-after-admission-cancel`、`C04-after-admission-event` 均呈 `bounded_safety="FAIL"`, `release.status="RETURNED"`, `successor="run-2"`, `fake_final=[2, 2]`；`C04-before-acquisition-control` 保持 `ownership="RELEASED"`。
