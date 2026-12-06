# D02 — Original 50-Test Semantic Preservation (`FIX01` → `FIX02`)

- **Machine Evidence**: [D02-original-50-preservation.json](./D02-original-50-preservation.json)

---

## 1. File Identity, Discovery Scope, and AST Check

- **Git Blob Check (`prototypes/g0-003-atomic-state-mock/test_atomic_state.py`)**:
  - `FIX01` (`523cd95a`): `bf778f8d48eacb3cf247e58af2b95f906bb72087`
  - `FIX02` (`a51aa631`): `bf778f8d48eacb3cf247e58af2b95f906bb72087`
  - Raw-byte SHA-256: `c1131ef67b0cfe517dc5648cf91318f60eb1b6ae9767e93c7a97d208571c6b11` (**byte-for-byte identical**, 0 modifications).
- **Test Discovery Scope (`unittest discover -v`)**:
  - `test_atomic_state.AtomicMockTests`: **50** test methods (`A01–A12`, `S01–S18`, `N01–N02`, `F01-T01..T05`, `F02-T01..T06`, `F03-T01..T03`, `F04-T01..T04`).
  - `test_fix02.Fix02Tests`: **18** new test methods.
  - Total discovered: **68** unique test IDs, zero method name collision or module shadowing (`no_overlap_or_shadowing = true`).

---

## 2. Runtime Execution Semantics & Negative Controls Verification

Even though `test_atomic_state.py` itself is unchanged, runtime behavior could shift through edits in `atomic_state.py` and `mock.py`. Therefore all 50 original tests were re-executed across two isolated rounds in D03:
- All **50 / 50** original tests passed (`35 Fake calls / 31 synthetic instances` across both rounds, zero divergence in per-test `FAKE_STARTER` counts or `FIX01_CASE` payloads).
- **Negative controls continue reproducing baseline defects**:
  - `N01` (`test_N01_negative_control_bypassing_core_allows_duplicate_claim`): `ok`, `calls=0, launches=0`, `NEGATIVE_CONTROL duplicate_claims=2 surviving_owner_rows=1`.
  - `N02` (`test_N02_negative_control_raw_starter_allows_duplicate_launch`): `ok`, `calls=2, launches=2`, `NEGATIVE_CONTROL duplicate_admissions=2 duplicate_starts=2`.

**Verdict (`D02`)**: **`PASS`** (original 50-test fixtures, helpers, assertions, fault injection, discovery, and baseline negative controls preserved 100%).
