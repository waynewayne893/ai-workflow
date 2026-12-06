# D02 — Integrity and Patch Verification (`WF5-BR-B2-INTEGRATION-AGY-001`)

> **Dimension Verdict: `PASS`**
> 依据：[verify_integrity.py](scripts/verify_integrity.py) · [D02-integrity-results.json](D02-integrity-results.json)

---

## 1. Fixed Ancestry, Commit, Tree & Remote Branch Verification

所有固定输入 SHA、父子血缘关系、Git Tree 以及远端分支均由本地 Git 对象数据库与 `git ls-remote origin` 独立复核：

| Role | Expected Commit SHA | Tree SHA | Expected Parent SHA | Result |
| --- | --- | --- | --- | --- |
| Formal Main | `ed637c00109c206803b13dba512c190bf22c820f` | `05d4c893e23224325d911fb97516c15486ed9576` | (`e137c9d1...`, `ff01cebc...`) | **MATCH** |
| Original B2 | `c5ba2401d38fa6d07d80ed595b6de22bb701c595` | `67cc77dfcbf71e00869f9cffcf7265c7973e643c` | `ed637c00109c206803b13dba512c190bf22c820f` | **MATCH** |
| Bridge FIX01 | `06eb9ce04e0aac9499aee8243e4235a40f9ec87d` | `c8fcb5d06f4794f607abce871e9cafb1781560a1` | `c5ba2401d38fa6d07d80ed595b6de22bb701c595` | **MATCH** |
| AGY-002 | `eac9b7de9497e35da0b24c8c9f00693256d4e5cc` | `d068e59f739be08eaa475a96dce039aef3ac4ba3` | `06eb9ce04e0aac9499aee8243e4235a40f9ec87d` | **MATCH** |
| M02 Accepted | `2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030` | `7c4f487945f68c81d50df03280c014491eb4db07` | `eac9b7de9497e35da0b24c8c9f00693256d4e5cc` | **MATCH** |
| M03 Accepted / Integration Parent | `4b8b92226e727385abc288f994b86e51ee0e4cef` | `5b90099af3c8c72f6828b4dcf86e837774043d61` | `2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030` | **MATCH** |
| Integration Candidate (`experiment/wf5-bridge-b2-integration-001`) | `7dee54ff4b84439b08dc3c89699f862cef24a15c` | `b6cf82d1af4c678e3115e4a3e5ac6f281429363d` | `4b8b92226e727385abc288f994b86e51ee0e4cef` | **MATCH** |
| Core Independent Review (`review/wf5-core-g0-003-a-agy-001`) | `04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a` | — | — | **MATCH (`REQUEST CHANGES`)** |

- 远端 `origin` 分支 `refs/heads/experiment/wf5-bridge-b2-integration-001` 指向 `7dee54ff4b84439b08dc3c89699f862cef24a15c`，与固定候选一致。
- Core 独立审查证据 `evidence/wf5-core/g0-003-a/agy-001/D09-independent-review-decision.md`（于 `04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a`）确认为 `REQUEST CHANGES`。

---

## 2. Changed Files, Historical Preservation & Protected Assets

对 `4b8b92226e727385abc288f994b86e51ee0e4cef..7dee54ff4b84439b08dc3c89699f862cef24a15c` 独立执行 `git diff --name-status` 与 `git ls-tree -r --full-tree` 比对：

- **新增文件数**: **51 项**（`A` = 51，`M` = 0，`D` = 0）：
  - `experiments/wf5-bridge-b2/` 下 **7 项**（`src/dsh/` 3 项 + `test/dsh*` 4 项）
  - `evidence/wf5-bridge/b2-001/integration-001/` 下 **44 项**（43 项清单内文件 + `SHA256SUMS` 自身）
- **历史文件保持**: 父提交 `4b8b9222...` 的全部 **140 项**文件在候选提交 `7dee54ff...` 中拥有完全一致的 Git Blob SHA 与文件模式（191 - 140 = 51）。
- **继承的 FIX01 实验文件**: 原有 **23 项**（不含上述 7 项新增）与 `06eb9ce0...` 完全一致。
- **三份 `0.2.0-experimental.3` Schema（未修改）**:
  - `experiments/wf5-bridge-b2/interfaces/native-capability-descriptor.schema.json`: SHA-256 `75b238d716a7e2eb1c41812ff5fc9806285effcb32526e3dae9022192b6bba36`（与 FIX01/M03 一致）
  - `experiments/wf5-bridge-b2/interfaces/native-event-envelope.schema.json`: SHA-256 `4e28753d779d61c3f69361a6a85edb179fb0940815675a730ced1e94cc7bee96`（与 FIX01/M03 一致）
  - `experiments/wf5-bridge-b2/interfaces/native-adapter-fixture.schema.json`: SHA-256 `409857c235219a9386e2e423b7f62181e1855149ce47437cc238bc13a26ec06d`（与 FIX01/M03 一致）
- **正式共享契约（未修改 / 未冻结）**:
  - `docs/v5/shared-contract.md`: SHA-256 `d5bb20fc9dfc142183707582ac223fbdebfee5685862ef48eaacc03a4fa45d8e`、Git Blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8`，与 Formal Main (`ed637c00...`) 及 M03 (`4b8b9222...`) 逐字节一致，正文标明 `v0.3.0-draft` 及 `接口未冻结`。

---

## 3. Independent Checksum & Manifest Verification

未使用 Codex 已有校验输出，独立从 Git 对象流读取原始字节复算 SHA-256：

- **`evidence/wf5-bridge/b2-001/integration-001/D12-source.patch`** (`68,034` bytes):
  - 复算 SHA-256 = `582b596b206f053206adba2c783a30bce50c3940f8f9467266c0d61124de9c82` (**MATCH**)。
- **`evidence/wf5-bridge/b2-001/integration-001/SHA256SUMS`**:
  - UTF-8 无 BOM；自身 SHA-256 = `6f404de08fc41be75d25f4e6c329ab91d2a93f2844444839a4868c794fa2e3b0` (**MATCH**)。
  - 覆盖 **50/50** 项记录（即除 `SHA256SUMS` 自身外的全部 50 项新增文件），**0 mismatch**。
- **M02 / M03 历史清单复核**:
  - `m02-001/D11-SHA256SUMS` 含 UTF-8 BOM；剥离清单自身 BOM 后 10/10 条目与 `2c1e7afd...` 原始字节 SHA-256 一致，规范化无 BOM 版 `D10-normalized/m02-original-byte-SHA256SUMS` 10/10 一致。
  - `m03-001/D11-SHA256SUMS` 含 UTF-8 BOM；剥离清单自身 BOM 后 10/10 条目与 `4b8b9222...` 原始字节 SHA-256 一致，规范化无 BOM 版 `D10-normalized/m03-original-byte-SHA256SUMS` 10/10 一致。

---

## 4. Isolated Reconstruction & Byte-by-Byte Patch Comparison (7/7)

在隔离目录 `scratch/wf5-br-b2-integration-agy-001/integrity-rebuild/repo` 中执行：
1. `git archive 4b8b92226e727385abc288f994b86e51ee0e4cef | tar -x`
2. `git apply --check D12-source.patch && git apply D12-source.patch`

重建后目录共 **147 项**文件（140 项父提交文件 + 7 项补丁新增文件），0 多余文件、0 差异。7 项新增源码与测试文件逐字节对比 `7dee54ff4b84439b08dc3c89699f862cef24a15c` 结果如下：

| File Path | Size (Bytes) | Rebuilt & Candidate SHA-256 | Byte Identical |
| --- | ---: | --- | --- |
| `experiments/wf5-bridge-b2/src/dsh/capabilities.ts` | 2,345 | `1a32acfd81bbe62c9f23b4238cfaf7efe2487b1a4b4062ee63e75ac3390b1505` | **YES** |
| `experiments/wf5-bridge-b2/src/dsh/capability-mapping.json` | 9,176 | `7792928b7cb01107283e6c2471692c683b4b8dd6da2221cdd61e5488654b6bfd` | **YES** |
| `experiments/wf5-bridge-b2/src/dsh/events.ts` | 13,576 | `44f0d589b7cce9ce40de0e68f451505e0345513cf749ac721221739c4eb95ad6` | **YES** |
| `experiments/wf5-bridge-b2/test/dsh.integration.test.ts` | 28,687 | `b4bb4639b0607269be35928d85146af68ac05dfbc2fb7893bf247b80e66440ab` | **YES** |
| `experiments/wf5-bridge-b2/test/dsh/fixtures.ts` | 6,116 | `dbe62873627023be889046e5b12baac957796cf4283cda18d1c3a8443d1c1f43` | **YES** |
| `experiments/wf5-bridge-b2/test/dsh/generate.ts` | 410 | `0acb29250c594f4dbd1ca6193d40452f41638e9340efc52c148b7551d2b99626` | **YES** |
| `experiments/wf5-bridge-b2/test/dsh/inputs.json` | 4,876 | `1084a4325fdb64ef5335dff615dac2a4c81c3c7e9ea1489a7e485bcad2b3090e` | **YES** |
