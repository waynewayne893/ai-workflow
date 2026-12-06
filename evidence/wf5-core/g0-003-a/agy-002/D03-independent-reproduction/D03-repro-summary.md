# D03 — Two-Round Independent 68-Test Reproduction Summary (`FIX02`)

- **Machine Results**: [D03-machine-results.json](./D03-machine-results.json)
- **Round 1 Logs**: [repro-1.stdout.txt](./repro-1.stdout.txt) · [repro-1.stderr.txt](./repro-1.stderr.txt) · [repro-1.meta.json](./repro-1.meta.json)
- **Round 2 Logs**: [repro-2.stdout.txt](./repro-2.stdout.txt) · [repro-2.stderr.txt](./repro-2.stderr.txt) · [repro-2.meta.json](./repro-2.meta.json)

---

## 1. Execution Method & Environment

Per `evidence/wf5-core/g0-003-a/fix02/reproduce.sh`, each round freshly archived `523cd95a` `prototypes/g0-003-atomic-state-mock`, applied `FIX02.patch`, verified `sha256sum -c SHA256SUMS` (`10/10 OK`), and ran `TMPDIR=... python3 -B -m unittest discover -v` inside isolated directories (`repro-round-1`, `repro-round-2`).

| Round | Python / SQLite | Exit Code | Source Unchanged / `__pycache__` | Elapsed (s) | Unittest `stdout` SHA-256 |
| --- | --- | ---: | --- | ---: | --- |
| **Round 1** | `3.12.16` / `3.45.1` | `0` | `True` / `[]` | `6.5179` | `e5ae9abd3ccacce9bd0ed132a97160361bcbaf2ba21fda7764ef56c24244f5fa` *(88 lines; exact suffix match to Codex `repro-1.stdout`)* |
| **Round 2** | `3.12.16` / `3.45.1` | `0` | `True` / `[]` | `6.7784` | `e5ae9abd3ccacce9bd0ed132a97160361bcbaf2ba21fda7764ef56c24244f5fa` |

---

## 2. Independent Log Parse Results vs Codex Reference

| Subset | Measured Cases / Passed | Measured `Fake calls` | Measured `Instances` | Observed Active Peak & Scope | Codex Reference | Delta |
| --- | ---: | ---: | ---: | --- | --- | --- |
| Original 50 (`test_atomic_state`) | `50 / 50` | `35` | `31` | Per `FAKE_STARTER` (incl. `N01/N02`: `2/2` calls/instances) | `50 / 35 / 31` | **0** |
| New FIX02 18 (`test_fix02`) | `18 / 18` | `20` | `20` | `<= 1` (`"one task, one synthetic Fake"`) | `18 / 20 / 20`, peak `<= 1` | **0** |
| **Total** | **`68 / 68`** | **`55`** | **`51`** | Local synthetic suite only | `68 PASS / 0 FAIL` | **0** |

> **Scope Caveat**: `observed_active_peak <= 1` in `Fix02Tests` (`test_fix02.py:44-51`) only measures observed boundaries under `"one task, one synthetic Fake"` in the self-authored suite. As proved by [D08](./../D08-same-core-concurrency/D08-same-core-concurrency.md) (`AGY2-P01` & `AGY2-P02 Order A`), `68/68` unit pass rate does **not** rule out same-Core concurrency bugs under failed evidence writes (`2 calls / 2 instances` creating `run-2` after failed counterevidence).
