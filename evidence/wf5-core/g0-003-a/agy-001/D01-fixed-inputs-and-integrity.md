# D01 — 固定输入、Git Tree、哈希清单与补丁一致性核验

- **Authorization**: `WF5-DEC-20261206-002` (`APPROVED / ACTIVE`, `R2 — SCOPED ISOLATED ENGINEERING VERIFICATION`)
- **Review Node**: `WF5-CORE-G0-003-A-AGY-001` (Corresponding Review: `WF5-CORE-G0-003-A-REVIEW-002` / Strategic Decision: `WF5-DEC-20261206-001`)
- **Machine Evidence**: [D01-integrity-results.json](./D01-integrity-results.json)

---

## 1. 固定 Git 提交、Tree 与正式共享契约核验

| 对象 | 预期值 | 实测值 | 核验结论 |
| --- | --- | --- | --- |
| Formal Main | `ed637c00109c206803b13dba512c190bf22c820f` | `ed637c00109c206803b13dba512c190bf22c820f` | **MATCH** |
| Original Candidate | `08b06e14ec479602802759de6d358e0125d01dc6` | `08b06e14ec479602802759de6d358e0125d01dc6` (Parent: `ed637c00...`) | **MATCH** |
| Original Git Tree | `1bb3b79b0efd2bdbbaedf8002beee88dde209418` | `1bb3b79b0efd2bdbbaedf8002beee88dde209418` | **MATCH** |
| FIX01 Candidate (`feat/wf5-g0-003-atomic-state-mock`) | `523cd95a70ef00165f8b64bdb55cb17209cfdf95` | `523cd95a70ef00165f8b64bdb55cb17209cfdf95` (Direct Parent: `08b06e14...`) | **MATCH** |
| FIX01 Git Tree | `c6141790197b2203027af29fa310832a2d0677a0` | `c6141790197b2203027af29fa310832a2d0677a0` | **MATCH** |
| Shared Contract (`docs/v5/shared-contract.md`) | `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` | `ed637c00` / `08b06e14` / `523cd95a` 三提交均一致 (`NOT FROZEN`) | **MATCH (0 变更)** |

- **改动范围核验**：
  - `ed637c00..08b06e14`：共 **10** 个新增文件（`A`），100% 位于 `prototypes/g0-003-atomic-state-mock/`。
  - `08b06e14..523cd95a`：共 **37** 个变更文件（4 个 `M`：`SHA256SUMS`、`atomic_state.py`、`mock.py`、`test_atomic_state.py`；33 个 `A` 均位于 `prototypes/g0-003-atomic-state-mock/fix01/`），正式文档、Shared Contract 及仓库其余目录 **0 改动**。

---

## 2. 原始字节清单与补丁一致性核验

| 清单 / 制品 | 清单 SHA-256 | 逐字节复算 (`open(..., "rb")`) | `sha256sum -c` RC | 状态 |
| --- | --- | --- | ---: | --- |
| 原型清单 (`08b06e14`: `prototypes/g0-003-atomic-state-mock/SHA256SUMS`) | `afe0a144061a27d8e2bc02790a7b3eb5333efa1b65eb71b9bd1969948a9ac8c4` | **9 / 9 匹配** | `0` | **VERIFIED** |
| 原型清单 (`523cd95a`: `prototypes/g0-003-atomic-state-mock/SHA256SUMS`) | `627fd2b1bb54ea5bf0fab41f55457475e96db69b99e9a0cc36aeea96d277b0e2` | **9 / 9 匹配** | `0` | **VERIFIED** |
| FIX01 清单 (`523cd95a`: `.../fix01/SHA256SUMS`) | `4ce21c271bc7aaef3e0bfee020163327aa1ea198a7ee66323cc62d9842a3dfeb` | **32 / 32 匹配**（无未登记遗漏文件） | `0` | **VERIFIED** |
| REVIEW-001 摘录清单 (`.../fix01/evidence/review-001/SHA256SUMS`) | `8cd195559893960c6c2b46e1275c6a209b6b69b360b44390b28e9bf234f8c975` | **6 / 6 匹配** | `0` | **VERIFIED** |

- **`FIX01.patch` 一致性**：
  - 原始字节 SHA-256 实测 `a7b5824e0ac39ff663f7438356d76c77885826d359dcefeba31484da07d0f329`（与预期完全一致）。
  - 在隔离拷贝 `$WORK/repo-patched`（基线 `08b06e14`）上执行 `git apply --check` 与 `git apply` 均返回 `0`；随后 `diff -ruN --exclude=fix01` 对比 `$WORK/repo-fix01` 返回 `0`，**10 / 10** 非 `fix01/` 原型文件（含权限模式）100% 逐字节一致。

---

## 3. 远端清单、`db02.json` 快照与离线 ZIP 分别登记边界

### 3.1 `fix01/evidence/db02.json` 制品交叉核对发现

对 `fix01/evidence/db02.json` 所列 10 项 `artifacts` 与远端 `523cd95a` 树实际文件逐一比对：
- **7 / 10** 完全匹配。
- **`README.md`** 与 **`WF5-CORE-G0-003-A-FIX01-RECEIPT.md`**：`db02.json` 保留的是远端提交前离线包内的历史快照哈希（分别为 `b522fc39...` 与 `582d6b26...`），而 GitHub 树实际字节已更新为交付版（`f47d78b8...` 与 `455aee28...`，并与 `fix01/SHA256SUMS` 匹配）。
- **`evidence/WF5-CORE-G0-003-A-REVIEW-001-evidence.zip`**（`e29e635efa1da7be812a32b5570701942af3be9155803817a38eb37bb1b36d26`）：在 GitHub 树中**不存在**（仅含 `evidence/review-001/` 文本摘录），记为 **`ABSENT_FROM_GITHUB / UNVERIFIED`**。

### 3.2 离线历史压缩包独立登记（均 `NOT_IN_GITHUB_REPO / UNVERIFIED`）

遵守审查规则：**远端 GitHub 清单验证通过不得外推为原始离线 ZIP 已验证**。以下三份离线 ZIP 均不在 GitHub 固定树中，无法独立取得原始字节，一律明确标记为 **`UNVERIFIED`**：

| 历史/离线压缩包 | 文档声明 SHA-256 | GitHub 仓库存在性 | 独立验证状态 |
| --- | --- | --- | --- |
| Original Engineering ZIP (`REVIEW-001.txt` 引用) | `83b14fa06af5f08205e0455499e56b2fa6ebc2e29e44db2fc8c2a418c60bd31d` | 不存在 | **`UNVERIFIED`** |
| REVIEW-001 Evidence ZIP (`fix01/README.md` 与 `db02.json` 引用) | `e29e635efa1da7be812a32b5570701942af3be9155803817a38eb37bb1b36d26` | 不存在（仅 `review-001/` 6 项文本可核验） | **`UNVERIFIED`** |
| FIX01 Full ZIP (`fix01/README.md` 引用) | `d314d5aea538a968e6b48de1888bf3ab054c5e4beef592286a7bdf6d142322e5` | 不存在（仅 `fix01/` 仓库摘录可核验） | **`UNVERIFIED`** |
