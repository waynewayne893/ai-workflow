# D01 — Fixed Inputs, Git Tree, Manifests, and Patch Integrity (`FIX02`)

- **Authorization**: `WF5-DEC-20261206-006` (`APPROVED / ACTIVE`, `R2`, `SUBSCRIPTION_PREFERRED / HUMAN_MONITORED`)
- **Review Node**: `WF5-CORE-G0-003-A-AGY-002`
- **Machine Evidence**: [D01-integrity-results.json](./D01-integrity-results.json)

---

## 1. Fixed Git Commits, Trees, and Shared Contract Verification

| Object | Expected | Measured (Read-Only Detached Checkouts) | Status |
| --- | --- | --- | --- |
| Formal Main | `ed637c00109c206803b13dba512c190bf22c820f` | `ed637c00109c206803b13dba512c190bf22c820f` | **MATCH** |
| Original G0-003-A | `08b06e14ec479602802759de6d358e0125d01dc6` | `08b06e14ec479602802759de6d358e0125d01dc6` | **MATCH** |
| FIX01 (Direct Parent) | `523cd95a70ef00165f8b64bdb55cb17209cfdf95` | `523cd95a70ef00165f8b64bdb55cb17209cfdf95` | **MATCH** |
| AGY-001 Review | `04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a` | `04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a` | **MATCH** |
| **FIX02 Candidate** (`fix/wf5-core-g0-003-a-fix02`) | `a51aa63165a86c26e1b4c079e9cc9647b130c199` | `a51aa63165a86c26e1b4c079e9cc9647b130c199` (Parent: `523cd95a...`) | **MATCH** |
| **FIX02 Tree** | `4b492056b76ee33660fc8acd7deb54f5c4b83fd6` | `4b492056b76ee33660fc8acd7deb54f5c4b83fd6` | **MATCH** |
| Shared Contract (`docs/v5/shared-contract.md`) | `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` | Identical across `main`, `FIX01`, and `FIX02` (`NOT FROZEN`) | **MATCH** |

- **FIX01 → FIX02 Diff Scope**: `49` changed files (`44` `A` strictly under `evidence/wf5-core/g0-003-a/fix02/`, `4` `M` + `1` `A` under `prototypes/g0-003-atomic-state-mock/`). Zero edits to `test_atomic_state.py`, `prototypes/.../fix01/`, `evidence/.../agy-001/`, or `docs/`.

---

## 2. Raw-Byte SHA-256 Manifests, Scope Distinctions & Patch Equivalence

| Manifest / Artifact | Manifest SHA-256 | Raw-Byte Check | CLI `sha256sum -c` RC | Verified Scope |
| --- | --- | --- | ---: | --- |
| `evidence/wf5-core/g0-003-a/fix02/SHA256SUMS` (from repo root) | `94a6415f5832a7b5a6274586bc57e493d8c7fd687d0f217cea1a3008cf492d96` | **49 / 49** | `0` | 43 FIX02 evidence files (excluding manifest) + 6 top-level prototype files (`README.md`, `atomic_state.py`, `mock.py`, `test_atomic_state.py`, `test_fix02.py`, `SHA256SUMS`); excludes historical `fix01/` subtree. |
| `prototypes/g0-003-atomic-state-mock/SHA256SUMS` (from proto dir) | `db0a02dd5b3cf9fe659630e55b32292f84dba0cbf77853db77be0de53c39ec93` | **10 / 10** | `0` | 10 listed entries in prototype directory (7 top-level files + 3 `evidence/*.txt` baseline logs; excludes `SHA256SUMS` itself, `fix01/`, and `evidence/wf5-core/`). |
| `prototypes/.../fix01/SHA256SUMS` (from `fix01/` dir) | `4ce21c271bc7aaef3e0bfee020163327aa1ea198a7ee66323cc62d9842a3dfeb` | **32 / 32** | `0` | Historical FIX01 evidence excerpt; unchanged from `523cd95a`. |
| `evidence/wf5-core/g0-003-a/agy-001/SHA256SUMS` (in `04ec695f`) | `55f188d0389dce7cdcc7b7ecbaaf40031859d79068fa0c8e402ba132cb2193c1` | **26 / 26** | `0` | Historical AGY-001 review artifacts; unchanged. |

- **`FIX02.patch` Verification**: Raw-byte SHA-256 measured `b63a6360d000507ed0febe27660442838342a15f4e27e46a0aa1c321c2671682` (exact match). Clean `git apply --check` & `git apply` on isolated FIX01 `523cd95a` returned `0`; `diff -ruN` across all **44** files in `prototypes/g0-003-atomic-state-mock/` returned `0` (100% byte and permission-mode identical to FIX02 `a51aa631`).

---

## 3. Historical Offline ZIP Archives

The three historical offline archives referenced in `FIX01`/`REVIEW-001` documentation (`Original ZIP` `83b14fa0...`, `REVIEW-001 ZIP` `e29e635e...`, `FIX01 Full ZIP` `d314d5ae...`) are not committed in GitHub and remain **`UNVERIFIED`**; this does not invalidate verification of the fixed GitHub source commits above.
