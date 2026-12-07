# D02 · Integrity, Manifest, and Isolated Patch Rebuild Verification

- **Script**: [verify_integrity.py](scripts/verify_integrity.py)
- **Machine Output**: [D02-integrity-results.json](D02-integrity-results.json)
- **Result**: **`PASS_IN_MOCK`** (all fixed SHAs, remote refs, 57 manifest hashes, patch diff, 32-file isolated rebuild, and historical preservation checks verified)

## 1. Fixed Commit & Remote Ref Verification

| Fixed Input | Expected SHA | Verified Status |
| --- | --- | --- |
| Formal Main (`main`) | `ed637c00109c206803b13dba512c190bf22c820f` | Match (local + `git ls-remote origin`) |
| Original Integration (`experiment/wf5-bridge-b2-integration-001`) | `7dee54ff4b84439b08dc3c89699f862cef24a15c` | Match (local + `git ls-remote origin`) |
| Integration AGY-001 (`review/wf5-bridge-b2-integration-agy-001`) | `9d0535e02da38b436109c93222adc375872ecf20` | Match (local + `git ls-remote origin`) |
| Integration FIX01 (`fix/wf5-bridge-b2-integration-fix01`) | `e9bd2a408e50850526bd40f9fda924367ecb44b4` | Match (local + `git ls-remote origin`) |
| Integration AGY-002 / FIX02 Parent (`review/wf5-bridge-b2-integration-agy-002`) | `a5f7b3d25480e2979d16d7b9171f6ec89f57faf7` | Match (local + `git ls-remote origin`) |
| **Integration FIX02 Candidate** (`fix/wf5-bridge-b2-integration-fix02`) | `b8dbdf258557c71550dcb134600471b98c91dd7a` | Match (`HEAD` parent `a5f7b3d2...`, Tree `7e7fc157649d33cf230bd6c8ca48234a69401634`) |
| Shared Contract (`docs/v5/shared-contract.md`) | `blob: 7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` | Unchanged across `ed637c00`, `a5f7b3d2`, `b8dbdf25` |
| DSH Fixed Upstream (`src/dsh/capability-mapping.json`) | `9c2670d3bce5275e0d1610272958121af87787bb` | Match |
| Core Fixed Inputs (`FIX03` / `REVIEW-003`) | `5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842` / `6f96981429eccca6649f08ba0abd6b36a9530f78` | Match (local + `git ls-remote origin`; `REVIEW-003` parents `FIX03`) |

Note: `git ls-remote` also observed `refs/heads/fix/wf5-core-g0-003-a-fix04` (`87b94eff...`) as an existing remote ref; per Section 12, this review operates strictly against fixed inputs `FIX03` and `REVIEW-003` and does not inspect or assert anything about `fix04`.

## 2. Independent Hash & Patch Recomputation (`b8dbdf25...`)

- **`SHA256SUMS` Self SHA-256**: `e90c5cb633076755523d3696480d12530464fb61a1edfd75884964e04a1a8481` (exact match).
- **`SHA256SUMS` Entries**: **57 / 57** verified against Git blobs at `b8dbdf258557c71550dcb134600471b98c91dd7a` (8 modified source/test + 1 added test + 48 evidence artifacts excluding `SHA256SUMS` itself = 57).
- **`D12-source.patch` SHA-256**: `04951b6d3ed61c0780307c5564cab283e818b6d740b4e1a8b1dffb23851dcc90` (exact byte-for-byte match against `git diff a5f7b3d2... b8dbdf25... -- experiments/wf5-bridge-b2`).
- **Changed Files (`git diff --name-status a5f7b3d2... b8dbdf25...`)**: **58 total**:
  - **9 source & test files** (`M` x8: `src/bridge.ts`, `src/core.ts`, `src/dsh/capabilities.ts`, `src/dsh/events.ts`, `src/runtime.ts`, `src/store.ts`, `test/dsh.integration-fix01.test.ts`, `test/fixtures.ts`; `A` x1: `test/dsh.integration-fix02.test.ts`), matching `D12-changed-files.json` SHA-256 digests 9/9.
  - **49 added evidence files** (`A` x49) under `evidence/wf5-bridge/b2-001/integration-fix02/`, matching `D12-changed-files.json`.

## 3. Isolated Patch Rebuild & Protected Tree Audit

- Rebuilt isolated working tree from `git archive a5f7b3d25480e2979d16d7b9171f6ec89f57faf7`, ran `git apply --check D12-source.patch` and `git apply D12-source.patch`.
- Compared all **32 files** under `experiments/wf5-bridge-b2/` between the rebuilt tree and `b8dbdf258557c71550dcb134600471b98c91dd7a`: **32 / 32 byte-identical** (`file_comparisons` recorded in [D02 JSON](D02-integrity-results.json)).
- **Protected Artifacts Check**: `0` modifications to `docs/`, `README.md`, `HANDOFF.md`, `experiments/wf5-bridge-b2/interfaces/*.schema.json` (all 3 `0.2.0-experimental.3` schemas retain original Git blobs), `b2.test.ts`, `fix01.test.ts`, `dsh.integration.test.ts`, or historical evidence under `m01`/`m02`/`m03`/`integration-001`/`integration-agy-001`/`integration-fix01`/`integration-agy-002`.
- Additionally verified all **55 entries** of `integration-agy-002/D11-SHA256SUMS` remain intact on `b8dbdf25`.
