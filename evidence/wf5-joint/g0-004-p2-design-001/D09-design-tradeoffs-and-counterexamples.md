# D09 · DESIGN-TRADEOFFS-AND-COUNTEREXAMPLES (`WF5-G0-004-P2-DESIGN-001`)

- **Task ID**: `WF5-G0-004-P2-DESIGN-001` | **Reference**: `WF5-JOINT-G0-027`

---

## 9.1 Three Substantially Distinct Candidate Design Options **[CANDIDATE DESIGN]**

| Design Option | Architectural Mechanism | How It Addresses `REVIEW004-F01` & `INT-FIX02-F01`–`F03` |
| --- | --- | --- |
| **Option A — In-Process Quarantine Barrier & Private-Handle Sealing** *(Minimal Hardening)* | Expand `Core._persist_evidence` catch to `BaseException` (post-`T_admit` RAM quarantine); `WeakMap`-seal frozen `ReleaseWitness`; canonical-path in-process registry pinning; classify unstarted `RUNNING` as `PENDING_INSTANCE_ASSOCIATION`. | Closes single-process `REVIEW004-F01` and `INT-FIX02-F01/02/03` with minimal code change and zero extra disk writes, **but** quarantine state lives purely in volatile RAM. |
| **Option B — Durable Write-Ahead Admission Barrier (Intent-First Staging) & Domain-Anchored Sealed Authority** *(RECOMMENDED FOR `G0-004-P2`)* | Decouples `LP-1` (`T_admit`) from `LP-2` (`T_persist`) via a durable pre-reduction barrier (`evidence_barrier` committed before reduction TX in Core; staged durable intake + persisted `domain_anchor` & `revocation_revision` in Bridge), paired with deep-frozen opaque witnesses verified directly by Core at `LP-3` (`T_decide`). | Closes `REVIEW004-F01` across **ordinary exceptions, SQLite rollback, object cleanup, post-`T_admit` crash/restart, AND multi-Core readers sharing the same store**; closes `INT-FIX02-F01/02/03` across reopens & symlink aliases (`F07c`); storage-agnostic and cleanly extensible to Option C. |
| **Option C — Distributed Fencing Tokens & Cryptographically Signed Control Quorum** *(Production / Multi-Host Architecture)* | Consensus-backed control store (Raft/PostgreSQL serializable CAS), KMS/HSM-signed immutable witnesses & capability revocations, and external Runtime-enforced monotonic `fencing_token` rejecting stale writers/instances server-side. | Eliminates multi-host split-brain (`AGY2-P03`), runtime-side TOCTOU, and in-process trust ceilings; **but** requires external infrastructure, cryptographic key lifecycle (`R3`), and real upstream Runtime protocol changes (`B3 BLOCKED`). |

---

## 9.2 Comparative Tradeoff Matrix

| Criterion | Option A (In-Process Quarantine) | **Option B (Durable Pre-Reduction Barrier — RECOMMENDED)** | Option C (Distributed Fencing & Crypto Quorum) |
| --- | --- | --- | --- |
| **Security & Safety** | Medium — closes single-process `REVIEW004-F01` & `INT-FIX02-F01..03`, fails on restart or second Core reading same DB | **High (Single-Store / Host)** — survives rollback, ordinary exceptions, restart post-`T_admit`, symlink aliases, and second Core on same store | **Highest (Multi-Host / Adversarial Network)** — defends against host split-brain & network forgery |
| **Implementation Complexity** | Low (small patch in `mock.py`, `bridge.ts`, `core.ts`) | **Moderate** — adds small durable barrier table/stage + `domain_anchor` + barrier reconciliation path; keeps Core & Bridge independent | Very High — consensus store, KMS/PKI, external clock service, upstream DSH runtime protocol changes |
| **Persistence / I/O Cost** | Zero extra disk I/O on happy path | **+1 small durable write** per admitted evidence event (bounded; WAL/barrier row amortized) | High — network consensus round-trips + signature verification + external runtime fencing RPCs |
| **Crash & Exception Recovery** | Weak — volatile RAM quarantine lost on `SIGKILL`/`os._exit` | **Strong post-`T_admit`** — `PENDING` barrier survives crash & rollback; pre-`T_admit` crash remains explicit residual gap | **Strongest** — external fencing tokens & replicated logs survive single-host loss |
| **Track A / Track B Compatibility** | High — zero schema changes | **High** — additive schema (`evidence_barrier` in SQLite; `domain_anchor` in `journal.json`); 100% compatible with existing 88 Core + 115 Bridge tests and future Option C upgrade | Low for current G0 Mock prototypes — requires breaking out of zero-dependency local Mock boundary (`R3`) |

---

## 9.3 Recommendation Rationale **[CANDIDATE DESIGN]**

**Recommend Option B (Durable Write-Ahead Admission Barrier + Domain-Anchored Sealed Authority)** as the `G0-004-P2` candidate protocol baseline:
1. Unlike Option A, Option B directly resolves the architectural root cause of `REVIEW004-F01` (rollback fate-sharing between external reality and local projection writes) *and* hardens recovery across restarts and same-store concurrent Cores without widening locks.
2. Unlike Option C, Option B stays strictly within zero-dependency, storage-agnostic, R2-verifiable boundaries for independent Track A (`FIX05`) and Track B (`FIX03`) verification while embedding the exact protocol fields (`domain_id`, `authority_generation`, `evidence_set_revision`, `revocation_revision`, opaque `ReleaseWitness`, and reserved `fencing_token` slot) needed to evolve smoothly into Option C for G2–G4 production.

---

## 9.4 Unresolved Counterexamples & Explicit Limits *(Even Under Recommended Option B)*

1. **Pre-`T_admit` Crash Window (`AGY2-P04` Residual)**: If the host process is killed (`SIGKILL` / `os._exit` / power loss) *after* `FakeStarter.observe()` / external RPC returns in RAM but *before* the durable `T_admit` barrier commits to disk, the observation is lost and a restarted Core sees only prior committed state. *Structural Limit*: Unsolvable purely in local control storage without either (a) requiring fresh runtime verification at Release (trading off `F03-T01` unreachable-epoch liveness) or (b) runtime-side durable observation/fencing (Option C).
2. **True Multi-Host / Cross-Store Split-Brain (`AGY2-P03` Distributed)**: Two Core processes operating on unshared/replicated-async stores without distributed consensus or runtime-enforced fencing tokens can still issue conflicting Claim/Release decisions during a network partition.
3. **Post-Release Real-World Side-Effect Contradiction (`AGY2-P05`)**: If external reality contradicts an already-committed `RELEASED` decision after `attempt=2` has started, Option B records `POST_RELEASE_CONTRADICTION_AUDIT` symmetrically and isolates `attempt=2`, but cannot undo already-executed physical side effects; formal incident quarantine/escalation policy remains an open G0-004 decision.
4. **Cross-Boundary Non-Atomicity (`T_consume` vs `T_intake`)**: Local durable permit consumption (`Journal`) and external Runtime ledger intake remain two independent commit points; response loss (`RUNTIME_RESULT_UNKNOWN`) still forbids blind replay absent independently verified native provider idempotency (`WF5-INV-003`, `F04`, `RV09`).
5. **Split-Stop Edge (`D06-SPLIT-EDGE`)**: `STOP_CONFIRMED(drained=0)` paired with subsequent `RUNNING(drained=1)` remains a protocol-semantics edge requiring explicit G0-004 ruling prior to freezing `0.3.0-draft`.
6. **Same-Process Host Compromise**: In local JS/Python Mock prototypes without OS/hardware isolation, an attacker executing arbitrary code inside the same isolate can still tamper with memory or disk files directly (resolved only by Option C production boundaries).
7. **Distributed Clock Skew & Active-Window Revocation Override (`RV07` / `rv07c`)**: Cross-host clock drift between capability issuers and runtime evaluators, as well as whether explicit re-grants may supersede an active revocation before `valid_until`, require formal G0-004 adjudication.
