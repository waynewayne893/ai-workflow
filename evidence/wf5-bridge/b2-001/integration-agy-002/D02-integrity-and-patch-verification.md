# D02 — Integrity and Patch Verification (`WF5-BR-B2-INTEGRATION-AGY-002`)

> **Dimension Verdict: `PASS`**  
> **Machine Record**: [`D02-integrity-results.json`](D02-integrity-results.json)

---

## 1. Fixed Commits, Trees, and Remote Branch State

All fixed inputs from `WF5-BR-B2-INTEGRATION-AGY-HAR-002` matched Git objects verified directly from read-only fetch/checkout (`REPO_RO`):

| Reference / Artifact | Expected Fixed Value | Verified Match |
| --- | --- | --- |
| Formal Main (`refs/heads/main`) | `ed637c00109c206803b13dba512c190bf22c820f` | Exact match |
| Bridge B2 FIX01 (`fix/wf5-bridge-b2-fix01`) | `06eb9ce04e0aac9499aee8243e4235a40f9ec87d` | Exact match |
| Bridge B2 AGY-002 (`review/wf5-bridge-b2-agy-002`) | `eac9b7de9497e35da0b24c8c9f00693256d4e5cc` | Exact match |
| M02 Accepted (`research/wf5-bridge-b2-m02-001`) | `2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030` | Exact match |
| M03 Accepted (`research/wf5-bridge-b2-m03-001`) | `4b8b92226e727385abc288f994b86e51ee0e4cef` | Exact match |
| Original Integration (`experiment/wf5-bridge-b2-integration-001`) | `7dee54ff4b84439b08dc3c89699f862cef24a15c` | Exact match |
| AGY-001 / FIX01 Parent (`review/wf5-bridge-b2-integration-agy-001`) | `9d0535e02da38b436109c93222adc375872ecf20` | Exact match |
| Integration FIX01 Candidate (`fix/wf5-bridge-b2-integration-fix01`) | `e9bd2a408e50850526bd40f9fda924367ecb44b4` | Exact match |
| FIX01 Candidate Tree | `3451b6a4a931488673cd027208988e9a6b028bf3` | Exact match |
| Shared Contract Blob (`0.3.0-draft / NOT FROZEN`) | `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` | Exact match |
| Core G0-021 Fixed Inputs (`fix02` / `agy-002`) | `a51aa63165a86c26e1b4c079e9cc9647b130c199` / `2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e` | Exact match |
| Target Branch Prior Existence (`review/wf5-bridge-b2-integration-agy-002`) | Absent before push | Verified absent |

---

## 2. Diff, Manifest, and Isolated Patch Rebuild Checks

- **Total Changed Files (`9d0535e0...e9bd2a40`)**: `48`
  - **Engineering Source & Test Changes (`8`)**:
    - Modified: `experiments/wf5-bridge-b2/src/bridge.ts`
    - Modified: `experiments/wf5-bridge-b2/src/core.ts`
    - Modified: `experiments/wf5-bridge-b2/src/dsh/capabilities.ts`
    - Modified: `experiments/wf5-bridge-b2/src/dsh/events.ts`
    - Modified: `experiments/wf5-bridge-b2/src/runtime.ts`
    - Added: `experiments/wf5-bridge-b2/test/dsh.integration-fix01.test.ts`
    - Modified: `experiments/wf5-bridge-b2/test/dsh.integration.test.ts`
    - Modified: `experiments/wf5-bridge-b2/test/dsh/inputs.json`
  - **Evidence Added (`40`)**: All files strictly under `evidence/wf5-bridge/b2-001/integration-fix01/`.
- **Manifest Verification**: `evidence/wf5-bridge/b2-001/integration-fix01/SHA256SUMS` SHA-256 = `e3ab58b6552aaf17bfb19e6b3b3cc9ffad5ec0ccf7a4e5a18e5417f15c49e4ea`; **`47/47`** manifest entries verified OK.
- **Patch Verification**: `evidence/wf5-bridge/b2-001/integration-fix01/D12-source.patch` SHA-256 = `5ec4e819fab938ca597b6dfd1c7184bd0205256c827209147e4e5ed97f94bafb`; byte-identical to fresh `git diff 9d0535e0... e9bd2a40... -- experiments/wf5-bridge-b2/` (`d12_source_patch_exact_git_diff_bytes: true`).
- **Isolated Patch Rebuild**: Exporting `9d0535e0...` cleanly and applying `D12-source.patch` yielded **`31/31`** files under `experiments/wf5-bridge-b2/` byte-identical to FIX01 `e9bd2a40...` (`isolated_patch_rebuild_all_byte_equal: true`).
- **Protected Artifacts Untouched**: `0` changes to M01/M02/M03, original integration, `integration-agy-001`, Track A Core, `docs/v5/shared-contract.md`, or the three `0.2.0-experimental.3` schemas:
  - `native-adapter-fixture.schema.json`: blob `5e3356381964ad9585b523f72e386905184cd3da`
  - `native-event-envelope.schema.json`: blob `117c0c4999445e0981d1cb17242441eee25f3fa6`
  - `native-capability-descriptor.schema.json`: blob `dc46504577c76f4af90bad29da3b4b24d3af0300`
