# D01 — Fixed Inputs, Change Scope, and Role Separation (`WF5-CORE-G0-003-A-FIX03`)

- **Task ID**: `WF5-CORE-G0-003-A-FIX03`
- **Human Decision**: `WF5-DEC-20261206-008` (Execution Node Reassignment; carries forward `WF5-DEC-20261206-007` scope, test standards, and historical gates)
- **Executor / Role**: Antigravity (**Engineering Implementation ONLY** — NOT independent review; `review = pending`, `acceptance = pending`)
- **Stop State**: `READY FOR FOCUSED INDEPENDENT REGRESSION REVIEW` (`DELIVERY BLOCKED` on GitHub push governance check)

---

## 1. Fixed Inputs (Verified)

| Artifact / Ref | Identity / SHA | Verification Note |
| --- | --- | --- |
| Repository | `waynewayne893/ai-workflow` | Clean main worktree untouched (`main` at `ed637c00109c206803b13dba512c190bf22c820f`) |
| Development Baseline (`fix/wf5-core-g0-003-a-fix02`) | `a51aa63165a86c26e1b4c079e9cc9647b130c199` | Verified required direct parent `HEAD^` of local FIX03 commit |
| Independent Review Baseline (`review/wf5-core-g0-003-a-agy-002`) | `2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e` | Source of `CORE-REV2-F01` finding (`AGY2-P01`, `AGY2-P02 Order A`) |
| Formal Main | `ed637c00109c206803b13dba512c190bf22c820f` | Unchanged |
| Shared Contract (`docs/v5/shared-contract.md`) | `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` | `0.3.0-draft / NOT FROZEN`, untouched |
| Engineering Source Path | `prototypes/g0-003-atomic-state-mock/` | Scoped prototype directory |
| Target Branch (Local Only / Push Blocked) | `fix/wf5-core-g0-003-a-fix03` | Created locally from `a51aa63165a86c26e1b4c079e9cc9647b130c199`; **0 remote pushes** |
| Evidence Directory | `evidence/wf5-core/g0-003-a/fix03/` | All FIX03 evidence artifacts |
| `FIX03.patch` Raw SHA-256 | `d4d63a3d9bc09af54853b17da3bab166e5928fe62c48c4759302a30996e63da9` | Scoped git diff against `a51aa63165a86c26e1b4c079e9cc9647b130c199` over `prototypes/g0-003-atomic-state-mock/` |

---

## 2. Scoped Changes vs. Unmodified Protected Files

### Modified / Added in `prototypes/g0-003-atomic-state-mock/` (4 files only)

| File | Status | SHA-256 | Purpose |
| --- | --- | --- | --- |
| `prototypes/g0-003-atomic-state-mock/mock.py` | Modified | `9b5f6026e700c506a7e4c9c943a06df77d708fe01185e4c70ee3db18ce3e4e47` | Minimal same-`Core` `_evidence_lock` serialization in `_persist_evidence` & `release` (`CORE-REV2-F01`) |
| `prototypes/g0-003-atomic-state-mock/test_fix03.py` | Added | `5ad43dc48b2bb84d3a7c0c9ca3a956abea5e6ed54341d1264f1868678448b8eb` | 8 deterministic **EXECUTOR SELF-TEST** cases (`F03_01`–`F03_08`) |
| `prototypes/g0-003-atomic-state-mock/README.md` | Modified | `47a965346801ed395895db4bb57a7af3e049e0df4ab3913716fdefa46a2aec90` | 2-line FIX03 concurrency serialization note |
| `prototypes/g0-003-atomic-state-mock/SHA256SUMS` | Modified | `7f00f7eb7d1a9dc6f0062fc277bf9ca485719fd58bce5d1ea3af553436b92f86` | Updated 11-entry integrity manifest (`sha256sum -c` OK) |

### Protected Files Explicitly Verified Unmodified (Byte-Identical to `a51aa63165a86c26e1b4c079e9cc9647b130c199`)

| File | Status | SHA-256 |
| --- | --- | --- |
| `prototypes/g0-003-atomic-state-mock/atomic_state.py` | Unchanged | `5959719773d2c63a1cce41c76e2342710615253b82343b0855c9cba6fa57fc46` |
| `prototypes/g0-003-atomic-state-mock/test_atomic_state.py` | Unchanged | `c1131ef67b0cfe517dc5648cf91318f60eb1b6ae9767e93c7a97d208571c6b11` |
| `prototypes/g0-003-atomic-state-mock/test_fix02.py` | Unchanged | `d9d374d7c6ec79b37b0e69f98f7ee7e9ce3e7b45bace27e37313979b90e95c44` |
| `docs/v5/shared-contract.md` | Unchanged | Blob `7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8` |
| `evidence/wf5-core/g0-003-a/fix02/` & historical dirs | Unchanged | Zero diffs |

---

## 3. Explicit Scope Boundaries & Out-of-Scope Retention

- **In Scope (Addressed by FIX03)**: `CORE-REV2-F01` same-`Core` concurrency races between `Core._persist_evidence` (`reconcile_external`, `cancel`, `record_event`) and `Core.release` (`AGY2-P01` and `AGY2-P02 Order A`).
- **Explicitly Out of Scope (Unchanged / Preserved for Separate Decisions & G0-004)**:
  - `AGY2-P03`: Multi-`Core` / multi-process callers sharing SQLite (`_unconfirmed_evidence` remains process-local per `Core`).
  - `AGY2-P04`: Crash durability of transient unpersisted failures prior to restart.
  - `AGY2-P05`: Post-`RELEASED` counterevidence escalation against an already launched successor (`G0-004` policy boundary).
  - Real runtime adapters, distributed coordination, or freezing `docs/v5/shared-contract.md`.
- **Self-Test Disclaimer**: All tests introduced in `test_fix03.py` are **EXECUTOR SELF-TEST** artifacts authored by Antigravity in its Engineering Implementation role and do **not** substitute for independent regression review (`review = pending`) or Human acceptance (`acceptance = pending`).
